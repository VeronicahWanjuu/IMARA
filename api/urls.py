from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r"merchants", views.MerchantViewSet, basename="merchant")
router.register(r"lenders", views.LendingPartnerViewSet, basename="lender")
router.register(r"financing/requests", views.FinancingRequestViewSet, basename="financing-request")
router.register(r"alerts", views.AlertLogViewSet, basename="alert")

urlpatterns = [
    path("health/", views.health_check, name="health"),
    path("", include(router.urls)),
]