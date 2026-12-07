from rest_framework import mixins, serializers, viewsets

from .models import TranscriptionJob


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


class JobViewSet(mixins.CreateModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = TranscriptionJob.objects.all()
    serializer_class = JobSerializer