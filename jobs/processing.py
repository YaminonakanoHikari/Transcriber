from django.utils import timezone
from stt_ru import Transcriber

from .models import TranscriptionJob
from .terms import apply_terms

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
        segments = [
            {
                "start": round(s.start, 1),
                "end": round(s.end, 1),
                "speaker": getattr(s, "speaker", None),
                "speaker_id": getattr(s, "speaker_id", None),
                "text": s.text.strip(),
            }
            for s in result.segments
        ]

        terms = list(job.owner.terms.values_list("wrong", "right")) if job.owner else []
        if terms:
            corrected = [dict(s, text=apply_terms(s["text"], terms)) for s in segments]
            if corrected != segments:
                job.original_segments = segments  # что выдала модель до словаря
            segments = corrected

        job.segments = segments
        job.text = " ".join(x["text"] for x in segments)
        job.status = TranscriptionJob.Status.DONE
    except Exception as e:  # noqa: BLE001
        job.error = str(e)
        job.status = TranscriptionJob.Status.FAILED
    job.finished_at = timezone.now()
    job.save()