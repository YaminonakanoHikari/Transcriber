from rest_framework import mixins, serializers, viewsets
from stt_ru import Transcriber

from .models import TranscriptionJob

_transcriber = None


def get_transcriber():
    global _transcriber
    if _transcriber is None:
        _transcriber = Transcriber()  # модель грузится один раз
    return _transcriber


class JobSerializer(serializers.ModelSerializer):
    class Meta:
        model = TranscriptionJob
        fields = ("id", "file", "status", "text", "error", "created_at")
        read_only_fields = ("status", "text", "error", "created_at")


class JobViewSet(mixins.CreateModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = TranscriptionJob.objects.all()
    serializer_class = JobSerializer

    def perform_create(self, serializer):
        job = serializer.save()
        try:
            result = get_transcriber().transcribe(job.file.path)
            job.text = " ".join(s.text for s in result.segments)
            job.status = TranscriptionJob.Status.DONE
        except Exception as e:  # noqa: BLE001
            job.error = str(e)
            job.status = TranscriptionJob.Status.FAILED
        job.save()