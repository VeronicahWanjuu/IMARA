"""
Testing the Imara API: health checks, merchants, and all the auth. 
This is where I verify the core endpoints work like they should.
"""
import pytest
from django.contrib.auth.models import User
from rest_framework.test import APIClient
from rest_framework.authtoken.models import Token
from api.models import Merchant, FinancingRequest, LendingPartner


@pytest.fixture
def client():
    # I use this for endpoints that don't need auth
    return APIClient()


@pytest.fixture
def staff_client():
    # I create a staff user the way Neema would have a staff account at Imara HQ
    user = User.objects.create_user(
        username="amina_staff", password="StaffPass123!", is_staff=True
    )
    token, _ = Token.objects.get_or_create(user=user)
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
    return c


@pytest.fixture
def auth_client():
    # Regular authenticated user like Brian the field agent
    user = User.objects.create_user(username="brian", password="FieldPass123!")
    token, _ = Token.objects.get_or_create(user=user)
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
    return c


@pytest.fixture
def merchant(db):
    # I created this fixture with Esther one of the merchants we're testing with
    return Merchant.objects.create(
        name="Esther Mwangi Provisions",
        registration_number="IMARA-M-001",
        contact_email="esther@provisions.co.ke",
    )


@pytest.mark.django_db
class TestHealthCheck:
    # I check if the health endpoint is alive and responding

    def test_health_returns_200(self, client):
        # This is my basic check , does the endpoint even respond?
        response = client.get("/api/health/")
        assert response.status_code == 200

    def test_health_returns_ok_status(self, client):
        # I also verify the response actually says "ok" so we know it's working
        response = client.get("/api/health/")
        assert response.data["status"] == "ok"


@pytest.mark.django_db
class TestMerchantAPI:
    # These tests verify I can create merchants and that the system validates properly

    def test_create_merchant_returns_201(self, client):
        # I use this to ensure creating a new merchant works and gives us the right status code
        response = client.post("/api/merchants/", {
            "name": "Imena Grocers",
            "registration_number": "IMARA-M-001",
            "contact_email": "ops@imenagrocers.test",
        }, format="json")
        assert response.status_code == 201
        assert "id" in response.data

    def test_create_merchant_id_is_integer(self, client):
        # I check that the ID returned is actually an integer, this catches type issues early
        response = client.post("/api/merchants/", {
            "name": "Kamau Hardware",
            "registration_number": "IMARA-M-002",
            "contact_email": "kamau@hardware.co.ke",
        }, format="json")
        assert isinstance(response.data["id"], int)

    def test_get_merchant_detail_returns_200(self, client, merchant, auth_client):
        # I verify that when Brian logs in and pulls a merchant, he gets the right data
        response = auth_client.get(f"/api/merchants/{merchant.id}/")
        assert response.status_code == 200
        assert response.data["id"] == merchant.id

    def test_duplicate_email_returns_400(self, client):
        # I use this to make sure the system rejects duplicate emails,  this happened before and broke things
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

    def test_missing_name_returns_400(self, client):
        # I test this because merchants without names don't make sense  the system should reject it
        response = client.post("/api/merchants/", {
            "registration_number": "IMARA-M-005",
            "contact_email": "noname@test.com",
        }, format="json")
        assert response.status_code == 400

    def test_invalid_email_returns_400(self, client):
        response = client.post("/api/merchants/", {
            "name": "Bad Email Merchant",
            "registration_number": "IMARA-M-006",
            "contact_email": "not-an-email",
        }, format="json")
        assert response.status_code == 400


@pytest.mark.django_db
class TestFinancingRequestAPI:

    def test_create_financing_request_returns_201(self, client, merchant):
        response = client.post("/api/financing/requests/", {
            "merchant": merchant.id,
            "amount": "1200.00",
            "currency": "RWF",
            "term_days": 30,
            "purpose": "Inventory restock",
        }, format="json")
        assert response.status_code == 201
        assert "id" in response.data

    def test_create_financing_request_id_is_integer(self, client, merchant):
        response = client.post("/api/financing/requests/", {
            "merchant": merchant.id,
            "amount": "5000.00",
            "currency": "KES",
            "term_days": 14,
            "purpose": "Buy stock",
        }, format="json")
        assert isinstance(response.data["id"], int)

    def test_amount_below_minimum_returns_400(self, client, merchant):
        # I set a minimum of 100 so Esther cannot submit a request for 50 shillings
        response = client.post("/api/financing/requests/", {
            "merchant": merchant.id,
            "amount": "50.00",
            "currency": "KES",
            "term_days": 30,
            "purpose": "Too small",
        }, format="json")
        assert response.status_code == 400

    def test_duplicate_open_request_returns_400(self, client, merchant):
        # A merchant cannot have two open requests at the same time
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

    def test_list_financing_requests_returns_200_for_staff(self, staff_client, merchant):
        response = staff_client.get("/api/financing/requests/")
        assert response.status_code == 200

    def test_list_financing_requests_has_results_key(self, staff_client):
        response = staff_client.get("/api/financing/requests/")
        assert "results" in response.data