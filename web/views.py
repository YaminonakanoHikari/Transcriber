from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from jobs.exporters import fmt_time
from jobs.models import TranscriptionJob

from .forms import UploadForm

Status = TranscriptionJob.Status


@login_required
def home(request):
    return redirect("upload")


@login_required
def upload(request):
    form = UploadForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        job = TranscriptionJob.objects.create(
            owner=request.user,
            file=form.cleaned_data["file"],
            diarize=form.cleaned_data["diarize"],
            speakers=form.cleaned_data["speakers"],
        )
        messages.success(request, f"Запись принята, задание №{job.id} поставлено в очередь.")
        return redirect("job_detail", pk=job.id)
    return render(request, "web/upload.html", {"form": form})


@login_required
def job_list(request):
    jobs = TranscriptionJob.objects.filter(owner=request.user).order_by("-id")[:50]
    return render(request, "web/job_list.html", {"jobs": jobs})


@login_required
def job_detail(request, pk):
    job = get_object_or_404(TranscriptionJob, pk=pk, owner=request.user)

    original = job.original_segments or []
    rows = []
    prev = None
    for i, seg in enumerate(job.segments):
        speaker = seg.get("speaker") or "Говорящий"
        old_text = original[i]["text"] if i < len(original) else seg["text"]
        rows.append({
            "i": i,
            "speaker": speaker,
            "new_speaker": speaker != prev,
            "start": seg["start"],
            "time": fmt_time(seg["start"])[:8],
            "text": seg["text"],
            "edited": old_text != seg["text"],
            "original": old_text,
        })
        prev = speaker

    position = None
    if job.status == Status.PENDING:
        position = TranscriptionJob.objects.filter(
            status=Status.PENDING, id__lt=job.id
        ).count() + 1

    context = {
        "job": job,
        "rows": rows,
        "position": position,
        "active": job.status in (Status.PENDING, Status.PROCESSING),
    }
    return render(request, "web/job_detail.html", context)