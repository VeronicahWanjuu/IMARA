from django.contrib import admin
from .models import Merchant, LendingPartner, FinancingRequest, AlertLog

admin.site.register(Merchant)
admin.site.register(LendingPartner)
admin.site.register(FinancingRequest)
admin.site.register(AlertLog)