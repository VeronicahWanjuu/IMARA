"""
Testing the Imara models directly.
This is where I check the database rules, defaults, and string output before the API layer.
"""
import pytest
from django.contrib.auth.models import User
from api.models import Merchant, FinancingRequest, LendingPartner, AlertLog, AuditLog


@pytest.mark.django_db
class TestMerchantModel:

    def test_merchant_str_returns_name(self):
        # I check this so I see the merchant name instead of a plain object label
        m = Merchant.objects.create(
            name="Esther Mwangi Provisions",
            registration_number="IMARA-M-001",
            contact_email="esther@provisions.co.ke",
        )
        assert str(m) == "Esther Mwangi Provisions"

    def test_merchant_is_active_by_default(self):
        # I expect new merchants to start active unless I explicitly change it
        m = Merchant.objects.create(
            name="Grace Wanjiru Stores",
            registration_number="IMARA-M-002",
            contact_email="grace@wanjiru.co.ke",
        )
        assert m.is_active is True

    def test_merchant_created_at_is_set_automatically(self):
        # I want the model to timestamp itself when I create a merchant
        m = Merchant.objects.create(
            name="Kamau Hardware",
            registration_number="IMARA-M-003",
            contact_email="kamau@hardware.co.ke",
        )
        assert m.created_at is not None

    def test_duplicate_email_raises_error(self):
        # I test this because duplicate merchant emails should not slip through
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
        # I keep registration numbers unique because that is how I identify merchants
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

    def test_merchant_created_by_can_be_null(self):
        # I allow null here so merchants can be created even when nobody is logged in
        m = Merchant.objects.create(
            name="Null Creator Test",
            registration_number="IMARA-M-099",
            contact_email="nullcreator@test.com",
            created_by=None,
        )
        assert m.created_by is None

    def test_merchant_created_by_stores_user(self):
        # I check that the model keeps track of who created the merchant
        user = User.objects.create_user(username="brian_agent", password="pass1234")
        m = Merchant.objects.create(
            name="Brian Merchant",
            registration_number="IMARA-M-098",
            contact_email="brianm@test.com",
            created_by=user,
        )
        assert m.created_by == user


@pytest.mark.django_db
class TestFinancingRequestModel:
    # I use this class to check the default behaviour for financing requests

    def setup_method(self):
        # I create Esther once here so the financing request tests stay clean
        self.merchant = Merchant.objects.create(
            name="Esther Mwangi Provisions",
            registration_number="IMARA-M-FR-001",
            contact_email="esther_fr@provisions.co.ke",
        )

    def test_financing_request_defaults_to_pending(self):
        # I expect every new request to start pending until someone reviews it
        req = FinancingRequest.objects.create(
            merchant=self.merchant,
            amount="15000.00",
            currency="KES",
            term_days=30,
            purpose="Restock before school term",
        )
        assert req.status == FinancingRequest.PENDING

    def test_financing_request_str_includes_merchant_name(self):
        # I want the request label to show which merchant it belongs to
        req = FinancingRequest.objects.create(
            merchant=self.merchant,
            amount="5000.00",
            currency="KES",
            term_days=14,
            purpose="Buy maize flour",
        )
        assert "Esther Mwangi Provisions" in str(req)

    def test_financing_request_str_includes_amount(self):
        # I also expect the amount to show up because that is the useful part when listing requests
        req = FinancingRequest.objects.create(
            merchant=self.merchant,
            amount="9999.00",
            currency="KES",
            term_days=14,
            purpose="Restock",
        )
        assert "9999" in str(req)

    def test_financing_request_reviewed_at_is_null_by_default(self):
        # I check this because a new request should not look reviewed before anyone touches it
        req = FinancingRequest.objects.create(
            merchant=self.merchant,
            amount="1000.00",
            currency="KES",
            term_days=30,
            purpose="Test",
        )
        assert req.reviewed_at is None

    def test_status_constants_are_correct(self):
        # I check these constants because the views and tests depend on the exact values
        assert FinancingRequest.PENDING == "pending"
        assert FinancingRequest.APPROVED == "approved"
        assert FinancingRequest.REJECTED == "rejected"

    def test_financing_request_lender_can_be_null(self):
        # I allow lender to be empty at first because not every request is assigned immediately
        req = FinancingRequest.objects.create(
            merchant=self.merchant,
            amount="2000.00",
            currency="KES",
            term_days=30,
            purpose="No lender yet",
        )
        assert req.lender is None


@pytest.mark.django_db
class TestLendingPartnerModel:
    # I use this class to check lender records behave cleanly too

    def test_lending_partner_str_returns_company_name(self):
        # I want the company name to show up when I print a lender record
        lender = LendingPartner.objects.create(
            company_name="KCB Group",
            contact_email="api@kcb.co.ke",
            interest_rate="12.50",
        )
        assert str(lender) == "KCB Group"

    def test_lending_partner_is_active_by_default(self):
        # I expect new lenders to be active unless I switch them off later
        lender = LendingPartner.objects.create(
            company_name="Equity Bank",
            contact_email="api@equity.co.ke",
            interest_rate="14.00",
        )
        assert lender.is_active is True


@pytest.mark.django_db
class TestAlertLogModel:
    # I use this class to make sure alert tracking stores the right info

    def test_alert_log_str_includes_merchant_name(self):
        # I want the alert log to clearly show which merchant it belongs to
        merchant = Merchant.objects.create(
            name="Alert Test Merchant",
            registration_number="IMARA-AL-001",
            contact_email="alerttest@test.com",
        )
        log = AlertLog.objects.create(
            merchant=merchant,
            message="Your request was received",
            status="sent",
        )
        assert "Alert Test Merchant" in str(log)

    def test_alert_log_default_status_is_sent(self):
        # I check this because a fresh alert should already be marked as sent
        merchant = Merchant.objects.create(
            name="Status Test",
            registration_number="IMARA-AL-002",
            contact_email="statustest@test.com",
        )
        log = AlertLog.objects.create(
            merchant=merchant,
            message="Test message",
        )
        assert log.status == "sent"


@pytest.mark.django_db
class TestAuditLogModel:
    # I use this class to verify activity tracking and audit history

    def test_audit_log_records_action(self):
        # I check that the audit log stores the action and the user who triggered it
        user = User.objects.create_user(username="neema_audit", password="pass1234")
        log = AuditLog.objects.create(
            user=user,
            request_user="neema_audit",
            action="list_access",
            resource="FinancingRequest",
            detail="accessed financing request list",
        )
        assert log.action == "list_access"
        assert log.request_user == "neema_audit"

    def test_audit_log_user_can_be_null(self):
        # I allow null here so anonymous access attempts still get logged
        log = AuditLog.objects.create(
            user=None,
            request_user="anonymous",
            action="list_access",
            resource="FinancingRequest",
        )
        assert log.user is None
        assert log.request_user == "anonymous"

    def test_audit_log_ordered_by_newest_first(self):
        user = User.objects.create_user(username="neema_order", password="pass1234")
        log1 = AuditLog.objects.create(
            user=user, request_user="neema_order",
            action="first_action", resource="FinancingRequest",
        )
        log2 = AuditLog.objects.create(
            user=user, request_user="neema_order",
            action="second_action", resource="FinancingRequest",
        )
        logs = list(AuditLog.objects.all())
        assert logs[0].id == log2.id