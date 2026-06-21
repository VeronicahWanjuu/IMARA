from rest_framework import viewsets, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.request import Request
from rest_framework.permissions import AllowAny, IsAuthenticated
from django.utils import timezone
from django.db import connection
import logging

from .models import Merchant, LendingPartner, FinancingRequest, AlertLog, AuditLog
from .permissions import IsStaffOrLender
from .serializers import (
    MerchantSerializer,
    LendingPartnerSerializer,
    FinancingRequestSerializer,
    FinancingRequestStatusSerializer,
    AlertLogSerializer,
    AuditLogSerializer,
)
from .tasks import send_alert

logger = logging.getLogger(__name__)


@api_view(["GET"])
@permission_classes([AllowAny])
def health_check(request: Request) -> Response:
    # I check the DB connection here so the health endpoint tells us something real.
    db_ok = True
    try:
        connection.ensure_connection()
    except Exception:
        db_ok = False

    return Response({
        "status": "ok",
        "service": "imara-api",
        "database": "connected" if db_ok else "unavailable",
        "timestamp": timezone.now().isoformat(),
    })


class MerchantViewSet(viewsets.ModelViewSet):
    queryset = Merchant.objects.all()
    serializer_class = MerchantSerializer
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_permissions(self):
        # I allow POST to stay open so Brian the field agent can register Esther
        # without needing an account first.
        # Bug fix: before this, the whole ViewSet was AllowAny which exposed
        # all merchant data to anonymous users, a privacy violation.
        if self.action == "create":
            return [AllowAny()]
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = Merchant.objects.all()
        active = self.request.query_params.get("is_active")
        if active is not None:
            qs = qs.filter(is_active=active.lower() == "true")
        return qs

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        merchant = serializer.save(
            created_by=request.user if request.user.is_authenticated else None
        )
        return Response(
            {"id": merchant.id, **serializer.data},
            status=status.HTTP_201_CREATED,
        )

    def destroy(self, request: Request, *args, **kwargs) -> Response:
        merchant = self.get_object()
        merchant.is_active = False
        merchant.save()
        return Response({"message": f"{merchant.name} deactivated"})


class LendingPartnerViewSet(viewsets.ModelViewSet):
    queryset = LendingPartner.objects.filter(is_active=True)
    serializer_class = LendingPartnerSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "patch", "head", "options"]


class FinancingRequestViewSet(viewsets.ModelViewSet):
    queryset = FinancingRequest.objects.all()
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_permissions(self):
        if self.action == "list":
            return [IsStaffOrLender()]
        if self.action == "retrieve":
            return [IsAuthenticated()]
        return [AllowAny()]

    def get_serializer_class(self):
        if self.action in ["partial_update", "update"]:
            return FinancingRequestStatusSerializer
        return FinancingRequestSerializer

    def get_queryset(self):
        qs = FinancingRequest.objects.all()
        s = self.request.query_params.get("status")
        merchant_id = self.request.query_params.get("merchant")
        if s:
            qs = qs.filter(status=s)
        if merchant_id:
            qs = qs.filter(merchant_id=merchant_id)
        return qs

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        req = serializer.save(
            created_by=request.user if request.user.is_authenticated else None
        )
        # I wrap the alert in try/except so if Redis is down Brian still gets his 201.
        # The alert failing should never block the financing request from being created.
        # Like M-PESA you get "processing" instantly, the SMS comes separately.
        try:
            send_alert.delay(req.id, req.merchant.id, "created")
        except Exception as e:
            logger.warning("Alert could not be queued for request #%s: %s", req.id, e)

        return Response(
            {"id": req.id, **serializer.data},
            status=status.HTTP_201_CREATED,
        )

    def partial_update(self, request: Request, *args, **kwargs) -> Response:
        req = self.get_object()
        serializer = self.get_serializer(req, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        if "status" in request.data:
            req.reviewed_at = timezone.now()

        updated = serializer.save()
        new_status = request.data.get("status", "updated")

        try:
            send_alert.delay(updated.id, updated.merchant.id, new_status)
        except Exception as e:
            logger.warning("Alert could not be queued for request #%s: %s", updated.id, e)

        # Bug fix: I wrapped the audit write in try/except.
        # Before this fix, if the audit DB write failed the whole PATCH returned 500.
        # That made a successful status update look like a failure to the field agent.
        # Now the update always returns correctly  we just log the audit failure.
        if request.user.is_authenticated:
            try:
                AuditLog.objects.create(
                    user=request.user,
                    request_user=str(request.user),
                    action="status_update",
                    resource="FinancingRequest",
                    resource_id=updated.id,
                    detail=f"status changed to {new_status}",
                )
            except Exception as e:
                logger.error("Audit log write failed for request #%s: %s", updated.id, e)

        return Response(serializer.data)

    def list(self, request: Request, *args, **kwargs) -> Response:
        if request.user.is_authenticated:
            try:
                AuditLog.objects.create(
                    user=request.user,
                    request_user=str(request.user),
                    action="list_access",
                    resource="FinancingRequest",
                    detail="accessed financing request list",
                )
            except Exception as e:
                logger.error("Audit log write failed on list access: %s", e)
        return super().list(request, *args, **kwargs)


class AlertLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AlertLog.objects.all()
    serializer_class = AlertLogSerializer
    permission_classes = [AllowAny]


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AuditLog.objects.all()
    serializer_class = AuditLogSerializer
    permission_classes = [IsAuthenticated]