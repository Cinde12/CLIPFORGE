from pathlib import Path

services_code = '''import json
import re
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse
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
        return cached

    file_id = uuid.uuid4().hex
    out_tmpl = str(upload_dir / f"{file_id}.%(ext)s")
    ffmpeg_bin = shutil.which(FFMPEG)
    ydl_opts = {
        "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best" if ffmpeg_bin else "best[ext=mp4]/best",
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
    model, info = get_model()
    lang = None if not language or language.lower() in ("auto", "auto detect") else language
    segments, meta = model.transcribe(str(path), language=lang, beam_size=5, vad_filter=True)
    rows = [{"start": round(s.start, 3), "end": round(s.end, 3), "text": s.text.strip()}
            for s in segments]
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
    if aspect == "9:16":
        vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
    elif aspect == "1:1":
        vf = "scale=1080:1080:force_original_aspect_ratio=increase,crop=1080:1080"
    else:
        vf = "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2"
    cmd = [FFMPEG, "-y", "-ss", str(start), "-i", str(source), "-t", str(duration),
           "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(output)]
    subprocess.run(cmd, capture_output=True, text=True, check=True)
    return output
'''

main_code = '''import asyncio
import uuid
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from .config import UPLOAD_DIR, OUTPUT_DIR, MAX_UPLOAD_MB, FFMPEG, FFPROBE
from .services import probe_video, transcribe, detect_clips, render_clip, download_youtube_video

app = FastAPI(title="CLIPFORGE Local AI Backend", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
ALLOWED = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}

async def save_upload(file: UploadFile) -> Path:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED:
        raise HTTPException(400, "Format video harus MP4, MOV, MKV, WEBM, atau M4V.")
    target = UPLOAD_DIR / f"{uuid.uuid4().hex}{suffix}"
    size = 0
    try:
        with target.open("wb") as out:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_MB * 1024 * 1024:
                    raise HTTPException(413, f"Ukuran file melebihi batas {MAX_UPLOAD_MB} MB.")
                out.write(chunk)
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return target

async def resolve_source(file: Optional[UploadFile], url: Optional[str]) -> Path:
    if file is not None and file.filename:
        return await save_upload(file)
    if url and url.strip():
        try:
            return await asyncio.to_thread(download_youtube_video, url.strip(), UPLOAD_DIR)
        except ValueError as e:
            raise HTTPException(400, str(e))
        except Exception as e:
            raise HTTPException(422, f"Gagal mengunduh video YouTube: {str(e)[:300]}")
    raise HTTPException(400, "Unggah file video atau masukkan URL YouTube terlebih dahulu.")

@app.get("/health")
def health():
    import shutil
    return {"status": "ok", "service": "CLIPFORGE Local AI",
            "ffmpeg": bool(shutil.which(FFMPEG)), "ffprobe": bool(shutil.which(FFPROBE)),
            "target_gpu": "NVIDIA CUDA", "configured_model": "small"}

@app.post("/media/metadata")
async def metadata(file: Optional[UploadFile] = File(None), url: Optional[str] = Form(None)):
    path = await resolve_source(file, url)
    try:
        return {"filename": file.filename if file else path.name, **probe_video(path)}
    except FileNotFoundError:
        raise HTTPException(503, "FFprobe tidak ditemukan. Instal FFmpeg dan tambahkan ke PATH.")
    except Exception as e:
        raise HTTPException(422, f"Video tidak dapat dibaca: {str(e)[:250]}")

@app.post("/transcribe")
async def transcribe_media(file: Optional[UploadFile] = File(None), url: Optional[str] = Form(None),
                           language: Optional[str] = Form("auto")):
    path = await resolve_source(file, url)
    try:
        info = probe_video(path)
        result = transcribe(path, language)
        return {"video": info, **result}
    except FileNotFoundError:
        raise HTTPException(503, "FFprobe tidak ditemukan. Instal FFmpeg dan tambahkan ke PATH.")
    except Exception as e:
        raise HTTPException(500, f"Transkripsi gagal: {str(e)[:400]}")

@app.post("/analyze")
async def analyze(file: Optional[UploadFile] = File(None), url: Optional[str] = Form(None),
                  language: Optional[str] = Form("auto"), max_clips: int = Form(5),
                  min_duration: int = Form(25), max_duration: int = Form(60)):
    path = await resolve_source(file, url)
    try:
        info = probe_video(path)
        transcript = transcribe(path, language)
        clips = detect_clips(transcript["segments"], max_clips, min_duration, max_duration)
        return {"video": info, "transcript": transcript, "clips": clips,
                "analysis_type": "transcript_heuristics",
                "notice": "Skor momen berbasis teks/transkrip, bukan pemahaman visual adegan."}
    except Exception as e:
        raise HTTPException(500, f"Analisis gagal: {str(e)[:400]}")

@app.post("/export")
async def export_clip(file: Optional[UploadFile] = File(None), url: Optional[str] = Form(None),
                      start: float = Form(...), end: float = Form(...), aspect: str = Form("9:16")):
    if aspect not in {"9:16", "1:1", "16:9"}:
        raise HTTPException(400, "Rasio harus 9:16, 1:1, atau 16:9.")
    source = await resolve_source(file, url)
    output = OUTPUT_DIR / f"clipforge-{uuid.uuid4().hex}.mp4"
    try:
        render_clip(source, output, start, end, aspect)
        return FileResponse(output, media_type="video/mp4", filename="clipforge-export.mp4")
    except FileNotFoundError:
        raise HTTPException(503, "FFmpeg tidak ditemukan. Instal FFmpeg dan tambahkan ke PATH.")
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, f"Export gagal: {str(e)[:400]}")
'''

Path(r"D:\CLIP\backend\app\services.py").write_text(services_code, encoding="utf-8")
Path(r"D:\CLIP\backend\app\main.py").write_text(main_code, encoding="utf-8")

page_path = Path(r"D:\CLIP\app\page.tsx")
s = page_path.read_text(encoding="utf-8")

s = s.replace(
    "setNotice('Metadata YouTube berhasil dimuat. Untuk transkripsi dan ekspor, unggah file video lokal yang kamu miliki atau berizin untuk diproses.');",
    "setNotice('Metadata YouTube berhasil dimuat. Klik Jalankan AI Scan untuk mengunduh dan menganalisis video secara otomatis.');"
)
s = s.replace(
    "if(!localFile){setNotice(meta?'URL YouTube berhasil dimuat untuk preview, tetapi analisis AI dan ekspor belum mendukung URL langsung. Silakan gunakan tab Upload file untuk memilih video lokal yang kamu miliki atau berizin untuk diproses.':'Tambahkan URL YouTube atau upload video terlebih dahulu.');return;}setBusy(true);setNotice('AI sedang mentranskripsi video dan mencari kandidat klip. Proses pertama dapat lebih lama karena model Whisper perlu dimuat.');try{const [minD,maxD]=duration.split('-').map(Number);const form=new FormData();form.append('file',localFile);",
    "const trimmedUrl=url.trim();if(!localFile&&!trimmedUrl){setNotice('Tambahkan URL YouTube atau upload video terlebih dahulu.');return;}setBusy(true);setNotice(localFile?'AI sedang mentranskripsi video dan mencari kandidat klip. Proses pertama dapat lebih lama karena model Whisper perlu dimuat.':'Mengunduh video YouTube lalu menjalankan AI Scan. Mohon tunggu...');try{const [minD,maxD]=duration.split('-').map(Number);const form=new FormData();if(localFile){form.append('file',localFile);}else{form.append('url',trimmedUrl);}"
)
s = s.replace(
    "if(!localFile){setNotice('Untuk mengekspor MP4, unggah file sumber yang kamu miliki atau berizin untuk edit. URL YouTube hanya digunakan untuk preview.');picker.current?.click();return;}if(end-start<1){setNotice('Atur rentang klip yang valid.');return;}setExportState('FFmpeg sedang membuat MP4...');setBusy(true);try{const form=new FormData();form.append('file',localFile);",
    "const trimmedUrl=url.trim();if(!localFile&&!trimmedUrl){setNotice('Untuk mengekspor MP4, masukkan URL YouTube atau unggah file video terlebih dahulu.');picker.current?.click();return;}if(end-start<1){setNotice('Atur rentang klip yang valid.');return;}setExportState('FFmpeg sedang membuat MP4...');setBusy(true);try{const form=new FormData();if(localFile){form.append('file',localFile);}else{form.append('url',trimmedUrl);}"
)

page_path.write_text(s, encoding="utf-8")
print("SEMUA FILE (services.py, main.py, page.tsx) BERHASIL DIPERBARUI!")
