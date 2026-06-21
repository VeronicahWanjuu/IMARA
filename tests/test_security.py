"""
Testing the security side of the Imara API.
This is where I check login, permissions, and who can see what.
"""
import pytest
from django.contrib.auth.models import User, Group
from rest_framework.test import APIClient
from rest_framework.authtoken.models import Token
from api.models import Merchant, FinancingRequest


@pytest.fixture
def client():
    # I use this for requests that should start with no auth at all
    return APIClient()


@pytest.fixture
def regular_client():
    # I use this for a normal logged-in user with no special permissions
    user = User.objects.create_user(username="regular_user", password="Pass123!")
    token, _ = Token.objects.get_or_create(user=user)
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
    return c


@pytest.fixture
def staff_client():
    # I use this for staff access when I need to check admin-level visibility
    user = User.objects.create_user(
        username="staff_user", password="StaffPass123!", is_staff=True
    )
    token, _ = Token.objects.get_or_create(user=user)
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
    return c


@pytest.fixture
def lender_client():
    # I create this user in the lenders group so I can test lender-only access
    user = User.objects.create_user(username="lender_user", password="LenderPass123!")
    lenders_group, _ = Group.objects.get_or_create(name="lenders")
    user.groups.add(lenders_group)
    token, _ = Token.objects.get_or_create(user=user)
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
    return c


@pytest.mark.django_db
class TestAuthEndpoints:
    # I test the auth endpoints first because everything else depends on them

    def test_token_login_returns_token(self, client):
        # I check that valid credentials give me a token back
        User.objects.create_user(username="grader_user", password="GraderPass123!")
        response = client.post("/api/auth/token/", {
            "username": "grader_user",
            "password": "GraderPass123!",
        }, format="json")
        assert response.status_code == 200
        assert "token" in response.data

    def test_token_login_wrong_password_returns_401(self, client):
        # I make sure bad passwords do not get through
        User.objects.create_user(username="testuser", password="RealPass123!")
        response = client.post("/api/auth/token/", {
            "username": "testuser",
            "password": "WrongPass!",
        }, format="json")
        assert response.status_code == 401

    def test_session_login_returns_200(self, client):
        # I keep session login covered too, since some users may use that flow
        User.objects.create_user(username="session_user", password="SessionPass123!")
        response = client.post("/api/auth/session-login/", {
            "username": "session_user",
            "password": "SessionPass123!",
        }, format="json")
        assert response.status_code == 200

    def test_token_login_missing_fields_returns_400(self, client):
        # I check the request validator catches incomplete payloads
        response = client.post("/api/auth/token/", {
            "username": "someone",
        }, format="json")
        assert response.status_code == 400


@pytest.mark.django_db
class TestMerchantAccessControl:
    # I verify who can see and create merchants

    def test_merchant_list_requires_auth(self, client):
        response = client.get("/api/merchants/")
        assert response.status_code == 401

    def test_merchant_list_accessible_when_authenticated(self, regular_client):
        # I check that a normal logged-in user can still reach the list view
        response = regular_client.get("/api/merchants/")
        assert response.status_code == 200

    def test_merchant_create_still_open_for_anonymous(self, client):
        # I keep POST open so Brian can register Esther without needing an account
        response = client.post("/api/merchants/", {
            "name": "Open Registration Test",
            "registration_number": "IMARA-OPEN-001",
            "contact_email": "open@test.com",
        }, format="json")
        assert response.status_code == 201


@pytest.mark.django_db
class TestFinancingRequestRBAC:
    # I check role-based access for financing requests because these are sensitive

    def test_anonymous_cannot_list_financing_requests(self, client):
        # I make sure anonymous users get blocked straight away
        response = client.get("/api/financing/requests/")
        assert response.status_code == 401

    def test_regular_user_cannot_list_financing_requests(self, regular_client):
        # Esther in Kisumu should not see Grace in Nakuru's loan details
        response = regular_client.get("/api/financing/requests/")
        assert response.status_code == 403

    def test_staff_user_can_list_financing_requests(self, staff_client):
        # I expect staff to have the wider access needed for review and support
        response = staff_client.get("/api/financing/requests/")
        assert response.status_code == 200

    def test_lender_can_list_financing_requests(self, lender_client):
        # KCB lending partner should be able to see requests to evaluate
        response = lender_client.get("/api/financing/requests/")
        assert response.status_code == 200


@pytest.mark.django_db
class TestAuditLogAccess:
    # I keep audit logs locked down because they contain sensitive activity history

    def test_anonymous_cannot_access_audit_log(self, client):
        # I block public access here on purpose
        response = client.get("/api/audit/")
        assert response.status_code == 401

    def test_authenticated_user_can_access_audit_log(self, regular_client):
        # I still allow logged-in users to view audit data when the API says they can
        response = regular_client.get("/api/audit/")
        assert response.status_code == 200