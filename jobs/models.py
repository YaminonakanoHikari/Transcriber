from django.conf import settings
from django.db import models


class TranscriptionJob(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "В очереди"
        PROCESSING = "processing", "В обработке"
        DONE = "done", "Готово"
        FAILED = "failed", "Ошибка"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="jobs",
    )
    file = models.FileField(upload_to="uploads/")
    diarize = models.BooleanField(default=True)
    speakers = models.PositiveSmallIntegerField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    text = models.TextField(blank=True)
    segments = models.JSONField(default=list, blank=True)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    original_segments = models.JSONField(default=list, blank=True)
    edited_at = models.DateTimeField(null=True, blank=True)
    
class Term(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="terms"
    )
    wrong = models.CharField("Как пишет модель", max_length=200)
    right = models.CharField("Как правильно", max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("owner", "wrong")
        ordering = ("wrong",)

    def __str__(self):
        return f"{self.wrong} → {self.right}"