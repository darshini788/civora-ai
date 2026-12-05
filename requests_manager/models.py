from django.conf import settings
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
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="citizen_requests",
    )
    request_id = models.CharField(max_length=32, unique=True)
    citizen_name = models.CharField(max_length=120)
    citizen_email = models.EmailField(default="citizen@example.com")
    phone = models.CharField(max_length=20, blank=True)
    gender = models.CharField(max_length=30, blank=True)
    dob = models.CharField(max_length=30, blank=True)
    address = models.TextField(blank=True)
    state = models.CharField(max_length=80, blank=True)
    district = models.CharField(max_length=80, blank=True)
    pincode = models.CharField(max_length=20, blank=True)
    role = models.CharField(max_length=80, blank=True)
    family_income = models.PositiveIntegerField(null=True, blank=True)
    education = models.CharField(max_length=120, blank=True)
    category = models.CharField(max_length=80, blank=True)

    # Auto-fetched attachments for each application
    applicant_photo = models.ImageField(upload_to="application_vault/photos/", blank=True, null=True)
    signature_photo = models.ImageField(upload_to="application_vault/signatures/", blank=True, null=True)
    id_document_photo = models.FileField(upload_to="application_vault/documents/", blank=True, null=True)
    fingerprint_scan = models.FileField(upload_to="application_vault/fingerprints/", blank=True, null=True)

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
