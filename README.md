# Сервис транскрибации КРСУ

Backend на Django + DRF. Распознавание: GigaAM-v3 (stt-ru), очередь заданий в БД.

## Запуск (Windows, PowerShell)

    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    copy .env.example .env
    python manage.py migrate
    python manage.py createsuperuser
    python manage.py runserver      # терминал 1
    python manage.py run_worker     # терминал 2

В `.env` нужно заменить SECRET_KEY на свой. Нужен ffmpeg в PATH.

## Документация API

http://127.0.0.1:8000/api/docs/
Файл схемы: schema.yml (`python manage.py spectacular --file schema.yml`).