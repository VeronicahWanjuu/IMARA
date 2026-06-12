from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views
from .auth_views import session_login, token_login

router = DefaultRouter()
router.register(r"merchants", views.MerchantViewSet, basename="merchant")
router.register(r"lenders", views.LendingPartnerViewSet, basename="lender")
router.register(r"financing/requests", views.FinancingRequestViewSet, basename="financing-request")
router.register(r"alerts", views.AlertLogViewSet, basename="alert")
router.register(r"audit", views.AuditLogViewSet, basename="audit")

urlpatterns = [
    path("health/", views.health_check, name="health"),
    path("auth/session-login/", session_login, name="session-login"),
    path("auth/token/", token_login, name="token-login"),
    path("", include(router.urls)),
]