from django.db import models
from django.utils import timezone


class GovernmentSource(models.Model):
    name = models.CharField(max_length=200)
    url = models.URLField()
    department = models.CharField(max_length=160, default="Ministry of Social Justice & Empowerment")
    target_group = models.CharField(max_length=60, default="Student")
    is_verified = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return self.name


class WebsiteSnapshot(models.Model):
    source = models.ForeignKey(GovernmentSource, on_delete=models.CASCADE, related_name="snapshots")
    extracted_text = models.TextField()
    content_hash = models.CharField(max_length=64)
    diff_summary = models.TextField(blank=True)
    change_classification = models.CharField(max_length=100, default="Baseline Captured")
    ai_explanation = models.TextField(blank=True)
    is_published = models.BooleanField(default=True)
    captured_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-captured_at"]


class DemoGovNotice(models.Model):
    scheme_title = models.CharField(max_length=200, default="PM YASASVI Scholarship 2026")
    income_limit = models.IntegerField(default=200000)
    deadline_text = models.CharField(max_length=100, default="30 September 2026")
    required_documents = models.IntegerField(default=4)
    allowed_education = models.CharField(max_length=120, default="Undergraduate")
    extra_note = models.TextField(
        default="Applications are invited from eligible students through the National Scholarship Portal."
    )
    updated_at = models.DateTimeField(auto_now=True)
