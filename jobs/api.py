import os

from django.conf import settings
from rest_framework import mixins, serializers, viewsets
from .models import TranscriptionJob

ALLOWED_EXTENSIONS = {
    ".mp3", ".wav", ".m4a", ".ogg", ".opus", ".flac", ".aac",
    ".mp4", ".mkv", ".webm", ".mov", ".avi",
}
class JobSerializer(serializers.ModelSerializer):
    queue_position = serializers.SerializerMethodField()

    class Meta:
        model = TranscriptionJob
        fields = (
            "id", "file", "diarize", "speakers", "status", "queue_position",
            "text", "segments", "error", "created_at", "started_at", "finished_at",
        )
        read_only_fields = (
            "status", "text", "segments", "error",
            "created_at", "started_at", "finished_at",
        )

    def get_queue_position(self, obj):
        if obj.status != TranscriptionJob.Status.PENDING:
            return None
        ahead = TranscriptionJob.objects.filter(
            status=TranscriptionJob.Status.PENDING, id__lt=obj.id
        ).count()
        return ahead + 1
    def validate_file(self, f):
        ext = os.path.splitext(f.name)[1].lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise serializers.ValidationError("Неподдерживаемый формат файла.")
        if f.size > settings.MAX_UPLOAD_MB * 1024 * 1024:
            raise serializers.ValidationError(f"Файл больше {settings.MAX_UPLOAD_MB} МБ.")
        return f

class JobViewSet(mixins.CreateModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = TranscriptionJob.objects.all()
    serializer_class = JobSerializer