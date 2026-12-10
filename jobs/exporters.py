import csv
import io
import json


def fmt_time(sec, comma=False):
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    sep = "," if comma else "."
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def merge_by_speaker(segments):
    """Склеивает подряд идущие реплики одного говорящего в абзац."""
    blocks = []
    for seg in segments:
        speaker = seg.get("speaker") or ""
        if blocks and blocks[-1]["speaker"] == speaker:
            blocks[-1]["text"] += " " + seg["text"]
            blocks[-1]["end"] = seg["end"]
        else:
            blocks.append({
                "speaker": speaker, "start": seg["start"],
                "end": seg["end"], "text": seg["text"],
            })
    return blocks


def to_txt(segments, timestamps=True, speakers=True):
    parts = []
    for b in merge_by_speaker(segments):
        head = []
        if speakers and b["speaker"]:
            head.append(b["speaker"])
        if timestamps:
            head.append(f"[{fmt_time(b['start'])[:8]}]")
        line = " ".join(head)
        parts.append(f"{line}\n{b['text']}" if line else b["text"])
    return "\n\n".join(parts) + "\n"


def to_md(segments, timestamps=True, speakers=True):
    parts = []
    for b in merge_by_speaker(segments):
        head = []
        if speakers and b["speaker"]:
            head.append(f"**{b['speaker']}**")
        if timestamps:
            head.append(f"`{fmt_time(b['start'])[:8]}`")
        line = " ".join(head)
        parts.append(f"{line}\n\n{b['text']}" if line else b["text"])
    return "\n\n".join(parts) + "\n"


def _cue_text(seg, speakers):
    if speakers and seg.get("speaker"):
        return f"{seg['speaker']}: {seg['text']}"
    return seg["text"]


def to_srt(segments, timestamps=True, speakers=True):
    out = []
    for i, seg in enumerate(segments, 1):
        start = fmt_time(seg["start"], comma=True)
        end = fmt_time(seg["end"], comma=True)
        out.append(f"{i}\n{start} --> {end}\n{_cue_text(seg, speakers)}\n")
    return "\n".join(out)


def to_vtt(segments, timestamps=True, speakers=True):
    out = ["WEBVTT\n"]
    for seg in segments:
        start, end = fmt_time(seg["start"]), fmt_time(seg["end"])
        out.append(f"{start} --> {end}\n{_cue_text(seg, speakers)}\n")
    return "\n".join(out)


def to_csv(segments, timestamps=True, speakers=True):
    buf = io.StringIO()
    writer = csv.writer(buf)
    header = []
    if timestamps:
        header += ["start", "end"]
    if speakers:
        header.append("speaker")
    header.append("text")
    writer.writerow(header)
    for seg in segments:
        row = []
        if timestamps:
            row += [seg["start"], seg["end"]]
        if speakers:
            row.append(seg.get("speaker") or "")
        row.append(seg["text"])
        writer.writerow(row)
    return buf.getvalue()


def to_json(segments, timestamps=True, speakers=True):
    items = []
    for seg in segments:
        item = {}
        if timestamps:
            item["start"], item["end"] = seg["start"], seg["end"]
        if speakers:
            item["speaker"] = seg.get("speaker")
        item["text"] = seg["text"]
        items.append(item)
    return json.dumps({"segments": items}, ensure_ascii=False, indent=2)


FORMATS = {
    "txt": (to_txt, "text/plain"),
    "md": (to_md, "text/markdown"),
    "srt": (to_srt, "application/x-subrip"),
    "vtt": (to_vtt, "text/vtt"),
    "csv": (to_csv, "text/csv"),
    "json": (to_json, "application/json"),
}