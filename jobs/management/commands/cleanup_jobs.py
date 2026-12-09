from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from jobs.models import TranscriptionJob


class Command(BaseCommand):
    help = "Удаляет задания и файлы старше срока хранения"

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=settings.RETENTION_DAYS)
        parser.add_argument("--dry-run", action="store_true",
                            help="только показать, что будет удалено")

    def handle(self, *args, **options):
        border = timezone.now() - timedelta(days=options["days"])
        old = TranscriptionJob.objects.filter(created_at__lt=border).exclude(
            status__in=[TranscriptionJob.Status.PENDING, TranscriptionJob.Status.PROCESSING]
        )
        count = 0
        for job in old:
            if options["dry_run"]:
                self.stdout.write(f"Будет удалено: задание {job.id}, {job.file.name}")
            else:
                job.file.delete(save=False)  # файл с диска
                job.delete()                 # запись из базы
            count += 1
        verb = "найдено" if options["dry_run"] else "удалено"
        self.stdout.write(f"Готово, {verb}: {count}")