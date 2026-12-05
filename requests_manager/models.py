from django.db import models
from django.utils import timezone


class CitizenRequest(models.Model):
    STATUS_CHOICES = [
        ("APPROVAL_PENDING", "Citizen Approval Pending"),
        ("APPROVED", "Approved"),
        ("SUBMITTED", "Submitted (Confirmed)"),
        ("ACKNOWLEDGED", "Acknowledged"),
        ("UNDER_REVIEW", "Under Review"),
        ("RESOLVED", "Resolved / Closed"),
        ("DECLINED", "Declined"),
    ]
    request_id = models.CharField(max_length=32, unique=True)
    citizen_name = models.CharField(max_length=120)
    citizen_email = models.EmailField(default="citizen@example.com")
    scheme_name = models.CharField(max_length=180, default="Scholarship Scheme")
    problem_description = models.TextField()
    matched_department = models.CharField(max_length=200)
    channel_info = models.CharField(max_length=220)
    portal_url = models.URLField(default="https://pgportal.gov.in/")
    subject_line = models.CharField(max_length=200)
    generated_letter = models.TextField()
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default="APPROVAL_PENDING")
    receipt_code = models.CharField(max_length=64, blank=True)
    audit_trail = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    def log_event(self, text: str):
        ts = timezone.localtime(timezone.now()).strftime("%Y-%m-%d %H:%M:%S")
        self.audit_trail = f"{self.audit_trail}\n[{ts}] {text}".strip()

    def __str__(self):
        return f"{self.request_id} ({self.status})"
