from pathlib import Path

services_code = '''import json
import os
import re
import shutil
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

def _register_nvidia_dlls():
    if sys.platform != "win32":
        return
    venv_site = Path(sys.prefix) / "Lib" / "site-packages" / "nvidia"
    if not venv_site.exists():
        return
    paths = []
    for bin_dir in venv_site.glob("*/bin"):
        if bin_dir.is_dir():
            paths.append(str(bin_dir))
            if hasattr(os, "add_dll_directory"):
                try:
                    os.add_dll_directory(str(bin_dir))
                except OSError:
                    pass
    if paths:
        os.environ["PATH"] = os.pathsep.join(paths) + os.pathsep + os.environ.get("PATH", "")

_register_nvidia_dlls()

import yt_dlp
from faster_whisper import WhisperModel
from .config import DEVICE, COMPUTE_TYPE, MODEL_SIZE, FALLBACK_MODEL, FFMPEG, FFPROBE, MAX_UPLOAD_MB

_model: Optional[WhisperModel] = None
_model_label = None
_url_cache: dict[str, Path] = {}

def get_model():
    global _model, _model_label
    if _model is not None:
        return _model, _model_label
    try:
        _model = WhisperModel(MODEL_SIZE, device=DEVICE, compute_type=COMPUTE_TYPE)
        _model_label = {"model": MODEL_SIZE, "device": DEVICE, "compute_type": COMPUTE_TYPE}
    except Exception as gpu_error:
        _model = WhisperModel(FALLBACK_MODEL, device="cpu", compute_type="int8")
        _model_label = {"model": FALLBACK_MODEL, "device": "cpu", "compute_type": "int8",
                        "fallback_reason": str(gpu_error)[:300]}
    return _model, _model_label

def is_valid_youtube_url(raw: str) -> bool:
    try:
        u = urlparse(raw.strip())
        if u.scheme not in ("http", "https"):
            return False
        host = u.netloc.lower().removeprefix("www.")
        if host not in ("youtube.com", "m.youtube.com", "youtu.be", "youtube-nocookie.com"):
            return False
        if host == "youtu.be":
            return len(u.path.strip("/")) > 0
        return ("v=" in u.query) or any(u.path.startswith(p) for p in ("/shorts/", "/embed/", "/live/"))
    except Exception:
        return False

def download_youtube_video(url: str, upload_dir: Path) -> Path:
    clean_url = url.strip()
    if not is_valid_youtube_url(clean_url):
        raise ValueError("URL YouTube tidak valid.")

    cached = _url_cache.get(clean_url)
    if cached and cached.exists() and cached.stat().st_size > 0:
        info = probe_video(cached)
        if info.get("width") and info.get("height"):
            return cached
        cached.unlink(missing_ok=True)
        _url_cache.pop(clean_url, None)

    file_id = uuid.uuid4().hex
    out_tmpl = str(upload_dir / f"{file_id}.%(ext)s")
    ffmpeg_bin = shutil.which(FFMPEG)
    ydl_opts = {
        "format": (
            "bestvideo[vcodec^=avc1][ext=mp4]+bestaudio[ext=m4a]/"
            "bestvideo[vcodec!=none][ext=mp4]+bestaudio[ext=m4a]/"
            "best[vcodec!=none][ext=mp4]/best[vcodec!=none]"
        ) if ffmpeg_bin else "best[vcodec!=none][ext=mp4]/best[vcodec!=none]",
        "outtmpl": out_tmpl,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "max_filesize": MAX_UPLOAD_MB * 1024 * 1024,
    }
    if ffmpeg_bin:
        ydl_opts["merge_output_format"] = "mp4"
        ydl_opts["ffmpeg_location"] = ffmpeg_bin

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.extract_info(clean_url, download=True)

    downloaded = upload_dir / f"{file_id}.mp4"
    if not downloaded.exists():
        matches = list(upload_dir.glob(f"{file_id}.*"))
        if not matches:
            raise RuntimeError("File hasil unduhan YouTube tidak ditemukan.")
        downloaded = matches[0]

    info = probe_video(downloaded)
    if not info.get("width") or not info.get("height"):
        downloaded.unlink(missing_ok=True)
        raise RuntimeError("Video YouTube yang terunduh tidak memiliki track gambar. Coba perbarui yt-dlp atau gunakan video lain.")

    _url_cache[clean_url] = downloaded
    return downloaded

def probe_video(path: Path):
    cmd = [FFPROBE, "-v", "error", "-show_entries",
           "format=duration:stream=codec_type,width,height", "-of", "json", str(path)]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    data = json.loads(result.stdout or "{}")
    duration = float(data.get("format", {}).get("duration", 0))
    video = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
    return {"duration": duration, "width": video.get("width"), "height": video.get("height")}

def transcribe(path: Path, language: Optional[str] = None):
    global _model, _model_label
    model, info = get_model()
    lang = None if not language or language.lower() in ("auto", "auto detect") else language
    try:
        segments, meta = model.transcribe(str(path), language=lang, beam_size=5, vad_filter=True)
        rows = [{"start": round(s.start, 3), "end": round(s.end, 3), "text": s.text.strip()}
                for s in segments]
    except RuntimeError as e:
        err_msg = str(e).lower()
        if any(k in err_msg for k in ("cublas", "cudnn", "cuda")):
            _model = WhisperModel(FALLBACK_MODEL, device="cpu", compute_type="int8")
            _model_label = {"model": FALLBACK_MODEL, "device": "cpu", "compute_type": "int8",
                            "fallback_reason": str(e)[:300]}
            model, info = _model, _model_label
            segments, meta = model.transcribe(str(path), language=lang, beam_size=5, vad_filter=True)
            rows = [{"start": round(s.start, 3), "end": round(s.end, 3), "text": s.text.strip()}
                    for s in segments]
        else:
            raise
    return {"language": meta.language, "language_probability": meta.language_probability,
            "segments": rows, "model": info}

def detect_clips(segments, max_clips=5, min_duration=25, max_duration=60):
    terms = ["ternyata", "akhirnya", "gila", "mustahil", "berhasil", "gagal", "menang",
             "kalah", "rahasia", "wow", "serius", "epic", "luar biasa", "tidak mungkin",
             "kaget", "menangis", "ketawa", "marah", "insane", "wait", "what", "crazy"]
    candidates = []
    for i, seg in enumerate(segments):
        start = max(0.0, seg["start"] - 5)
        end_limit = start + max_duration
        window = [s for s in segments if s["start"] >= start and s["start"] <= end_limit]
        if not window:
            continue
        text = " ".join(s["text"] for s in window)
        low = text.lower()
        hits = sum(1 for term in terms if term in low)
        emph = len(re.findall(r"[!?]", text))
        density = len(window)
        duration = min(max_duration, max(min_duration, window[-1]["end"] - start))
        score = min(98, 48 + hits * 7 + min(8, emph) * 2 + min(12, density))
        if score < 57:
            continue
        if any(abs(c["start"] - start) < 20 for c in candidates):
            continue
        candidates.append({"id": len(candidates)+1, "title": text[:90],
                           "start": round(start, 2), "end": round(start+duration, 2),
                           "score": int(score),
                           "reason": f"{hits} kata sinyal · {emph} tanda penekanan · {density} segmen"})
    return sorted(candidates, key=lambda x: x["score"], reverse=True)[:max(1, min(20, max_clips))]

def render_clip(source: Path, output: Path, start: float, end: float, aspect: str):
    duration = end - start
    if start < 0 or duration <= 0 or duration > 600:
        raise ValueError("Rentang klip tidak valid (durasi maksimal 10 menit).")
    info = probe_video(source)
    if not info.get("width") or not info.get("height"):
        raise ValueError("File sumber tidak memiliki gambar/video (hanya audio).")
    if aspect == "9:16":
        vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
    elif aspect == "1:1":
        vf = "scale=1080:1080:force_original_aspect_ratio=increase,crop=1080:1080"
    else:
        vf = "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2"
    cmd = [
        FFMPEG, "-y", "-ss", str(start), "-i", str(source), "-t", str(duration),
        "-map", "0:v:0", "-map", "0:a:0?",
        "-vf", vf, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "21",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(output)
    ]
    subprocess.run(cmd, capture_output=True, text=True, check=True)
    return output
'''

Path(r"D:\CLIP\backend\app\services.py").write_text(services_code, encoding="utf-8")

upload_dir = Path(r"D:\CLIP\backend\data\uploads")
if upload_dir.exists():
    for f in upload_dir.iterdir():
        if f.is_file():
            f.unlink(missing_ok=True)

print("services.py berhasil diperbarui dan cache unduhan lama dibersihkan!")
