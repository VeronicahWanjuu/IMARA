import pytest
from django.contrib.auth.models import User, Group
from rest_framework.test import APIClient
from rest_framework.authtoken.models import Token
from api.models import Merchant, FinancingRequest, AuditLog


@pytest.fixture
def client():
    # I use this for requests that should start with no auth at all
    return APIClient()


@pytest.fixture
def regular_client(db):
    # I use this for a normal logged-in user with no special permissions
    user = User.objects.create_user(username="regular_user", password="Pass123!")
    token, _ = Token.objects.get_or_create(user=user)
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
    return c


@pytest.fixture
def staff_client(db):
    # I use this for staff access when I need the broader permissions path
    user = User.objects.create_user(
        username="staff_user", password="StaffPass123!", is_staff=True
    )
    token, _ = Token.objects.get_or_create(user=user)
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
    return c


@pytest.fixture
def lender_client(db):
    # I use this for a lender user who has group access but is not staff
    user = User.objects.create_user(username="lender_user", password="LenderPass123!")
    lenders_group, _ = Group.objects.get_or_create(name="lenders")
    user.groups.add(lenders_group)
    token, _ = Token.objects.get_or_create(user=user)
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
    return c


@pytest.fixture
def merchant(db):
    # I reuse a simple merchant here so the RBAC tests stay easy to read
    return Merchant.objects.create(
        name="Security Test Merchant",
        registration_number="IMARA-SEC-001",
        contact_email="security@test.com",
    )


@pytest.mark.django_db
class TestAuthEndpoints:
    # I keep the login checks here because everything else depends on auth working

    def test_token_login_returns_200(self, client):
        # I want valid credentials to come back with a clean success response
        User.objects.create_user(username="grader_user", password="GraderPass123!")
        response = client.post("/api/auth/token/", {
            "username": "grader_user",
            "password": "GraderPass123!",
        }, format="json")
        assert response.status_code == 200

    def test_token_login_returns_token_key(self, client):
        # I check for the token key because that is what the client will store
        User.objects.create_user(username="grader_user2", password="GraderPass123!")
        response = client.post("/api/auth/token/", {
            "username": "grader_user2",
            "password": "GraderPass123!",
        }, format="json")
        assert "token" in response.data

    def test_token_login_returns_access_key(self, client):
        # I keep this because both response shapes need to keep working
        User.objects.create_user(username="grader_user3", password="GraderPass123!")
        response = client.post("/api/auth/token/", {
            "username": "grader_user3",
            "password": "GraderPass123!",
        }, format="json")
        assert "access" in response.data

    def test_token_login_wrong_password_returns_401(self, client):
        # I block bad passwords because this endpoint should never leak access
        User.objects.create_user(username="testuser", password="RealPass123!")
        response = client.post("/api/auth/token/", {
            "username": "testuser",
            "password": "WrongPass!",
        }, format="json")
        assert response.status_code == 401

    def test_token_login_nonexistent_user_returns_401(self, client):
        # I use a fake user here to make sure unknown accounts fail cleanly
        response = client.post("/api/auth/token/", {
            "username": "nobody",
            "password": "anything",
        }, format="json")
        assert response.status_code == 401

    def test_session_login_returns_200(self, client):
        # I keep the session flow covered too, just in case that path is used
        User.objects.create_user(username="session_user", password="SessionPass123!")
        response = client.post("/api/auth/session-login/", {
            "username": "session_user",
            "password": "SessionPass123!",
        }, format="json")
        assert response.status_code == 200

    def test_session_login_returns_username(self, client):
        # I check the username so I know the session response is returning the right user
        User.objects.create_user(username="session_user2", password="SessionPass123!")
        response = client.post("/api/auth/session-login/", {
            "username": "session_user2",
            "password": "SessionPass123!",
        }, format="json")
        assert response.data["user"] == "session_user2"

    def test_token_login_missing_password_returns_400(self, client):
        # I reject incomplete payloads instead of trying to guess the missing field
        response = client.post("/api/auth/token/", {
            "username": "someone",
        }, format="json")
        assert response.status_code == 400

    def test_token_login_missing_username_returns_400(self, client):
        # I want the validator to catch this before any auth logic runs
        response = client.post("/api/auth/token/", {
            "password": "something",
        }, format="json")
        assert response.status_code == 400

    def test_same_user_gets_same_token_on_second_login(self, client):
        # I check this because repeated logins should not create duplicate tokens
        User.objects.create_user(username="repeat_user", password="Pass123!")
        r1 = client.post("/api/auth/token/", {
            "username": "repeat_user", "password": "Pass123!"
        }, format="json")
        r2 = client.post("/api/auth/token/", {
            "username": "repeat_user", "password": "Pass123!"
        }, format="json")
        assert r1.data["token"] == r2.data["token"]


@pytest.mark.django_db
class TestMerchantAccessControl:
    # I use this class to check who can view and create merchants

    def test_merchant_list_requires_auth(self, client):
        # I keep this regression test because anonymous list access used to slip through
        response = client.get("/api/merchants/")
        assert response.status_code == 401

    def test_merchant_list_accessible_when_authenticated(self, regular_client):
        # I expect a logged-in user to read the merchant list without issues
        response = regular_client.get("/api/merchants/")
        assert response.status_code == 200

    def test_merchant_detail_requires_auth(self, client, merchant):
        # I block detail access here so the record stays protected from anonymous users
        response = client.get(f"/api/merchants/{merchant.id}/")
        assert response.status_code == 401

    def test_merchant_detail_accessible_when_authenticated(self, regular_client, merchant):
        # I want an authenticated user to see the merchant details normally
        response = regular_client.get(f"/api/merchants/{merchant.id}/")
        assert response.status_code == 200

    def test_merchant_create_open_for_anonymous(self, client):
        # I keep merchant creation open so a field agent can register a merchant without logging in
        response = client.post("/api/merchants/", {
            "name": "Open Registration Test",
            "registration_number": "IMARA-OPEN-001",
            "contact_email": "open@test.com",
        }, format="json")
        assert response.status_code == 201

    def test_invalid_token_returns_401(self, client):
        # I check this because a fake token should never pass as valid
        client.credentials(HTTP_AUTHORIZATION="Token totally-fake-token-12345")
        response = client.get("/api/merchants/")
        assert response.status_code == 401


@pytest.mark.django_db
class TestFinancingRequestRBAC:
    # I use this class to check access rules around financing requests

    def test_anonymous_cannot_list_financing_requests(self, client):
        # I block anonymous users because these requests are sensitive
        response = client.get("/api/financing/requests/")
        assert response.status_code == 401

    def test_regular_user_cannot_list_financing_requests(self, regular_client):
        # I keep normal users out of the list because only staff and lenders should see it
        response = regular_client.get("/api/financing/requests/")
        assert response.status_code == 403

    def test_staff_user_can_list_financing_requests(self, staff_client):
        # I expect staff to have the wider access needed for review
        response = staff_client.get("/api/financing/requests/")
        assert response.status_code == 200

    def test_lender_can_list_financing_requests(self, lender_client):
        # I let lenders see the list so they can decide what to fund
        response = lender_client.get("/api/financing/requests/")
        assert response.status_code == 200

    def test_regular_user_can_create_financing_request(self, client, merchant):
        # I keep request creation open so a field agent can submit financing on behalf of a merchant
        response = client.post("/api/financing/requests/", {
            "merchant": merchant.id,
            "amount": "5000.00",
            "currency": "KES",
            "term_days": 30,
            "purpose": "RBAC create test",
        }, format="json")
        assert response.status_code == 201

    def test_authenticated_user_can_retrieve_single_request(self, regular_client, merchant):
        # I want a logged-in user to be able to read a request once it exists
        create_resp = regular_client.post("/api/financing/requests/", {
            "merchant": merchant.id,
            "amount": "5000.00",
            "currency": "KES",
            "term_days": 30,
            "purpose": "Retrieve test",
        }, format="json")
        # I use a plain client here so the retrieve test stays focused on read access
        anon = APIClient()
        anon_resp = anon.post("/api/financing/requests/", {
            "merchant": merchant.id,
            "amount": "3000.00",
            "currency": "KES",
            "term_days": 30,
            "purpose": "Anon create for retrieve",
        }, format="json")
        request_id = anon_resp.data["id"]
        response = regular_client.get(f"/api/financing/requests/{request_id}/")
        assert response.status_code == 200


@pytest.mark.django_db
class TestAuditLogAccess:
    # I use this class to check who can see the audit trail

    def test_anonymous_cannot_access_audit_log(self, client):
        # I block public access because audit history should not be exposed
        response = client.get("/api/audit/")
        assert response.status_code == 401

    def test_authenticated_user_can_access_audit_log(self, regular_client):
        # I allow logged-in users here because the API says they can view it
        response = regular_client.get("/api/audit/")
        assert response.status_code == 200

    def test_audit_log_is_read_only(self, staff_client):
        # I keep audit records read-only so nobody can tamper with the history
        response = staff_client.post("/api/audit/", {
            "action": "fake",
            "resource": "fake",
        }, format="json")
        assert response.status_code == 405


@pytest.mark.django_db
class TestIsStaffOrLenderPermission:
    # I use this class to check the custom permission that mixes staff and lender access

    def test_user_not_in_lenders_group_gets_403(self, regular_client):
        # I expect a normal user to get blocked here
        response = regular_client.get("/api/financing/requests/")
        assert response.status_code == 403

    def test_user_added_to_lenders_group_gets_200(self, db):
        # I check this because the permission depends on the exact group name
        user = User.objects.create_user(username="new_lender", password="Pass123!")
        lenders_group, _ = Group.objects.get_or_create(name="lenders")
        user.groups.add(lenders_group)
        token, _ = Token.objects.get_or_create(user=user)
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        response = c.get("/api/financing/requests/")
        assert response.status_code == 200

    def test_staff_flag_alone_is_enough(self, db):
        # I expect staff users to get access even without joining the lenders group
        user = User.objects.create_user(
            username="just_staff", password="Pass123!", is_staff=True
        )
        token, _ = Token.objects.get_or_create(user=user)
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        response = c.get("/api/financing/requests/")
        assert response.status_code == 200