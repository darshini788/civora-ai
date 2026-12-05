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
    phone = models.CharField(max_length=20, blank=True)
    address = models.TextField(blank=True)
    role = models.CharField(max_length=80, default="Student", blank=True)
    family_income = models.PositiveIntegerField(null=True, blank=True)
    education = models.CharField(max_length=120, blank=True)
    category = models.CharField(max_length=80, blank=True)
    photo = models.ImageField(upload_to="profile_photos/", blank=True, null=True)

    @property
    def annual_income(self):
        return self.family_income

    def __str__(self):
        return self.full_name or self.user.username


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def ensure_citizen_profile(sender, instance, created, **kwargs):
    if created:
        CitizenProfile.objects.get_or_create(user=instance)
