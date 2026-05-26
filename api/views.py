from rest_framework import viewsets, status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework.request import Request
from django.utils import timezone

from .models import Merchant, LendingPartner, FinancingRequest, AlertLog
from .serializers import (
    MerchantSerializer,
    LendingPartnerSerializer,
    FinancingRequestSerializer,
    FinancingRequestStatusSerializer,
    AlertLogSerializer,
)
from .tasks import send_alert


@api_view(["GET"])
def health_check(request: Request) -> Response:
    return Response({"status": "ok", "service": "imara-api"})


class MerchantViewSet(viewsets.ModelViewSet):
    queryset = Merchant.objects.all()
    serializer_class = MerchantSerializer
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
        merchant = serializer.save()
        return Response(
            {"id": merchant.id, **serializer.data},
            status=status.HTTP_201_CREATED
        )

    def destroy(self, request: Request, *args, **kwargs) -> Response:
        merchant = self.get_object()
        merchant.is_active = False
        merchant.save()
        return Response({"message": f"{merchant.name} deactivated"})


class LendingPartnerViewSet(viewsets.ModelViewSet):
    queryset = LendingPartner.objects.filter(is_active=True)
    serializer_class = LendingPartnerSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]


class FinancingRequestViewSet(viewsets.ModelViewSet):
    queryset = FinancingRequest.objects.all()
    http_method_names = ["get", "post", "patch", "head", "options"]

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
        req = serializer.save()

        send_alert.delay(req.id, req.merchant.id, "created")

        return Response(
            {"id": req.id, **serializer.data},
            status=status.HTTP_201_CREATED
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

        return Response(serializer.data)


class AlertLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AlertLog.objects.all()
    serializer_class = AlertLogSerializer