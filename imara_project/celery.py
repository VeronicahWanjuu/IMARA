import os
from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "imara_project.settings")

# I named it after the project so Celery knows which settings to load.
app = Celery("imara_project")
app.config_from_object("django.conf:settings", namespace="CELERY")

app.autodiscover_tasks()