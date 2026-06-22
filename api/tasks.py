from celery import shared_task
from celery.utils.log import get_task_logger

logger = get_task_logger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def send_alert(self, financing_request_id: int, merchant_id: int, event: str) -> str:
    # This runs in the background after a financing request is created or updated.
    # The field agent gets his 201 immediately he doesn't wait for this.
    # if the alert fails, Celery tries again up to 3 times.
    # Just like how M-PESA works here,  you get "processing" instantly,
    # the SMS confirmation arrives separately a few seconds later.
    from .models import AlertLog, FinancingRequest, Merchant

    try:
        req = FinancingRequest.objects.get(id=financing_request_id)
        merchant = Merchant.objects.get(id=merchant_id)

        if event == "created":
            msg = (
                f"Hi {merchant.name}, your financing request of "
                f"{req.amount} {req.currency} was received. Ref #{req.id}."
            )
        elif event == "approved":
            msg = f"Good news {merchant.name} — request #{req.id} was approved."
        elif event == "rejected":
            msg = f"Sorry {merchant.name}, request #{req.id} was not approved this time."
        else:
            msg = f"Update on your request #{req.id}: {event}"

     
        AlertLog.objects.create(
            merchant=merchant,
            financing_request=req,
            message=msg,
            status="sent",
        )

        logger.info("[ALERT SENT] merchant=%s request=#%s event=%s", merchant.name, financing_request_id, event)
        return f"sent — {merchant.name}"

    except FinancingRequest.DoesNotExist:
        # Log and don't retry means the record is genuinely missing.
        logger.error("[ALERT FAILED] FinancingRequest #%s not found", financing_request_id)
        return "failed: request not found"

    except Merchant.DoesNotExist:
        logger.error("[ALERT FAILED] Merchant #%s not found", merchant_id)
        return "failed: merchant not found"

    except Exception as exc:
        # Unexpected error means retry up to max_retries times with a 30s delay.
        logger.warning("[ALERT RETRY] attempt=%s error=%s", self.request.retries, exc)
        raise self.retry(exc=exc)