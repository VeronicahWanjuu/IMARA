"""
Testing the Imara models directly:  merchants, financing requests, audit logs.
This is where I verify the database layer works correctly before we test APIs.
"""
import pytest
from django.contrib.auth.models import User
from api.models import Merchant, FinancingRequest, LendingPartner, AlertLog, AuditLog


@pytest.mark.django_db
class TestMerchantModel:
    # I test the Merchant model to make sure it handles creation and validation

    def test_merchant_str_returns_name(self):
        # I check the string representation so when I look at merchants in admin or logs, I see the actual name not some ID
        m = Merchant.objects.create(
            name="Esther Mwangi Provisions",
            registration_number="IMARA-M-001",
            contact_email="esther@provisions.co.ke",
        )
        assert str(m) == "Esther Mwangi Provisions"

    def test_merchant_is_active_by_default(self):
        # I verify that merchants are active when I create them,  this matters for filtering later
        m = Merchant.objects.create(
            name="Grace Wanjiru Stores",
            registration_number="IMARA-M-002",
            contact_email="grace@wanjiru.co.ke",
        )
        assert m.is_active is True

    def test_duplicate_email_raises_error(self):
        # I tested this because I had a bug where duplicate emails slipped through and broke matching later
        Merchant.objects.create(
            name="Esther",
            registration_number="IMARA-M-010",
            contact_email="duplicate@test.com",
        )
        with pytest.raises(Exception):
            Merchant.objects.create(
                name="Other",
                registration_number="IMARA-M-011",
                contact_email="duplicate@test.com",
            )

    def test_duplicate_registration_number_raises_error(self):
        # I also check registration numbers because those need to be unique that's how we identify merchants
        Merchant.objects.create(
            name="Esther",
            registration_number="IMARA-M-SAME",
            contact_email="esther2@test.com",
        )
        with pytest.raises(Exception):
            Merchant.objects.create(
                name="Other",
                registration_number="IMARA-M-SAME",
                contact_email="other2@test.com",
            )


@pytest.mark.django_db
class TestFinancingRequestModel:
    # I verify financing requests store data correctly and have the right defaults

    def setup_method(self):
        # I create Esther as a merchant for all these tests
        self.merchant = Merchant.objects.create(
            name="Esther Mwangi Provisions",
            registration_number="IMARA-M-003",
            contact_email="esther3@provisions.co.ke",
        )

    def test_financing_request_defaults_to_pending(self):
        # I check that when a merchant applies for financing, it starts as PENDING,  Brian can't approve it immediately
        req = FinancingRequest.objects.create(
            merchant=self.merchant, 
            amount="15000.00",
            currency="KES",
            term_days=30,
            purpose="Restock before school term",
        )
        assert req.status == FinancingRequest.PENDING

    def test_financing_request_str_includes_merchant_name(self):
        # I verify the request shows which merchant it's for - this is useful when listing all requests
        req = FinancingRequest.objects.create(
            merchant=self.merchant,
            amount="5000.00",
            currency="KES",
            term_days=14,
            purpose="Buy maize flour",
        )
        assert "Esther Mwangi Provisions" in str(req)


@pytest.mark.django_db
class TestAuditLogModel:
    # I test audit logs because I need to track who did what - this is important for compliance

    def test_audit_log_records_action(self):
        # I check that when Neema accesses something, it gets recorded with the right details
        user = User.objects.create_user(username="neema", password="pass1234")
        log = AuditLog.objects.create(
            user=user,
            request_user="neema",
            action="list_access",
            resource="FinancingRequest",
            detail="accessed financing request list",
        )
        assert log.action == "list_access"
        assert log.request_user == "neema"