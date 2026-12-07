import time

from django.core.management.base import BaseCommand

from jobs.models import TranscriptionJob
from jobs.processing import process_job


class Command(BaseCommand):
    help = "Берёт задания из очереди по одному и распознаёт их"

    def handle(self, *args, **options):
        # если воркер раньше упал посреди задания, вернуть его в очередь
        TranscriptionJob.objects.filter(
            status=TranscriptionJob.Status.PROCESSING
        ).update(status=TranscriptionJob.Status.PENDING)

        self.stdout.write("Воркер запущен. Остановить: Ctrl+C")
        while True:
            job = (
                TranscriptionJob.objects.filter(status=TranscriptionJob.Status.PENDING)
                .order_by("id")
                .first()
            )
            if job is None:
                time.sleep(2)
                continue
            self.stdout.write(f"Задание {job.id}: начинаю")
            process_job(job)
            self.stdout.write(f"Задание {job.id}: {job.status}")