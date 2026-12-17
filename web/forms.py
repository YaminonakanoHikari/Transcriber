import os

from django import forms
from django.conf import settings

from jobs.api import ALLOWED_EXTENSIONS


class UploadForm(forms.Form):
    file = forms.FileField(label="Аудио- или видеозапись")
    diarize = forms.BooleanField(label="Разделять говорящих", required=False, initial=True)
    speakers = forms.IntegerField(
        label="Число говорящих (если известно)",
        required=False,
        min_value=1,
        max_value=20,
    )

    def clean_file(self):
        f = self.cleaned_data["file"]
        ext = os.path.splitext(f.name)[1].lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise forms.ValidationError("Неподдерживаемый формат файла.")
        if f.size > settings.MAX_UPLOAD_MB * 1024 * 1024:
            raise forms.ValidationError(f"Файл больше {settings.MAX_UPLOAD_MB} МБ.")
        return f

    

class TermForm(forms.Form):
    wrong = forms.CharField(label="Как пишет модель", max_length=200)
    right = forms.CharField(label="Как правильно", max_length=200)