#!/usr/bin/env python3
"""
Сравнение двух движков распознавания на одной записи:
  gigaam  - GigaAM-v3 через stt-ru
  whisper - Whisper через faster-whisper (на процессоре, int8)

Каждый движок запускается в отдельном процессе, поэтому пик памяти
измеряется честно. Замеряются: загрузка модели, время распознавания,
скорость (во сколько раз быстрее реального времени), пик RAM, средняя
загрузка процессора и, если дать эталонный текст, точность (WER).

Установка:  python -m pip install faster-whisper psutil
Запуск:     python compare_asr.py meeting.mp3
            python compare_asr.py meeting.mp3 --reference meeting_ref.txt
            python compare_asr.py meeting.mp3 --whisper-model small

Первый запуск скачивает модели, поэтому для чистых цифр запусти дважды
и смотри второй результат.
"""
import argparse
import json
import platform
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def decode_with_ffmpeg(path: str):
    """Декодирует звук через ffmpeg в массив 16 кГц (без библиотеки av)."""
    import numpy as np

    raw = subprocess.run(
        ["ffmpeg", "-nostdin", "-loglevel", "error", "-i", path,
         "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
        capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32)


# ---------- рабочий процесс: один движок ----------

def worker(engine: str, audio: str, args) -> dict:
    t0 = time.perf_counter()
    if engine == "gigaam":
        from stt_ru import Transcriber

        model = Transcriber()
        load_s = time.perf_counter() - t0

        t0 = time.perf_counter()
        result = model.transcribe(audio)
        segments = list(result.segments)
        text = " ".join(s.text.strip() for s in segments)
        asr_s = time.perf_counter() - t0
        audio_s = max((getattr(s, "end", 0) or 0 for s in segments), default=0)
    else:
        from faster_whisper import WhisperModel

        model = WhisperModel(args.whisper_model, device="cpu", compute_type="int8")
        load_s = time.perf_counter() - t0

        t0 = time.perf_counter()
        samples = decode_with_ffmpeg(audio)
        segments, info = model.transcribe(
            samples,
            language="ru",
            beam_size=args.beam_size,
            vad_filter=True,
            condition_on_previous_text=False,
        )
        text = " ".join(s.text.strip() for s in segments)  # тут идёт вся работа
        asr_s = time.perf_counter() - t0
        audio_s = info.duration

    return {"load_s": load_s, "asr_s": asr_s, "audio_s": audio_s, "text": text}


# ---------- главный процесс: запуск и замеры ----------

def run_engine(engine: str, args) -> dict:
    import psutil

    with tempfile.TemporaryDirectory() as tmp:
        out_path = Path(tmp) / "result.json"
        cmd = [
            sys.executable, __file__, str(args.audio),
            "--worker", engine, "--out", str(out_path),
            "--whisper-model", args.whisper_model,
            "--beam-size", str(args.beam_size),
        ]
        proc = subprocess.Popen(cmd)
        root = psutil.Process(proc.pid)
        known = {}  # на Windows python из venv запускает дочерний процесс,
                    # поэтому считаем сумму по всему дереву процессов

        def sample():
            rss, cpu_now = 0, 0.0
            try:
                family = [root] + root.children(recursive=True)
            except psutil.Error:
                return 0, 0.0
            for c in family:
                p = known.get(c.pid)
                if p is None:
                    p = known[c.pid] = c
                    try:
                        p.cpu_percent(None)  # первый вызов только запоминает точку отсчёта
                    except psutil.Error:
                        pass
                try:
                    rss += p.memory_info().rss
                    cpu_now += p.cpu_percent(None)
                except psutil.Error:
                    pass
            return rss, cpu_now

        peak_rss, cpu = 0, []
        while proc.poll() is None:
            rss, cpu_now = sample()
            peak_rss = max(peak_rss, rss)
            cpu.append(cpu_now)
            time.sleep(0.2)

        if proc.returncode != 0 or not out_path.exists():
            raise SystemExit(f"Движок {engine} завершился с ошибкой (см. текст выше).")
        res = json.loads(out_path.read_text(encoding="utf-8"))

    cores = psutil.cpu_count(logical=True) or 1
    res["engine"] = engine
    res["ram_peak_mb"] = round(peak_rss / 1024 / 1024)
    res["cpu_avg_pct"] = round(sum(cpu) / max(len(cpu), 1) / cores)
    return res


def audio_duration(path: Path):
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", str(path)],
            capture_output=True, text=True, check=True).stdout.strip()
        return float(out)
    except Exception:  # noqa: BLE001 - ffprobe может быть не в PATH
        return None


def wer(ref: str, hyp: str) -> float:
    def norm(s):
        return re.findall(r"[а-яa-z0-9]+", s.lower().replace("ё", "е"))

    r, h = norm(ref), norm(hyp)
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            cur = d[j]
            d[j] = min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
            prev = cur
    return d[len(h)] / max(len(r), 1)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("audio", type=Path)
    p.add_argument("--whisper-model", default="large-v3-turbo",
                   help="large-v3-turbo | large-v3 | medium | small")
    p.add_argument("--beam-size", type=int, default=5)
    p.add_argument("--reference", type=Path, default=None,
                   help="текстовый файл с точной расшифровкой (для WER)")
    p.add_argument("--worker", choices=["gigaam", "whisper"], help=argparse.SUPPRESS)
    p.add_argument("--out", help=argparse.SUPPRESS)
    args = p.parse_args()

    if args.worker:  # режим одного движка
        res = worker(args.worker, str(args.audio), args)
        Path(args.out).write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
        return

    import psutil

    print(f"Процессор: {platform.processor()}, потоков: {psutil.cpu_count(logical=True)}, "
          f"RAM: {round(psutil.virtual_memory().total / 1024**3)} ГБ")
    dur = audio_duration(args.audio)

    out_dir = Path("compare_out")
    out_dir.mkdir(exist_ok=True)
    ref = args.reference.read_text(encoding="utf-8") if args.reference else None

    results = []
    for engine in ("gigaam", "whisper"):
        label = "GigaAM-v3 (stt-ru)" if engine == "gigaam" else f"Whisper {args.whisper_model}"
        print(f"\n>>> {label} ...")
        r = run_engine(engine, args)
        r["label"] = label
        audio_s = dur or r["audio_s"]
        r["audio_s"] = round(audio_s, 1)
        r["speed_x"] = round(audio_s / r["asr_s"], 2) if r["asr_s"] else 0
        if ref:
            r["wer_pct"] = round(wer(ref, r["text"]) * 100, 1)
        (out_dir / f"{engine}.txt").write_text(r["text"], encoding="utf-8")
        results.append(r)

    print("\n=== Итог ===")
    print(f"Запись: {results[0]['audio_s']} с")
    header = f"{'Движок':26}{'загрузка, с':>12}{'распозн., с':>13}{'скорость':>10}{'RAM, МБ':>9}{'CPU, %':>8}"
    if ref:
        header += f"{'WER, %':>8}"
    print(header)
    for r in results:
        line = (f"{r['label']:26}{r['load_s']:>12.1f}{r['asr_s']:>13.1f}"
                f"{'x' + str(r['speed_x']):>10}{r['ram_peak_mb']:>9}{r['cpu_avg_pct']:>8}")
        if ref:
            line += f"{r['wer_pct']:>8}"
        print(line)

    g, w = results
    fast = max(results, key=lambda r: r["speed_x"])
    slow = min(results, key=lambda r: r["speed_x"])
    lean = min(results, key=lambda r: r["ram_peak_mb"])
    print(f"\nБыстрее: {fast['label']} (в {fast['speed_x'] / max(slow['speed_x'], 1e-9):.1f} раза)")
    print(f"Меньше памяти: {lean['label']}")

    for r in results:
        r.pop("text")
    Path("compare_results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\nТексты: compare_out/*.txt, сводка: compare_results.json")


if __name__ == "__main__":
    main()
