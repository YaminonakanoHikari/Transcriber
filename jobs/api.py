import os

from django.conf import settings
from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_field
from rest_framework import generics, mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from . import exporters
from .models import TranscriptionJob

ALLOWED_EXTENSIONS = {
    ".mp3", ".wav", ".m4a", ".ogg", ".opus", ".flac", ".aac",
    ".mp4", ".mkv", ".webm", ".mov",
}


class JobSerializer(serializers.ModelSerializer):
    queue_position = serializers.SerializerMethodField()

    class Meta:
        model = TranscriptionJob
        fields = (
            "id", "file", "diarize", "speakers", "status", "queue_position",
            "text", "segments", "error", "created_at", "started_at",
            "finished_at", "edited_at",
        )
        read_only_fields = (
            "status", "text", "segments", "error",
            "created_at", "started_at", "finished_at", "edited_at",
        )

    @extend_schema_field(serializers.IntegerField(allow_null=True))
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


class JobListSerializer(JobSerializer):
    class Meta(JobSerializer.Meta):
        fields = (
            "id", "file", "diarize", "speakers", "status", "queue_position",
            "created_at", "started_at", "finished_at",
        )


class SegmentEditSerializer(serializers.Serializer):
    index = serializers.IntegerField(min_value=0)
    text = serializers.CharField(allow_blank=True, max_length=5000)


class JobEditSerializer(serializers.Serializer):
    speakers = serializers.DictField(
        child=serializers.CharField(max_length=100),
        required=False,
        help_text="Переименование говорящих: {\"Говорящий 1\": \"Иванов И.И.\"}",
    )
    segments = SegmentEditSerializer(many=True, required=False)


class MeSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    username = serializers.CharField()
    is_staff = serializers.BooleanField()


class MeView(generics.RetrieveAPIView):
    """Кто сейчас вошёл в систему."""

    serializer_class = MeSerializer

    def get_object(self):
        return self.request.user


class JobViewSet(
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = JobSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # генерация документации
            return TranscriptionJob.objects.none()
        qs = TranscriptionJob.objects.filter(owner=self.request.user).order_by("-id")
        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)
        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(file__icontains=search)
        return qs

    def get_serializer_class(self):
        if self.action == "list":
            return JobListSerializer
        return JobSerializer

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    @extend_schema(request=JobEditSerializer, responses=JobSerializer)
    @action(detail=True, methods=["post"], url_path="edit")
    def edit(self, request, pk=None):
        """Исправить текст реплик и/или переименовать говорящих."""
        job = self.get_object()
        if job.status != TranscriptionJob.Status.DONE:
            return Response({"detail": "Редактировать можно только готовое задание."},
                            status=status.HTTP_400_BAD_REQUEST)

        ser = JobEditSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data

        segments = [dict(s) for s in job.segments]
        for item in data.get("segments", []):
            if item["index"] >= len(segments):
                return Response({"detail": f"Нет реплики с номером {item['index']}."},
                                status=status.HTTP_400_BAD_REQUEST)
            segments[item["index"]]["text"] = item["text"].strip()

        renames = {k: v.strip() for k, v in data.get("speakers", {}).items() if v.strip()}
        for seg in segments:
            if seg.get("speaker") in renames:
                seg["speaker"] = renames[seg["speaker"]]

        if not job.original_segments:  # оригинал от модели сохраняем один раз
            job.original_segments = job.segments
        job.segments = segments
        job.text = " ".join(s["text"] for s in segments if s["text"])
        job.edited_at = timezone.now()
        job.save()
        return Response(JobSerializer(job, context={"request": request}).data)

    @extend_schema(
        parameters=[
            OpenApiParameter("type", str, enum=list(exporters.FORMATS),
                             description="Формат файла"),
            OpenApiParameter("timestamps", bool, description="Время: 1 или 0, по умолчанию 1"),
            OpenApiParameter("speakers", bool,
                             description="Имена говорящих: 1 или 0, по умолчанию 1"),
        ],
        responses={200: OpenApiTypes.BINARY},
    )
    @action(detail=True, methods=["get"], url_path="export")
    def export(self, request, pk=None):
        job = self.get_object()
        if job.status != TranscriptionJob.Status.DONE:
            return Response({"detail": "Задание ещё не готово."},
                            status=status.HTTP_400_BAD_REQUEST)

        kind = request.query_params.get("type", "txt").lower()
        if kind not in exporters.FORMATS:
            allowed = ", ".join(exporters.FORMATS)
            return Response({"detail": f"type должен быть одним из: {allowed}"},
                            status=status.HTTP_400_BAD_REQUEST)

        def flag(name):
            return request.query_params.get(name, "1").lower() not in ("0", "false", "no")

        func, content_type = exporters.FORMATS[kind]
        content = func(job.segments, timestamps=flag("timestamps"), speakers=flag("speakers"))
        if kind == "csv":
            content = "\ufeff" + content  # чтобы Excel правильно показал кириллицу

        response = HttpResponse(content, content_type=f"{content_type}; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="transcript_{job.id}.{kind}"'
        return response