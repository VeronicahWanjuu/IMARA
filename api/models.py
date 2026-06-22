from django.db import models


class Merchant(models.Model):
    # Field names
    # name, registration_number, contact_email.
    name: str = models.CharField(max_length=255)
    registration_number: str = models.CharField(max_length=100, unique=True)
    contact_email: str = models.EmailField(unique=True)
    is_active: bool = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return self.name


class LendingPartner(models.Model):
    # Lenders see the financing request list, they need their own record
    # so we can track who reviewed what later on.
    company_name: str = models.CharField(max_length=255)
    contact_email: str = models.EmailField(unique=True)
    interest_rate = models.DecimalField(max_digits=5, decimal_places=2)
    is_active: bool = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return self.company_name


class FinancingRequest(models.Model):
    # Three statuses only,,Brian the field agent needs a simple answer:
    # waiting, yes, or no.
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    STATUS_CHOICES = [
        (PENDING, "Pending"),
        (APPROVED, "Approved"),
        (REJECTED, "Rejected"),
    ]

    merchant = models.ForeignKey(
        Merchant,
        on_delete=models.PROTECT,
        related_name="financing_requests",
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    # DecimalField for money hence rounding errors on KES/RWF
    currency: str = models.CharField(max_length=10, default="KES")
    term_days: int = models.PositiveIntegerField(default=30)
    purpose: str = models.TextField()
    status: str = models.CharField(max_length=20, choices=STATUS_CHOICES, default=PENDING)
    lender = models.ForeignKey(
        LendingPartner,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_requests",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"Request #{self.id} — {self.merchant.name} — {self.amount} {self.currency}"


class AlertLog(models.Model):
    # Every alert attempt writes a row here.
    merchant = models.ForeignKey(
        Merchant,
        on_delete=models.CASCADE,
        related_name="alert_logs",
    )
    financing_request = models.ForeignKey(
        FinancingRequest,
        on_delete=models.CASCADE,
        related_name="alert_logs",
        null=True,
        blank=True,
    )
    message: str = models.TextField()
    status: str = models.CharField(max_length=20, default="sent")
    attempted_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"Alert → {self.merchant.name} at {self.attempted_at}"