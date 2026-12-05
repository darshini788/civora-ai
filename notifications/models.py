from django.db import models
from django.utils import timezone


class CitizenAlert(models.Model):
    title = models.CharField(max_length=200)
    message = models.TextField()
    target_group = models.CharField(max_length=60, default="Student")
    source_url = models.URLField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
