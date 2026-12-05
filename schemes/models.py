from django.db import models


class Scheme(models.Model):
    title = models.CharField(max_length=200)
    department = models.CharField(max_length=160)
    target_group = models.CharField(max_length=60, default="Student")
    max_income = models.IntegerField(default=250000)
    allowed_education = models.CharField(max_length=120, default="Undergraduate")
    allowed_categories = models.CharField(max_length=120, default="SC,ST,OBC,EWS,General")
    deadline = models.CharField(max_length=80, default="31 October 2026")
    required_documents = models.IntegerField(default=5)
    official_url = models.URLField(default="http://127.0.0.1:8000/admin-monitor/demo-gov-portal/")
    description = models.TextField()

    def __str__(self):
        return self.title
