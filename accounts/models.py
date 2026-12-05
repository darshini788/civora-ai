from django.db import models
from django.contrib.auth.models import User


class CitizenProfile(models.Model):
    ROLE_CHOICES = [
        ("Student", "Student"),
        ("Farmer", "Farmer"),
        ("Pensioner", "Pensioner"),
        ("MSME", "Small Business Owner"),
        ("General", "General Citizen"),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=40, choices=ROLE_CHOICES, default="Student")
    family_income = models.IntegerField(default=230000)
    education = models.CharField(max_length=80, default="Undergraduate")
    category = models.CharField(max_length=50, default="OBC")

    def __str__(self):
        return f"{self.user.username} ({self.role})"
