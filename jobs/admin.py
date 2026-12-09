from django.contrib import admin

from .models import TranscriptionJob


@admin.register(TranscriptionJob)
class TranscriptionJobAdmin(admin.ModelAdmin):
    list_display = ("id", "file", "status", "diarize", "created_at", "started_at", "finished_at")
    list_filter = ("status", "diarize")
    ordering = ("-id",)
    readonly_fields = ("text", "segments", "error", "created_at", "started_at", "finished_at")
    actions = ["cancel_pending", "requeue"]

    @admin.action(description="Отменить выбранные (только те, что в очереди)")
    def cancel_pending(self, request, queryset):
        n = queryset.filter(status=TranscriptionJob.Status.PENDING).update(
            status=TranscriptionJob.Status.FAILED, error="отменено"
        )
        self.message_user(request, f"Отменено: {n}")

    @admin.action(description="Вернуть в очередь (упавшие и отменённые)")
    def requeue(self, request, queryset):
        n = queryset.filter(status=TranscriptionJob.Status.FAILED).update(
            status=TranscriptionJob.Status.PENDING, error=""
        )
        self.message_user(request, f"Возвращено в очередь: {n}")