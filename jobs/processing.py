from django.utils import timezone
from stt_ru import Transcriber

from .models import TranscriptionJob

_transcriber = None


def get_transcriber():
    global _transcriber
    if _transcriber is None:
        _transcriber = Transcriber(diarize=True)  # модели грузятся один раз
    return _transcriber


def process_job(job):
    job.status = TranscriptionJob.Status.PROCESSING
    job.started_at = timezone.now()
    job.save()
    try:
        result = get_transcriber().transcribe(
            job.file.path, diarize=job.diarize, speakers=job.speakers
        )
        job.segments = [
            {
                "start": round(s.start, 1),
                "end": round(s.end, 1),
                "speaker": getattr(s, "speaker", None),
                "speaker_id": getattr(s, "speaker_id", None),
                "text": s.text.strip(),
            }
            for s in result.segments
        ]
        job.text = " ".join(x["text"] for x in job.segments)
        job.status = TranscriptionJob.Status.DONE
    except Exception as e:  # noqa: BLE001
        job.error = str(e)
        job.status = TranscriptionJob.Status.FAILED
    job.finished_at = timezone.now()
    job.save()