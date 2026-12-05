from django.conf import settings
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver


class CitizenProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="citizen_profile",
    )
    full_name = models.CharField(max_length=150, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    gender = models.CharField(max_length=30, blank=True)
    dob = models.CharField(max_length=30, blank=True)
    address = models.TextField(blank=True)
    state = models.CharField(max_length=80, blank=True)
    district = models.CharField(max_length=80, blank=True)
    pincode = models.CharField(max_length=20, blank=True)
    role = models.CharField(max_length=80, default="Student", blank=True)
    family_income = models.PositiveIntegerField(null=True, blank=True)
    education = models.CharField(max_length=120, blank=True)
    category = models.CharField(max_length=80, blank=True)

    # Reusable application attachments vault
    photo = models.ImageField(upload_to="profile_vault/photos/", blank=True, null=True)
    signature_photo = models.ImageField(upload_to="profile_vault/signatures/", blank=True, null=True)
    id_document_photo = models.FileField(upload_to="profile_vault/documents/", blank=True, null=True)
    fingerprint_scan = models.FileField(upload_to="profile_vault/fingerprints/", blank=True, null=True)

    @property
    def annual_income(self):
        return self.family_income

    def __str__(self):
        return self.full_name or self.user.username


class CitizenVaultPhoto(models.Model):
    profile = models.ForeignKey(
        CitizenProfile,
        on_delete=models.CASCADE,
        related_name="vault_photos",
    )
    file = models.FileField(upload_to="profile_vault/extra/")
    label = models.CharField(max_length=120, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.label or self.file.name


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def ensure_citizen_profile(sender, instance, created, **kwargs):
    if created:
        CitizenProfile.objects.get_or_create(user=instance)
