from rest_framework import serializers
from decimal import Decimal
from .models import Merchant, LendingPartner, FinancingRequest, AlertLog


class MerchantSerializer(serializers.ModelSerializer):
    class Meta:
        model = Merchant
        fields = ["id", "name", "registration_number", "contact_email", "is_active", "created_at"]
        read_only_fields = ["id", "created_at", "is_active"]

    def validate_contact_email(self, value: str) -> str:
        # I check duplicates manually so I can return a clear message.
        existing = Merchant.objects.filter(contact_email=value)
        if self.instance:
            existing = existing.exclude(pk=self.instance.pk)
        if existing.exists():
            raise serializers.ValidationError("a merchant with this email already exists")
        return value

    def validate_registration_number(self, value: str) -> str:
        existing = Merchant.objects.filter(registration_number=value)
        if self.instance:
            existing = existing.exclude(pk=self.instance.pk)
        if existing.exists():
            raise serializers.ValidationError("this registration number is already taken")
        return value


class LendingPartnerSerializer(serializers.ModelSerializer):
    class Meta:
        model = LendingPartner
        fields = ["id", "company_name", "contact_email", "interest_rate", "is_active", "created_at"]
        read_only_fields = ["id", "created_at", "is_active"]

    def validate_interest_rate(self, value: Decimal) -> Decimal:
        if value <= Decimal("0"):
            raise serializers.ValidationError("interest rate must be greater than zero")
        return value


class FinancingRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = FinancingRequest
        fields = [
            "id", "merchant", "amount", "currency",
            "term_days", "purpose", "status", "lender",
            "reviewed_at", "created_at",
        ]
        read_only_fields = ["id", "status", "lender", "reviewed_at", "created_at"]

    def validate_amount(self, value: Decimal) -> Decimal:
        if value < Decimal("1000.00"):
            raise serializers.ValidationError("amount must be at least 1000")
        return value

    def validate_merchant(self, merchant: Merchant) -> Merchant:
        if not merchant.is_active:
            raise serializers.ValidationError("this merchant account is not active")
        return merchant

    def validate(self, data: dict) -> dict:
        # One open request per merchant at a time.
        # Stops Esther from accidentally stacking two loans.
        merchant = data.get("merchant")
        if merchant:
            open_one = FinancingRequest.objects.filter(
                merchant=merchant,
                status__in=[FinancingRequest.PENDING, FinancingRequest.APPROVED],
            ).exists()
            if open_one:
                raise serializers.ValidationError(
                    {"merchant": "this merchant already has an open financing request"}
                )
        return data


class FinancingRequestStatusSerializer(serializers.ModelSerializer):
    # Separate serializer for status updates so field agents cannot
    # approve their own requests by sending status=approved on creation.
    class Meta:
        model = FinancingRequest
        fields = ["status", "lender", "reviewed_at"]

    def validate_status(self, value: str) -> str:
        instance = self.instance
        if instance and instance.status != FinancingRequest.PENDING:
            raise serializers.ValidationError(
                "a request that has been decided cannot be changed again"
            )
        return value


class AlertLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AlertLog
        fields = ["id", "merchant", "financing_request", "message", "status", "attempted_at"]
        read_only_fields = ["id", "attempted_at"]