"""
Testing the Imara API end to end.
This is where I check health, merchants, financing requests, and audit logging.
"""
import pytest
from django.contrib.auth.models import User
from rest_framework.test import APIClient
from rest_framework.authtoken.models import Token
from api.models import Merchant, FinancingRequest, LendingPartner, AuditLog


@pytest.fixture
def client():
    # I use this for requests that should start with no auth at all
    return APIClient()


@pytest.fixture
def staff_client(db):
    # I use this for staff access when I need the broader permissions path
    user = User.objects.create_user(
        username="amina_staff", password="StaffPass123!", is_staff=True
    )
    token, _ = Token.objects.get_or_create(user=user)
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
    return c


@pytest.fixture
def auth_client(db):
    # I use this for a normal logged-in user who is not staff
    user = User.objects.create_user(username="brian", password="FieldPass123!")
    token, _ = Token.objects.get_or_create(user=user)
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
    return c


@pytest.fixture
def merchant(db):
    # I reuse Esther here because she keeps the merchant tests easy to follow
    return Merchant.objects.create(
        name="Esther Mwangi Provisions",
        registration_number="IMARA-M-001",
        contact_email="esther@provisions.co.ke",
    )


@pytest.mark.django_db
class TestHealthCheck:
    # I keep these checks simple because the health endpoint should be basic and stable

    def test_health_returns_200(self, client):
        # I just want to know the endpoint is alive and responding normally
        response = client.get("/api/health/")
        assert response.status_code == 200

    def test_health_returns_ok_status(self, client):
        # I check the status field because that's what the frontend will read
        response = client.get("/api/health/")
        assert response.data["status"] == "ok"

    def test_health_returns_service_name(self, client):
        # I want the service name returned so we know we're talking to the right app
        response = client.get("/api/health/")
        assert response.data["service"] == "imara-api"

    def test_health_returns_valid_json(self, client):
        response = client.get("/api/health/")
        # I check this because I want the response to stay clean and machine-readable
        assert response["Content-Type"] == "application/json"


@pytest.mark.django_db
class TestMerchantAPI:
    # I use this class to check merchant creation, retrieval, and validation

    def test_create_merchant_returns_201(self, client):
        # I expect a clean merchant payload to create a record successfully
        response = client.post("/api/merchants/", {
            "name": "Imena Grocers",
            "registration_number": "IMARA-M-001",
            "contact_email": "ops@imenagrocers.test",
        }, format="json")
        assert response.status_code == 201

    def test_create_merchant_returns_id(self, client):
        # I want the response to give me the new record ID right away
        response = client.post("/api/merchants/", {
            "name": "Imena Grocers",
            "registration_number": "IMARA-M-001",
            "contact_email": "ops@imenagrocers.test",
        }, format="json")
        assert "id" in response.data

    def test_create_merchant_id_is_integer(self, client):
        # I check the ID type because the API should return a proper integer, not a string
        response = client.post("/api/merchants/", {
            "name": "Kamau Hardware",
            "registration_number": "IMARA-M-002",
            "contact_email": "kamau@hardware.co.ke",
        }, format="json")
        assert isinstance(response.data["id"], int)

    def test_get_merchant_detail_returns_200(self, merchant, auth_client):
        # I expect an authenticated user to read merchant details without trouble
        response = auth_client.get(f"/api/merchants/{merchant.id}/")
        assert response.status_code == 200

    def test_get_merchant_detail_returns_correct_id(self, merchant, auth_client):
        # I check the ID so I know the detail endpoint is returning the right merchant
        response = auth_client.get(f"/api/merchants/{merchant.id}/")
        assert response.data["id"] == merchant.id

    def test_get_nonexistent_merchant_returns_404(self, auth_client):
        # I use a fake ID here to make sure missing merchants fail the right way
        response = auth_client.get("/api/merchants/99999/")
        assert response.status_code == 404

    def test_duplicate_email_returns_400(self, client):
        # I block duplicate emails because merchant contact info needs to stay unique
        client.post("/api/merchants/", {
            "name": "Esther",
            "registration_number": "IMARA-M-003",
            "contact_email": "same@email.com",
        }, format="json")
        response = client.post("/api/merchants/", {
            "name": "Other",
            "registration_number": "IMARA-M-004",
            "contact_email": "same@email.com",
        }, format="json")
        assert response.status_code == 400

    def test_duplicate_registration_number_returns_400(self, client):
        # I block duplicate registration numbers because that's the merchant's real identifier
        client.post("/api/merchants/", {
            "name": "Esther",
            "registration_number": "IMARA-SAME",
            "contact_email": "esther99@email.com",
        }, format="json")
        response = client.post("/api/merchants/", {
            "name": "Other",
            "registration_number": "IMARA-SAME",
            "contact_email": "other99@email.com",
        }, format="json")
        assert response.status_code == 400

    def test_missing_name_returns_400(self, client):
        # I reject the payload if the merchant name is missing
        response = client.post("/api/merchants/", {
            "registration_number": "IMARA-M-005",
            "contact_email": "noname@test.com",
        }, format="json")
        assert response.status_code == 400

    def test_invalid_email_returns_400(self, client):
        # I reject bad email formats because the system should not store junk data
        response = client.post("/api/merchants/", {
            "name": "Bad Email Merchant",
            "registration_number": "IMARA-M-006",
            "contact_email": "not-an-email",
        }, format="json")
        assert response.status_code == 400

    def test_error_response_has_correct_shape(self, client):
        # I check this because our custom error format should stay consistent everywhere
        response = client.post("/api/merchants/", {
            "registration_number": "IMARA-SHAPE-001",
            "contact_email": "shape@test.com",
        }, format="json")
        assert response.status_code == 400
        assert "error" in response.data
        assert "field" in response.data
        assert "code" in response.data

    def test_error_code_matches_http_status(self, client):
        # I want the payload code to match the actual HTTP response code
        response = client.post("/api/merchants/", {
            "registration_number": "IMARA-SHAPE-002",
            "contact_email": "shape2@test.com",
        }, format="json")
        assert response.data["code"] == 400


@pytest.mark.django_db
class TestFinancingRequestAPI:
    # I use this class to check request creation, validation, and staff-only listing

    def test_create_financing_request_returns_201(self, client, merchant):
        # I expect a valid request payload to create a financing request successfully
        response = client.post("/api/financing/requests/", {
            "merchant": merchant.id,
            "amount": "1200.00",
            "currency": "RWF",
            "term_days": 30,
            "purpose": "Inventory restock",
        }, format="json")
        assert response.status_code == 201

    def test_create_financing_request_returns_id(self, client, merchant):
        # I want the API to give me the new request ID so I can reference it later
        response = client.post("/api/financing/requests/", {
            "merchant": merchant.id,
            "amount": "1200.00",
            "currency": "RWF",
            "term_days": 30,
            "purpose": "Inventory restock",
        }, format="json")
        assert "id" in response.data

    def test_create_financing_request_id_is_integer(self, client, merchant):
        # I check the ID type here for the same reason as the merchant tests
        response = client.post("/api/financing/requests/", {
            "merchant": merchant.id,
            "amount": "5000.00",
            "currency": "KES",
            "term_days": 14,
            "purpose": "Buy stock",
        }, format="json")
        assert isinstance(response.data["id"], int)

    def test_new_request_status_is_pending(self, client, merchant):
        # I expect every new financing request to start in pending status
        response = client.post("/api/financing/requests/", {
            "merchant": merchant.id,
            "amount": "3000.00",
            "currency": "KES",
            "term_days": 30,
            "purpose": "Restock",
        }, format="json")
        assert response.data["status"] == "pending"

    def test_amount_below_minimum_returns_400(self, client, merchant):
        # I block tiny requests because they do not make sense for the platform
        response = client.post("/api/financing/requests/", {
            "merchant": merchant.id,
            "amount": "50.00",
            "currency": "KES",
            "term_days": 30,
            "purpose": "Too small",
        }, format="json")
        assert response.status_code == 400

    def test_duplicate_open_request_returns_400(self, client, merchant):
        # I stop a merchant from opening two active requests at once
        client.post("/api/financing/requests/", {
            "merchant": merchant.id,
            "amount": "5000.00",
            "currency": "KES",
            "term_days": 30,
            "purpose": "First request",
        }, format="json")
        response = client.post("/api/financing/requests/", {
            "merchant": merchant.id,
            "amount": "3000.00",
            "currency": "KES",
            "term_days": 30,
            "purpose": "Second request",
        }, format="json")
        assert response.status_code == 400

    def test_missing_purpose_returns_400(self, client, merchant):
        # I reject the request if the purpose field is missing
        response = client.post("/api/financing/requests/", {
            "merchant": merchant.id,
            "amount": "5000.00",
            "currency": "KES",
            "term_days": 30,
        }, format="json")
        assert response.status_code == 400

    def test_missing_merchant_returns_400(self, client):
        # I need a merchant on every request, otherwise the data is incomplete
        response = client.post("/api/financing/requests/", {
            "amount": "5000.00",
            "currency": "KES",
            "term_days": 30,
            "purpose": "No merchant",
        }, format="json")
        assert response.status_code == 400

    def test_list_financing_requests_returns_200_for_staff(self, staff_client):
        # I expect staff to be allowed into the financing request list
        response = staff_client.get("/api/financing/requests/")
        assert response.status_code == 200

    def test_list_financing_requests_has_results_key(self, staff_client):
        # I check this because I want the paginated response shape to stay consistent
        response = staff_client.get("/api/financing/requests/")
        assert "results" in response.data

    def test_list_financing_requests_has_count_key(self, staff_client):
        # I need the total count so pagination works the way the UI expects
        response = staff_client.get("/api/financing/requests/")
        assert "count" in response.data

    def test_patch_approved_request_cannot_be_changed(self, staff_client, merchant):
        # I stop approved requests from being flipped back later
        create_response = client_post = staff_client.post("/api/financing/requests/", {
            "merchant": merchant.id,
            "amount": "5000.00",
            "currency": "KES",
            "term_days": 30,
            "purpose": "Approved test",
        }, format="json")
        request_id = create_response.data["id"]

        staff_client.patch(f"/api/financing/requests/{request_id}/", {
            "status": "approved"
        }, format="json")

        response = staff_client.patch(f"/api/financing/requests/{request_id}/", {
            "status": "rejected"
        }, format="json")
        assert response.status_code == 400

    def test_financing_request_filter_by_status(self, staff_client, merchant):
        # I check this so filtering by status keeps working for staff review
        staff_client.post("/api/financing/requests/", {
            "merchant": merchant.id,
            "amount": "2000.00",
            "currency": "KES",
            "term_days": 30,
            "purpose": "Filter test",
        }, format="json")
        response = staff_client.get("/api/financing/requests/?status=pending")
        assert response.status_code == 200
        for item in response.data["results"]:
            assert item["status"] == "pending"


@pytest.mark.django_db
class TestAuditLogWritten:
    # I use this class to make sure important actions are getting logged

    def test_audit_log_written_when_staff_accesses_list(self, staff_client):
        # I check that a list access really creates an audit trail entry
        before_count = AuditLog.objects.count()
        staff_client.get("/api/financing/requests/")
        after_count = AuditLog.objects.count()
        assert after_count == before_count + 1

    def test_audit_log_has_correct_action(self, staff_client):
        # I want the action field to show exactly what happened
        staff_client.get("/api/financing/requests/")
        log = AuditLog.objects.order_by("-timestamp").first()
        assert log.action == "list_access"

    def test_audit_log_has_correct_resource(self, staff_client):
        # I need the resource name recorded so the log stays useful later
        staff_client.get("/api/financing/requests/")
        log = AuditLog.objects.order_by("-timestamp").first()
        assert log.resource == "FinancingRequest"

    def test_audit_log_written_on_status_update(self, staff_client, merchant):
        # I check this because status changes should always leave a trail
        create_resp = staff_client.post("/api/financing/requests/", {
            "merchant": merchant.id,
            "amount": "5000.00",
            "currency": "KES",
            "term_days": 30,
            "purpose": "Audit on update test",
        }, format="json")
        request_id = create_resp.data["id"]

        before_count = AuditLog.objects.filter(action="status_update").count()
        staff_client.patch(f"/api/financing/requests/{request_id}/", {
            "status": "approved"
        }, format="json")
        after_count = AuditLog.objects.filter(action="status_update").count()
        assert after_count == before_count + 1