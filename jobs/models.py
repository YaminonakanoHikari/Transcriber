from django.db import models


class TranscriptionJob(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "В очереди"
        DONE = "done", "Готово"
        FAILED = "failed", "Ошибка"

    file = models.FileField(upload_to="uploads/")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    text = models.TextField(blank=True)
    error = models.TextField(blank=True)
    segments = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)