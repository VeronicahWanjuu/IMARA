from rest_framework import viewsets, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.request import Request
from rest_framework.permissions import AllowAny, IsAuthenticated
from django.utils import timezone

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


@api_view(["GET"])
@permission_classes([AllowAny]) 
def health_check(request: Request) -> Response:    
    return Response({"status": "ok", "service": "imara-api"})


class MerchantViewSet(viewsets.ModelViewSet):
    queryset = Merchant.objects.all()
    serializer_class = MerchantSerializer
    permission_classes = [AllowAny]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        qs = Merchant.objects.all()
        active = self.request.query_params.get("is_active")
        if active is not None:
            qs = qs.filter(is_active=active.lower() == "true")
        return qs

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        # F2 addition: I record who registered this merchant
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
    permission_classes = [AllowAny]
    http_method_names = ["get", "post", "patch", "head", "options"]


class FinancingRequestViewSet(viewsets.ModelViewSet):
    # F2 change: I applied IsStaffOrLender to the list action.
    # A regular merchant should not see all financing requests from everyone.
    # Only staff (Imara employees) and lenders (lending partners) can see the full list.
    # Creating a request stays open so field agents can submit on behalf of merchants.
    queryset = FinancingRequest.objects.all()
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_permissions(self):
        # list = GET /api/financing/requests/ staff and lenders only
        # retrieve = GET /api/financing/requests/1/ authenticated users
        # create = POST /api/financing/requests/ open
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
        # Background alert Brian gets 201 immediately, SMS fires separately
        send_alert.delay(req.id, req.merchant.id, "created")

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
        send_alert.delay(updated.id, updated.merchant.id, new_status)

        # F2 addition: I log this status change for Neema's audit trail
        if request.user.is_authenticated:
            AuditLog.objects.create(
                user=request.user,
                request_user=str(request.user),
                action="status_update",
                resource="FinancingRequest",
                resource_id=updated.id,
                detail=f"status changed to {new_status}",
            )

        return Response(serializer.data)

    def list(self, request: Request, *args, **kwargs) -> Response:
        # F2 addition: I log every time the financing list is accessed
        # so Neema can see who is browsing sensitive request data
        if request.user.is_authenticated:
            AuditLog.objects.create(
                user=request.user,
                request_user=str(request.user),
                action="list_access",
                resource="FinancingRequest",
                detail="accessed financing request list",
            )
        return super().list(request, *args, **kwargs)


class AlertLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AlertLog.objects.all()
    serializer_class = AlertLogSerializer
    permission_classes = [AllowAny]


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    # I added this so Neema can query the audit trail directly via the API.
    # Read-only nobody should be able to edit or delete audit records.
    queryset = AuditLog.objects.all()
    serializer_class = AuditLogSerializer
    permission_classes = [IsAuthenticated]