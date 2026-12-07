from pathlib import Path

services_code = r'''import json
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
_transcript_cache: dict[str, list[dict]] = {}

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
        raise RuntimeError("Video YouTube tidak memiliki track gambar. Coba perbarui yt-dlp atau gunakan video lain.")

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

def _run_whisper(audio_path: Path, lang: Optional[str], offset: float = 0.0):
    global _model, _model_label
    model, info = get_model()
    for attempt in range(2):
        try:
            segments, meta = model.transcribe(
                str(audio_path),
                language=lang,
                beam_size=5,
                vad_filter=True,
                word_timestamps=True,
            )
            rows = []
            for s in segments:
                words = []
                if getattr(s, "words", None):
                    for w in s.words:
                        wt = (w.word or "").strip()
                        if wt:
                            words.append({
                                "word": wt,
                                "start": round(float(w.start) + offset, 3),
                                "end": round(float(w.end) + offset, 3),
                            })
                rows.append({
                    "start": round(float(s.start) + offset, 3),
                    "end": round(float(s.end) + offset, 3),
                    "text": s.text.strip(),
                    "words": words,
                })
            return rows, meta.language, meta.language_probability, info
        except RuntimeError as e:
            err_msg = str(e).lower()
            if attempt == 0 and any(k in err_msg for k in ("cublas", "cudnn", "cuda")):
                _model = WhisperModel(FALLBACK_MODEL, device="cpu", compute_type="int8")
                _model_label = {"model": FALLBACK_MODEL, "device": "cpu", "compute_type": "int8",
                                "fallback_reason": str(e)[:300]}
                model, info = _model, _model_label
                continue
            raise

def transcribe(path: Path, language: Optional[str] = None,
               clip_start: Optional[float] = None, clip_end: Optional[float] = None):
    lang = None if not language or language.lower() in ("auto", "auto detect") else language

    if clip_start is not None and clip_end is not None and clip_end > clip_start:
        temp_wav = path.parent / f"slice-{uuid.uuid4().hex}.wav"
        try:
            cmd = [
                FFMPEG, "-y", "-ss", str(clip_start), "-i", str(path),
                "-t", str(clip_end - clip_start),
                "-vn", "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1", str(temp_wav)
            ]
            subprocess.run(cmd, capture_output=True, text=True, check=True)
            rows, det_lang, prob, info = _run_whisper(temp_wav, lang, offset=clip_start)
        finally:
            temp_wav.unlink(missing_ok=True)
    else:
        rows, det_lang, prob, info = _run_whisper(path, lang, offset=0.0)

    _transcript_cache[str(path)] = rows
    return {
        "language": det_lang,
        "language_probability": prob,
        "segments": rows,
        "model": info,
    }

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

def _ass_timestamp(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = int(round((sec - int(sec)) * 100))
    if cs >= 100:
        cs = 99
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

def _clean_ass_text(text: str, upper: bool = True) -> str:
    cleaned = re.sub(r"[{}\\]", "", text).strip()
    return cleaned.upper() if upper else cleaned

def build_ass_overlays(
    segments: Optional[list[dict]],
    clip_start: float,
    clip_end: float,
    ass_path: Path,
    aspect: str,
    layout_mode: str = "standard",
    burn_subtitles: bool = True,
    hook_text: str = "",
    watermark_text: str = "",
) -> bool:
    is_split = layout_mode == "split_cam"
    if is_split or aspect == "9:16":
        play_x, play_y, font_size = 1080, 1920, 64
        # In split_cam mode, place spoken subtitles right on the middle seam (y ~ 960)
        sub_margin_v = 928 if is_split else 210
        hook_margin_v = 1030 if is_split else 135
    elif aspect == "1:1":
        play_x, play_y, font_size, sub_margin_v, hook_margin_v = 1080, 1080, 56, 115, 80
    else:
        play_x, play_y, font_size, sub_margin_v, hook_margin_v = 1920, 1080, 60, 95, 70

    duration = max(0.1, clip_end - clip_start)
    events = []

    # 1. Optional Top-Left Watermark Badge (e.g., @metaclipper / @clipforge)
    clean_wm = _clean_ass_text(watermark_text, upper=False)
    if clean_wm:
        events.append(
            f"Dialogue: 2,0:00:00.00,{_ass_timestamp(duration)},Watermark,,0,0,0,,{clean_wm}"
        )

    # 2. Optional Hook Banner Box (e.g., ORANG NORMAL MINUM AIR, WINDAH DIKEJAR POLISI)
    clean_hook = _clean_ass_text(hook_text, upper=True)
    if clean_hook:
        events.append(
            f"Dialogue: 1,0:00:00.00,{_ass_timestamp(duration)},HookBanner,,0,0,0,,{clean_hook}"
        )

    # 3. Dynamic Word-by-Word Cyan-Highlighted Spoken Subtitles
    if burn_subtitles and segments:
        word_items = []
        for seg in segments:
            s_start = float(seg.get("start", 0))
            s_end = float(seg.get("end", 0))
            if s_end <= clip_start or s_start >= clip_end:
                continue
            words = seg.get("words") or []
            if words:
                for w in words:
                    ws = float(w.get("start", s_start))
                    we = float(w.get("end", s_end))
                    wt = _clean_ass_text(str(w.get("word", "")), upper=True)
                    if wt and we > clip_start and ws < clip_end:
                        word_items.append({
                            "word": wt,
                            "start": max(0.0, ws - clip_start),
                            "end": max(0.05, min(duration, we - clip_start)),
                        })
            else:
                raw_words = [_clean_ass_text(x, upper=True) for x in str(seg.get("text", "")).split() if _clean_ass_text(x)]
                if raw_words:
                    rel_s = max(0.0, s_start - clip_start)
                    rel_e = min(duration, s_end - clip_start)
                    step = max(0.12, (rel_e - rel_s) / len(raw_words))
                    for idx, wt in enumerate(raw_words):
                        word_items.append({
                            "word": wt,
                            "start": rel_s + idx * step,
                            "end": min(rel_e, rel_s + (idx + 1) * step),
                        })

        chunks = []
        cur = []
        cur_chars = 0
        for item in word_items:
            w = item["word"]
            if cur and (len(cur) >= 3 or cur_chars + len(w) > 18):
                chunks.append(cur)
                cur = []
                cur_chars = 0
            cur.append(item)
            cur_chars += len(w) + 1
            if w.endswith((".", "!", "?", ",")) and len(cur) >= 2:
                chunks.append(cur)
                cur = []
                cur_chars = 0
        if cur:
            chunks.append(cur)

        for chunk in chunks:
            for active_idx, active_word in enumerate(chunk):
                ev_start = active_word["start"]
                ev_end = chunk[active_idx + 1]["start"] if active_idx + 1 < len(chunk) else active_word["end"]
                if ev_end <= ev_start:
                    ev_end = ev_start + 0.15
                parts = []
                for j, item in enumerate(chunk):
                    clean_w = re.sub(r"[.,!?;:\"]+$", "", item["word"]) or item["word"]
                    if j == active_idx:
                        parts.append(r"{\c&H00FFF000&}" + clean_w + r"{\c&H00FFFFFF&}")
                    else:
                        parts.append(clean_w)
                line_text = " ".join(parts)
                events.append(
                    f"Dialogue: 3,{_ass_timestamp(ev_start)},{_ass_timestamp(ev_end)},Default,,0,0,0,,{line_text}"
                )

    if not events:
        return False

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {play_x}
PlayResY: {play_y}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial Black,{font_size},&H00FFFFFF,&H00FFF000,&H00000000,&H96000000,-1,0,0,0,100,100,1,0,1,4.5,1.5,2,40,40,{sub_margin_v},1
Style: HookBanner,Consolas,32,&H00FFFFFF,&H00FFFFFF,&H260B0D12,&H260B0D12,-1,0,0,0,100,100,1,0,3,14,0,8,64,64,{hook_margin_v},1
Style: Watermark,Segoe UI,22,&H20FFFFFF,&H20FFFFFF,&H66000000,&H66000000,-1,0,0,0,100,100,0,0,3,6,0,7,34,34,30,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ass_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return True

def render_clip(
    source: Path,
    output: Path,
    start: float,
    end: float,
    aspect: str,
    burn_subtitles: bool = True,
    segments: Optional[list[dict]] = None,
    layout_mode: str = "standard",
    cam_position: str = "bottom_left",
    hook_text: str = "",
    watermark_text: str = "",
):
    duration = end - start
    if start < 0 or duration <= 0 or duration > 600:
        raise ValueError("Rentang klip tidak valid (durasi maksimal 10 menit).")
    info = probe_video(source)
    if not info.get("width") or not info.get("height"):
        raise ValueError("File sumber tidak memiliki gambar/video (hanya audio).")

    ass_file: Optional[Path] = None
    try:
        segs = segments if segments else _transcript_cache.get(str(source))
        if burn_subtitles and (not segs or not any(float(s.get("end", 0)) > start and float(s.get("start", 0)) < end for s in segs)):
            tr = transcribe(source, "auto", clip_start=start, clip_end=end)
            segs = tr.get("segments", [])

        candidate_ass = output.with_suffix(".ass")
        if build_ass_overlays(
            segments=segs,
            clip_start=start,
            clip_end=end,
            ass_path=candidate_ass,
            aspect=aspect,
            layout_mode=layout_mode,
            burn_subtitles=burn_subtitles,
            hook_text=hook_text,
            watermark_text=watermark_text,
        ):
            ass_file = candidate_ass

        if layout_mode == "split_cam":
            cam_coords = {
                "bottom_left": ("iw*0.01", "ih*0.54"),
                "bottom_right": ("iw*0.65", "ih*0.54"),
                "top_left": ("iw*0.01", "ih*0.02"),
                "top_right": ("iw*0.65", "ih*0.02"),
            }
            cx, cy = cam_coords.get(cam_position, ("iw*0.01", "ih*0.54"))
            top_chain = f"[0:v:0]crop=iw*0.34:ih*0.44:{cx}:{cy},scale=1080:960:force_original_aspect_ratio=increase,crop=1080:960[top]"
            bot_chain = "[0:v:0]scale=1080:960:force_original_aspect_ratio=increase,crop=1080:960[bot]"
            stack_chain = "[top][bot]vstack=inputs=2,drawbox=x=0:y=956:w=1080:h=8:color=black@0.75:t=fill"
            if ass_file is not None:
                escaped_ass = str(ass_file.resolve()).replace("\\", "/").replace(":", "\\:")
                stack_chain += f",ass='{escaped_ass}'"
            stack_chain += "[vout]"
            filter_complex = f"{top_chain};{bot_chain};{stack_chain}"

            cmd = [
                FFMPEG, "-y", "-ss", str(start), "-i", str(source), "-t", str(duration),
                "-filter_complex", filter_complex,
                "-map", "[vout]", "-map", "0:a:0?",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "21",
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(output)
            ]
        else:
            if aspect == "9:16":
                vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
            elif aspect == "1:1":
                vf = "scale=1080:1080:force_original_aspect_ratio=increase,crop=1080:1080"
            else:
                vf = "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2"

            if ass_file is not None:
                escaped_ass = str(ass_file.resolve()).replace("\\", "/").replace(":", "\\:")
                vf = f"{vf},ass='{escaped_ass}'"

            cmd = [
                FFMPEG, "-y", "-ss", str(start), "-i", str(source), "-t", str(duration),
                "-map", "0:v:0", "-map", "0:a:0?",
                "-vf", vf, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "21",
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(output)
            ]

        subprocess.run(cmd, capture_output=True, text=True, check=True)
        return output
    finally:
        if ass_file is not None:
            ass_file.unlink(missing_ok=True)
'''

main_code = r'''import asyncio
import json
import uuid
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from .config import UPLOAD_DIR, OUTPUT_DIR, MAX_UPLOAD_MB, FFMPEG, FFPROBE
from .services import probe_video, transcribe, detect_clips, render_clip, download_youtube_video

app = FastAPI(title="CLIPFORGE Local AI Backend", version="0.3.0")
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
        result = await asyncio.to_thread(transcribe, path, language)
        return {"video": info, **result}
    except FileNotFoundError:
        raise HTTPException(503, "FFprobe tidak ditemukan. Instal FFmpeg dan tambahkan ke PATH.")
    except Exception as e:
        raise HTTPException(500, f"Transkripsi gagal: {str(e)[:400]}")

@app.post("/analyze")
async def analyze(file: Optional[UploadFile] = File(None), url: Optional[str] = Form(None),
                  language: Optional[str] = Form("auto"), max_clips: int = Form(5),
                  min_duration: int = Form(25), max_duration: int = Form(60),
                  clip_start: Optional[float] = Form(None), clip_end: Optional[float] = Form(None)):
    path = await resolve_source(file, url)
    try:
        info = probe_video(path)
        total_dur = float(info.get("duration") or 0)

        if clip_start is not None or clip_end is not None:
            if clip_start is None or clip_end is None:
                raise HTTPException(400, "Isi kedua waktu Mulai dan Selesai, atau kosongkan keduanya untuk deteksi AI otomatis.")
            if clip_start < 0 or clip_end <= clip_start:
                raise HTTPException(400, "Waktu Selesai harus lebih besar dari waktu Mulai.")
            if total_dur > 0 and clip_start >= total_dur:
                raise HTTPException(400, f"Waktu Mulai melebihi durasi video ({int(total_dur)} detik).")
            safe_end = min(clip_end, total_dur) if total_dur > 0 else clip_end
            transcript = await asyncio.to_thread(transcribe, path, language, clip_start, safe_end)
            segs = transcript.get("segments", [])
            preview_title = " ".join(s["text"] for s in segs[:3]).strip()[:85] or f"Klip {int(clip_start)}s - {int(safe_end)}s"
            clips = [{
                "id": 1,
                "title": preview_title,
                "start": round(clip_start, 2),
                "end": round(safe_end, 2),
                "score": 100,
                "reason": f"Rentang manual · {len(segs)} segmen subtitle",
            }]
            return {"video": info, "transcript": transcript, "clips": clips,
                    "analysis_type": "manual_range"}

        transcript = await asyncio.to_thread(transcribe, path, language)
        clips = detect_clips(transcript["segments"], max_clips, min_duration, max_duration)
        return {"video": info, "transcript": transcript, "clips": clips,
                "analysis_type": "transcript_heuristics",
                "notice": "Skor momen berbasis teks/transkrip, bukan pemahaman visual adegan."}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Analisis gagal: {str(e)[:400]}")

@app.post("/export")
async def export_clip(
    file: Optional[UploadFile] = File(None),
    url: Optional[str] = Form(None),
    start: float = Form(...),
    end: float = Form(...),
    aspect: str = Form("9:16"),
    burn_subtitles: bool = Form(True),
    segments_json: Optional[str] = Form(None),
    layout_mode: str = Form("standard"),
    cam_position: str = Form("bottom_left"),
    hook_text: str = Form(""),
    watermark_text: str = Form(""),
):
    if aspect not in {"9:16", "1:1", "16:9"}:
        raise HTTPException(400, "Rasio harus 9:16, 1:1, atau 16:9.")
    parsed_segments = None
    if segments_json:
        try:
            parsed_segments = json.loads(segments_json)
        except Exception:
            parsed_segments = None

    source = await resolve_source(file, url)
    output = OUTPUT_DIR / f"clipforge-{uuid.uuid4().hex}.mp4"
    try:
        await asyncio.to_thread(
            render_clip,
            source,
            output,
            start,
            end,
            aspect,
            burn_subtitles,
            parsed_segments,
            layout_mode,
            cam_position,
            hook_text,
            watermark_text,
        )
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

app_dir = Path(r"D:\CLIP\app")
css_path = app_dir / "globals.css"
css = css_path.read_text(encoding="utf-8")

split_css = r'''
/* Split-Cam Preview Overlay */
.split-preview-stack {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  position: relative;
}

.split-half-top {
  height: 50%;
  width: 100%;
  position: relative;
  overflow: hidden;
  border-bottom: 2px solid rgba(0, 0, 0, 0.85);
  background: #111827;
}

.split-half-bottom {
  height: 50%;
  width: 100%;
  position: relative;
  overflow: hidden;
  background: #0f172a;
}

.split-half-top video,
.split-half-top iframe {
  width: 100%;
  height: 100%;
  object-fit: cover;
  transform: scale(1.75);
  transform-origin: left bottom;
}

.split-half-top.cam-bottom_right video,
.split-half-top.cam-bottom_right iframe {
  transform-origin: right bottom;
}

.split-half-top.cam-top_left video,
.split-half-top.cam-top_left iframe {
  transform-origin: left top;
}

.split-half-top.cam-top_right video,
.split-half-top.cam-top_right iframe {
  transform-origin: right top;
}

.split-half-bottom video,
.split-half-bottom iframe {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.watermark-badge-preview {
  position: absolute;
  top: 10px;
  left: 10px;
  padding: 2px 7px;
  border-radius: 5px;
  background: rgba(0, 0, 0, 0.55);
  color: rgba(255, 255, 255, 0.9);
  font-size: 10px;
  font-weight: 600;
  z-index: 4;
  pointer-events: none;
}

.seam-caption-preview {
  position: absolute;
  left: 8px;
  right: 8px;
  top: 50%;
  transform: translateY(-50%);
  text-align: center;
  font-family: "Arial Black", "Impact", "Plus Jakarta Sans", sans-serif;
  font-size: 16px;
  font-weight: 900;
  letter-spacing: 0.02em;
  line-height: 1.1;
  text-transform: uppercase;
  color: #ffffff;
  text-shadow:
    -2px -2px 0 #000000,
     2px -2px 0 #000000,
    -2px  2px 0 #000000,
     2px  2px 0 #000000,
     0px  3px 6px rgba(0, 0, 0, 0.9);
  z-index: 5;
  pointer-events: none;
}

.seam-caption-preview em {
  font-style: normal;
  color: #00f0ff;
}

.hook-banner-preview {
  position: absolute;
  left: 14px;
  right: 14px;
  top: calc(50% + 22px);
  padding: 6px 9px;
  border-radius: 4px;
  background: rgba(11, 13, 18, 0.86);
  color: #ffffff;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 9.5px;
  font-weight: 700;
  letter-spacing: 0.03em;
  line-height: 1.3;
  text-align: center;
  text-transform: uppercase;
  z-index: 5;
  pointer-events: none;
}
'''

if ".split-preview-stack" not in css:
    css_path.write_text(css + "\n" + split_css, encoding="utf-8")

page_tsx = r''''use client';

import { useEffect, useRef, useState } from 'react';
import {
  ArrowUpRight,
  Check,
  Clapperboard,
  Clock,
  Cpu,
  Download,
  Film,
  FolderKanban,
  Grid2X2,
  Layers3,
  Link2,
  Menu,
  Play,
  Plus,
  Scissors,
  Settings2,
  Sparkles,
  Subtitles,
  Upload,
  Video,
  X,
  Zap,
} from 'lucide-react';

type VideoMeta = {
  title: string;
  author: string;
  authorUrl: string;
  thumbnailUrl: string;
  provider: string;
  metadataSource: string;
};

type WordItem = {
  word: string;
  start: number;
  end: number;
};

type TranscriptSegment = {
  start: number;
  end: number;
  text: string;
  words?: WordItem[];
};

type Clip = {
  id: number;
  title: string;
  start: number;
  end: number;
  score: number;
  reason: string;
};

type Page = 'Dashboard' | 'New project' | 'My clips' | 'Templates' | 'Brand kit' | 'Settings' | 'Editor';

const API_BASE = process.env.NEXT_PUBLIC_CLIPFORGE_API || 'http://127.0.0.1:8000';

const MODES = [
  { id: 'quick', title: 'Auto Highlight', desc: 'Deteksi momen terbaik otomatis', icon: Zap },
  { id: 'split', title: 'Split-Cam (Facecam)', desc: 'Facecam atas + gameplay bawah', icon: Grid2X2 },
  { id: 'manual', title: 'Custom Setup', desc: 'Atur durasi dan jumlah klip', icon: Settings2 },
  { id: 'overlay', title: 'Full Frame', desc: 'Crop penuh ke bingkai vertikal', icon: Layers3 },
];

const TEMPLATES = [
  { name: 'Split-Cam Viral', desc: 'Facecam atas + gameplay bawah + subtitle tengah & banner hook', tag: 'Populer' },
  { name: 'Viral Cyan Bold', desc: 'Huruf kapital putih tebal + sorotan biru cyan', tag: 'Default' },
  { name: 'Editorial Minimal', desc: 'Tipografi tenang untuk podcast dan wawancara', tag: 'Podcast' },
  { name: 'Subtle Frame', desc: 'Teks ringkas di bagian bawah layar', tag: 'Story' },
];

function youtubeId(raw: string) {
  try {
    const u = new URL(raw);
    if (u.hostname.includes('youtu.be')) return u.pathname.slice(1);
    return u.searchParams.get('v') || u.pathname.match(/\/(?:shorts|embed|live)\/([^/?]+)/)?.[1] || '';
  } catch {
    return '';
  }
}

function clock(sec: number) {
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

function parseMinuteInput(raw: string): number | null {
  const v = raw.trim();
  if (!v) return null;
  if (/^\d+(\.\d+)?$/.test(v)) {
    return Number(v);
  }
  const parts = v.split(':').map((x) => x.trim());
  if (parts.some((p) => !/^\d+(\.\d+)?$/.test(p))) return Number.NaN;
  if (parts.length === 2) {
    return Number(parts[0]) * 60 + Number(parts[1]);
  }
  if (parts.length === 3) {
    return Number(parts[0]) * 3600 + Number(parts[1]) * 60 + Number(parts[2]);
  }
  return Number.NaN;
}

function srtTime(sec: number) {
  const ms = Math.max(0, Math.round(sec * 1000));
  const h = Math.floor(ms / 3600000);
  const m = Math.floor((ms % 3600000) / 60000);
  const s = Math.floor((ms % 60000) / 1000);
  const z = ms % 1000;
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')},${String(z).padStart(3, '0')}`;
}

function scanSrt(raw: string): Clip[] {
  const rows = raw.replace(/\r/g, '').split('\n');
  const cues: { t: number; v: string }[] = [];
  for (let i = 0; i < rows.length; i++) {
    const m = rows[i].match(/(\d{1,2}:\d{2}(?::\d{2})?)[,.](\d{3})\s*-->\s*(\d{1,2}:\d{2}(?::\d{2})?)[,.](\d{3})/);
    if (m) {
      const p = m[1].split(':').map(Number);
      const t = p.length === 3 ? p[0] * 3600 + p[1] * 60 + p[2] : p[0] * 60 + p[1];
      const text = (rows[i + 1] || '').trim();
      if (text && !/^\d+$/.test(text)) cues.push({ t, v: text });
    }
  }
  if (!cues.length) throw new Error('Format subtitle belum terbaca. Gunakan SRT/VTT dengan timestamp.');
  const terms = [
    'ternyata', 'akhirnya', 'gila', 'mustahil', 'berhasil', 'gagal', 'menang',
    'kalah', 'rahasia', 'wow', 'serius', 'epic', 'luar biasa', 'tidak mungkin',
    'kaget', 'menangis', 'ketawa', 'marah', 'insane', 'wait', 'what', 'crazy', 'never',
  ];
  const found: Clip[] = [];
  for (let i = 0; i < cues.length; i++) {
    const start = cues[i].t;
    const section = cues.filter((c) => c.t >= start && c.t <= start + 55);
    if (section.length < 3) continue;
    const joined = section.map((c) => c.v).join(' ');
    const lower = joined.toLowerCase();
    const hits = terms.filter((t) => lower.includes(t)).length;
    const ex = (joined.match(/[!?]/g) || []).length;
    const score = Math.min(98, Math.round(53 + hits * 8 + Math.min(8, ex) * 2 + Math.min(10, section.length)));
    if (score < 61 || found.some((x) => Math.abs(x.start - start) < 45)) continue;
    found.push({
      id: found.length + 1,
      title: section[0].v.slice(0, 68),
      start,
      end: start + Math.min(55, Math.max(45, section[section.length - 1].t - start + 4)),
      score,
      reason: `${hits} kata kunci · ${ex} penekanan · ${section.length} baris`,
    });
    if (found.length === 8) break;
  }
  if (!found.length) throw new Error('Belum ditemukan kandidat momen yang kuat.');
  return found.sort((a, b) => b.score - a.score);
}

export default function Home() {
  const [page, setPage] = useState<Page>('New project');
  const [mobile, setMobile] = useState(false);
  const [sourceTab, setSourceTab] = useState<'url' | 'file'>('url');
  const [rightTab, setRightTab] = useState<'clips' | 'transcript'>('clips');
  const [url, setUrl] = useState('');
  const [customStartText, setCustomStartText] = useState('');
  const [customEndText, setCustomEndText] = useState('');
  const [meta, setMeta] = useState<VideoMeta | null>(null);
  const [mode, setMode] = useState('split');
  const [layoutMode, setLayoutMode] = useState<'standard' | 'split_cam'>('split_cam');
  const [camPosition, setCamPosition] = useState<'bottom_left' | 'bottom_right' | 'top_left' | 'top_right'>('bottom_left');
  const [hookText, setHookText] = useState('');
  const [watermarkText, setWatermarkText] = useState('@clipforge');
  const [duration, setDuration] = useState('45-60');
  const [count, setCount] = useState('5');
  const [language, setLanguage] = useState('Auto detect');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [transcript, setTranscript] = useState('');
  const [segmentsData, setSegmentsData] = useState<TranscriptSegment[]>([]);
  const [clips, setClips] = useState<Clip[]>([]);
  const [selected, setSelected] = useState(0);
  const [filter, setFilter] = useState('Semua');
  const [preset, setPreset] = useState('Split-Cam Viral');
  const [brand, setBrand] = useState('@clipforge');
  const [aspect, setAspect] = useState('9:16');
  const [burnSubtitles, setBurnSubtitles] = useState(true);
  const [localFile, setLocalFile] = useState<File | null>(null);
  const [fileUrl, setFileUrl] = useState('');
  const [editCaption, setEditCaption] = useState('');
  const [start, setStart] = useState(0);
  const [end, setEnd] = useState(48);
  const [exportState, setExportState] = useState('');
  const [backendStatus, setBackendStatus] = useState<'checking' | 'online' | 'offline'>('checking');
  const picker = useRef<HTMLInputElement>(null);

  useEffect(() => {
    let alive = true;
    fetch(`${API_BASE}/health`)
      .then((r) => {
        if (!r.ok) throw new Error('offline');
        return r.json();
      })
      .then(() => {
        if (alive) setBackendStatus('online');
      })
      .catch(() => {
        if (alive) setBackendStatus('offline');
      });
    return () => {
      alive = false;
    };
  }, []);

  const nav = [
    ['New project', FolderKanban, 'Proyek Baru'],
    ['My clips', Film, 'Daftar Klip'],
    ['Templates', Layers3, 'Gaya Subtitle'],
    ['Brand kit', Sparkles, 'Identitas'],
    ['Settings', Settings2, 'Pengaturan'],
  ] as const;

  function selectMode(id: string) {
    setMode(id);
    if (id === 'split') {
      setLayoutMode('split_cam');
      setAspect('9:16');
    } else {
      setLayoutMode('standard');
    }
  }

  async function fetchMeta() {
    setNotice('');
    setMeta(null);
    const trimmed = url.trim();
    if (!/^https?:\/\//i.test(trimmed)) {
      setNotice('Masukkan tautan YouTube yang valid.');
      return;
    }
    setBusy(true);
    try {
      const r = await fetch(`/api/video/metadata?url=${encodeURIComponent(trimmed)}`);
      const data = await r.json();
      if (!r.ok) throw new Error(data.error || 'Metadata tidak dapat diambil.');
      setLocalFile(null);
      if (fileUrl) {
        URL.revokeObjectURL(fileUrl);
        setFileUrl('');
      }
      setMeta(data);
      if (!hookText.trim() && data?.title) {
        setHookText(String(data.title).slice(0, 65).toUpperCase());
      }
    } catch (e) {
      setNotice(e instanceof Error ? e.message : 'Terjadi kesalahan.');
    } finally {
      setBusy(false);
    }
  }

  async function uploadFile(f?: File) {
    if (!f) return;
    if (!f.type.startsWith('video/')) {
      setNotice('Pilih file video yang valid (MP4, MOV, MKV, WEBM).');
      return;
    }
    setMeta(null);
    setUrl('');
    setLocalFile(f);
    if (fileUrl) URL.revokeObjectURL(fileUrl);
    setFileUrl(URL.createObjectURL(f));
    setBusy(true);
    try {
      const form = new FormData();
      form.append('file', f);
      const r = await fetch(`${API_BASE}/media/metadata`, { method: 'POST', body: form });
      const data = await r.json();
      if (!r.ok) throw new Error(data.detail || 'Metadata video tidak dapat dibaca.');
      setNotice(`Video siap · ${Math.round(data.duration || 0)} detik · ${data.width || '?'}×${data.height || '?'}`);
    } catch (e) {
      setNotice(`File dimuat untuk preview (${e instanceof Error ? e.message : 'backend offline'}).`);
    } finally {
      setBusy(false);
    }
  }

  async function runAnalysis() {
    const trimmedUrl = url.trim();
    if (!localFile && !trimmedUrl) {
      setNotice('Masukkan tautan YouTube atau pilih file video terlebih dahulu.');
      return;
    }

    const parsedStart = parseMinuteInput(customStartText);
    const parsedEnd = parseMinuteInput(customEndText);

    if ((parsedStart !== null && parsedEnd === null) || (parsedStart === null && parsedEnd !== null)) {
      setNotice('Isi kedua kolom Mulai dan Selesai (contoh 02:15 dan 03:05), atau kosongkan keduanya.');
      return;
    }
    if ((parsedStart !== null && Number.isNaN(parsedStart)) || (parsedEnd !== null && Number.isNaN(parsedEnd))) {
      setNotice('Format waktu tidak valid. Gunakan format menit:detik seperti 02:15.');
      return;
    }
    if (parsedStart !== null && parsedEnd !== null && parsedEnd <= parsedStart) {
      setNotice('Waktu Selesai harus lebih besar dari waktu Mulai.');
      return;
    }

    const hasManualRange = parsedStart !== null && parsedEnd !== null;
    setBusy(true);
    setNotice(
      hasManualRange
        ? `Memotong bagian ${clock(parsedStart)}–${clock(parsedEnd)} dan membuat subtitle otomatis...`
        : localFile
        ? 'Mentranskripsi audio dan mencari momen terbaik...'
        : 'Mengunduh video YouTube dan mencari momen terbaik...'
    );

    try {
      const [minD, maxD] = duration.split('-').map(Number);
      const form = new FormData();
      if (localFile) {
        form.append('file', localFile);
      } else {
        form.append('url', trimmedUrl);
      }
      form.append(
        'language',
        language === 'Auto detect' ? 'auto' : language === 'Indonesia' ? 'id' : language === 'English' ? 'en' : 'ms'
      );
      form.append('max_clips', count);
      form.append('min_duration', String(minD));
      form.append('max_duration', String(maxD));
      if (hasManualRange) {
        form.append('clip_start', String(parsedStart));
        form.append('clip_end', String(parsedEnd));
      }

      const r = await fetch(`${API_BASE}/analyze`, { method: 'POST', body: form });
      const data = await r.json();
      if (!r.ok) throw new Error(data.detail || 'Analisis gagal.');

      const found: Clip[] = (data.clips || []).map((c: Clip) => ({ ...c }));
      const rows: TranscriptSegment[] = data.transcript?.segments || [];
      setSegmentsData(rows);
      setTranscript(
        rows
          .map(
            (x, i) =>
              `${i + 1}\n${srtTime(x.start)} --> ${srtTime(x.end)}\n${x.text}`
          )
          .join('\n\n')
      );
      setClips(found);
      setRightTab('clips');
      if (found.length) {
        setSelected(0);
        setStart(found[0].start);
        setEnd(found[0].end);
        setEditCaption(found[0].title);
        if (!hookText.trim()) {
          setHookText((meta?.title || found[0].title).slice(0, 65).toUpperCase());
        }
        if (hasManualRange) {
          setNotice(`Klip ${clock(found[0].start)}–${clock(found[0].end)} siap dengan ${rows.length} segmen subtitle otomatis.`);
          setPage('Editor');
        } else {
          setNotice(
            `Selesai: ${found.length} klip ditemukan dari ${rows.length} segmen (${data.transcript?.model?.device || 'local'}).`
          );
        }
      } else {
        setNotice(`Transkripsi selesai (${rows.length} segmen), tetapi belum ada klip dengan skor tinggi.`);
      }
    } catch (e) {
      setNotice(e instanceof Error ? e.message : 'Terjadi kesalahan saat analisis.');
    } finally {
      setBusy(false);
    }
  }

  function scanManualSrt() {
    try {
      const found = scanSrt(transcript);
      setClips(found);
      setSelected(0);
      setStart(found[0].start);
      setEnd(found[0].end);
      setEditCaption(found[0].title);
      setRightTab('clips');
      setNotice(`${found.length} kandidat klip ditemukan dari transkrip.`);
    } catch (e) {
      setNotice(e instanceof Error ? e.message : 'Transkrip tidak dapat diproses.');
    }
  }

  function openEditor(c: Clip, i: number) {
    setSelected(i);
    setStart(c.start);
    setEnd(c.end);
    setEditCaption(c.title);
    if (!hookText.trim()) {
      setHookText((meta?.title || c.title).slice(0, 65).toUpperCase());
    }
    setExportState('');
    setPage('Editor');
  }

  async function doExport() {
    const trimmedUrl = url.trim();
    if (!localFile && !trimmedUrl) {
      setNotice('Masukkan tautan YouTube atau pilih file video terlebih dahulu.');
      return;
    }
    if (end - start < 1) {
      setExportState('Durasi klip minimal 1 detik.');
      return;
    }
    setExportState(
      layoutMode === 'split_cam'
        ? 'Merender Split-Cam (Facecam + Gameplay) + Subtitle dengan FFmpeg...'
        : 'Merender MP4 + Subtitle dengan FFmpeg...'
    );
    setBusy(true);
    try {
      const form = new FormData();
      if (localFile) {
        form.append('file', localFile);
      } else {
        form.append('url', trimmedUrl);
      }
      form.append('start', String(start));
      form.append('end', String(end));
      form.append('aspect', layoutMode === 'split_cam' ? '9:16' : aspect);
      form.append('burn_subtitles', String(burnSubtitles));
      form.append('layout_mode', layoutMode);
      form.append('cam_position', camPosition);
      form.append('hook_text', hookText.trim());
      form.append('watermark_text', watermarkText.trim());
      if (segmentsData.length) {
        form.append('segments_json', JSON.stringify(segmentsData));
      }

      const r = await fetch(`${API_BASE}/export`, { method: 'POST', body: form });
      if (!r.ok) {
        let message = 'Export gagal.';
        try {
          const data = await r.json();
          message = data.detail || message;
        } catch {}
        throw new Error(message);
      }
      const blob = await r.blob();
      const href = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = href;
      a.download = `clipforge-${layoutMode === 'split_cam' ? 'split-' : ''}${Math.round(start)}s-${Math.round(end)}s.mp4`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(href);
      setExportState('MP4 selesai dibuat dan mulai diunduh.');
    } catch (e) {
      setExportState(e instanceof Error ? e.message : 'Export gagal.');
    } finally {
      setBusy(false);
    }
  }

  const displayedClips =
    filter === 'Skor tertinggi' ? [...clips].sort((a, b) => b.score - a.score) : clips;
  const ytId = youtubeId(url);
  const hasManualInputs = Boolean(customStartText.trim() || customEndText.trim());
  const previewWords = (editCaption.trim() || 'RAJA JALAN TOL')
    .split(/\s+/)
    .slice(0, 3);
  const pageTitle =
    page === 'New project' || page === 'Dashboard'
      ? 'Proyek Baru'
      : page === 'My clips'
      ? 'Daftar Klip'
      : page === 'Templates'
      ? 'Gaya Subtitle'
      : page === 'Brand kit'
      ? 'Identitas Brand'
      : page === 'Settings'
      ? 'Pengaturan'
      : 'Editor Klip';

  return (
    <div className="crm-shell">
      <aside className={`sidebar ${mobile ? 'open' : ''}`}>
        <button className="brand-box" onClick={() => setPage('New project')}>
          <span className="brand-icon">
            <Clapperboard size={16} />
          </span>
          <span className="brand-copy">
            <strong>Clipforge</strong>
            <span>Video Workspace</span>
          </span>
        </button>

        <div className="nav-section-label">MENU UTAMA</div>
        <nav className="nav-stack">
          {nav.map(([key, Icon, label]) => (
            <button
              key={key}
              className={`nav-item ${page === key || (key === 'New project' && page === 'Dashboard') ? 'active' : ''}`}
              onClick={() => {
                setPage(key);
                setMobile(false);
              }}
            >
              <Icon size={16} />
              <span>{label}</span>
              {key === 'My clips' && clips.length > 0 && <span className="nav-count">{clips.length}</span>}
            </button>
          ))}
        </nav>

        <div className="sidebar-foot">
          <div className="engine-pill">
            <span className={`status-indicator ${backendStatus}`} />
            <span>
              {backendStatus === 'online'
                ? 'Whisper GPU aktif'
                : backendStatus === 'checking'
                ? 'Memeriksa engine...'
                : 'Engine offline'}
            </span>
          </div>
        </div>
      </aside>

      <div className="workspace-area">
        <header className="topbar">
          <div className="topbar-left">
            <button className="mobile-menu-btn" onClick={() => setMobile(!mobile)} aria-label="Menu">
              <Menu size={17} />
            </button>
            <div className="crumb-trail">
              <span>Workspace</span>
              <span>/</span>
              <strong>{pageTitle}</strong>
            </div>
          </div>

          <div className="topbar-right">
            {clips.length > 0 && page !== 'Editor' && (
              <button className="btn-outline" onClick={() => setPage('My clips')}>
                <Film size={14} /> {clips.length} Klip
              </button>
            )}
            <button
              className="btn-dark"
              onClick={() => {
                setPage('New project');
                setNotice('');
              }}
            >
              <Plus size={15} /> Proyek Baru
            </button>
          </div>
        </header>

        <main className="content-wrap">
          <div className="header-row">
            <div>
              <h1>{pageTitle}</h1>
              <p>
                {page === 'Editor'
                  ? 'Sesuaikan tata letak Split-Cam (Facecam + Gameplay), teks hook, dan ekspor berkas MP4.'
                  : page === 'My clips'
                  ? 'Semua potongan momen yang berhasil diekstrak dari video sumber.'
                  : 'Tempel tautan YouTube, tentukan menit spesifik secara opsional, atau biarkan AI mencari momen terbaik.'}
              </p>
            </div>
            {page === 'Editor' && (
              <button className="btn-outline" onClick={() => setPage('New project')}>
                Kembali ke proyek
              </button>
            )}
          </div>

          {notice && (
            <div className="alert-card">
              <span>{notice}</span>
              <button onClick={() => setNotice('')} aria-label="Tutup">
                <X size={15} />
              </button>
            </div>
          )}

          {(page === 'New project' || page === 'Dashboard') && (
            <>
              <div className="kpi-strip">
                <div className="kpi-card">
                  <div className="kpi-top">
                    <span>Sumber Video</span>
                    <span className="kpi-icon">
                      <Video size={14} />
                    </span>
                  </div>
                  <div className="kpi-bottom">
                    <strong>{localFile ? 'File Lokal' : meta || ytId ? 'YouTube' : 'Kosong'}</strong>
                    <span className={`pill-tag ${localFile || meta || ytId ? 'green' : ''}`}>
                      {localFile || meta || ytId ? 'Siap' : 'Menunggu'}
                    </span>
                  </div>
                </div>

                <div className="kpi-card">
                  <div className="kpi-top">
                    <span>Mode Pemotongan</span>
                    <span className="kpi-icon">
                      <Scissors size={14} />
                    </span>
                  </div>
                  <div className="kpi-bottom">
                    <strong>{hasManualInputs ? 'Menit Manual' : `${clips.length} klip`}</strong>
                    <span className={`pill-tag ${hasManualInputs || clips.length > 0 ? 'indigo' : ''}`}>
                      {hasManualInputs ? `${customStartText}–${customEndText}` : 'Auto AI'}
                    </span>
                  </div>
                </div>

                <div className="kpi-card">
                  <div className="kpi-top">
                    <span>Tata Letak Output</span>
                    <span className="kpi-icon">
                      <Grid2X2 size={14} />
                    </span>
                  </div>
                  <div className="kpi-bottom">
                    <strong>{layoutMode === 'split_cam' ? 'Split-Cam' : 'Standard'}</strong>
                    <span className="pill-tag green">9:16 + Sub</span>
                  </div>
                </div>

                <div className="kpi-card">
                  <div className="kpi-top">
                    <span>Engine Transkripsi</span>
                    <span className="kpi-icon">
                      <Cpu size={14} />
                    </span>
                  </div>
                  <div className="kpi-bottom">
                    <strong>Whisper</strong>
                    <span className={`pill-tag ${backendStatus === 'online' ? 'green' : 'amber'}`}>
                      {backendStatus === 'online' ? 'Online' : 'Offline'}
                    </span>
                  </div>
                </div>
              </div>

              <div className="board-grid">
                {/* Left Column */}
                <div className="stack-col">
                  <section className="white-card">
                    <div className="card-head">
                      <div>
                        <h2>Sumber Video</h2>
                        <p>Masukkan tautan YouTube atau unggah berkas lokal.</p>
                      </div>
                      <div className="seg-control">
                        <button
                          className={`seg-btn ${sourceTab === 'url' ? 'active' : ''}`}
                          onClick={() => setSourceTab('url')}
                        >
                          <Link2 size={13} /> YouTube
                        </button>
                        <button
                          className={`seg-btn ${sourceTab === 'file' ? 'active' : ''}`}
                          onClick={() => {
                            setSourceTab('file');
                            picker.current?.click();
                          }}
                        >
                          <Upload size={13} /> Upload File
                        </button>
                      </div>
                    </div>

                    {sourceTab === 'url' ? (
                      <div className="search-input-wrap">
                        <Link2 size={15} color="#9ca3af" />
                        <input
                          value={url}
                          onChange={(e) => setUrl(e.target.value)}
                          onKeyDown={(e) => e.key === 'Enter' && fetchMeta()}
                          placeholder="https://www.youtube.com/watch?v=..."
                        />
                        <button className="btn-dark" onClick={fetchMeta} disabled={busy}>
                          {busy ? 'Memuat...' : 'Muat URL'}
                        </button>
                      </div>
                    ) : (
                      <div className="drop-area">
                        <div>
                          <b style={{ display: 'block', fontSize: 13.5 }}>Pilih berkas video dari perangkat</b>
                          <span style={{ fontSize: 12.5, color: 'var(--ink-muted)' }}>
                            Format MP4, MOV, MKV, atau WEBM
                          </span>
                        </div>
                        <button className="btn-outline" onClick={() => picker.current?.click()}>
                          Pilih File
                        </button>
                      </div>
                    )}

                    {/* Optional Minute-to-Minute Range Input */}
                    <div className="range-panel">
                      <div className="range-panel-head">
                        <span>
                          <Clock size={14} /> Potong dari Menit ke Menit (Opsional)
                        </span>
                        <small>Kosongkan jika ingin AI mencarikan momen otomatis</small>
                      </div>
                      <div className="range-fields">
                        <div className="input-field">
                          <label>Mulai (menit:detik)</label>
                          <input
                            value={customStartText}
                            onChange={(e) => setCustomStartText(e.target.value)}
                            placeholder="Contoh: 02:15"
                          />
                        </div>
                        <div className="input-field">
                          <label>Selesai (menit:detik)</label>
                          <input
                            value={customEndText}
                            onChange={(e) => setCustomEndText(e.target.value)}
                            placeholder="Contoh: 03:10"
                          />
                        </div>
                      </div>
                    </div>

                    <input
                      ref={picker}
                      type="file"
                      accept="video/*"
                      hidden
                      onChange={(e) => uploadFile(e.target.files?.[0])}
                    />

                    {(meta || ytId || fileUrl) && (
                      <div className="preview-box">
                        <div className="preview-frame">
                          {fileUrl ? (
                            <video src={fileUrl} controls />
                          ) : ytId ? (
                            <iframe
                              src={`https://www.youtube.com/embed/${ytId}`}
                              title={meta?.title || 'YouTube preview'}
                              allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                              allowFullScreen
                            />
                          ) : null}
                        </div>
                        <div className="preview-footer">
                          <div style={{ minWidth: 0 }}>
                            <b>{meta?.title || localFile?.name || 'Video YouTube'}</b>
                            <small>
                              {meta
                                ? `${meta.author} · YouTube`
                                : localFile
                                ? `${(localFile.size / 1024 / 1024).toFixed(1)} MB · File lokal`
                                : 'Siap dianalisis'}
                            </small>
                          </div>
                          <button
                            className="btn-ghost-icon"
                            onClick={() => {
                              setMeta(null);
                              setUrl('');
                              setLocalFile(null);
                              if (fileUrl) URL.revokeObjectURL(fileUrl);
                              setFileUrl('');
                            }}
                            aria-label="Hapus sumber"
                          >
                            <X size={15} />
                          </button>
                        </div>
                      </div>
                    )}
                  </section>

                  <section className="white-card">
                    <div className="card-head">
                      <div>
                        <h2>Konfigurasi Pemotongan & Tata Letak</h2>
                        <p>
                          Pilih format Split-Cam (Facecam atas + Gameplay bawah) atau potong penuh standar.
                        </p>
                      </div>
                    </div>

                    <div className="mode-cards">
                      {MODES.map((m) => {
                        const Icon = m.icon;
                        return (
                          <button
                            key={m.id}
                            className={`mode-option ${mode === m.id ? 'active' : ''}`}
                            onClick={() => selectMode(m.id)}
                          >
                            <span className="mode-badge">
                              <Icon size={14} />
                            </span>
                            <div>
                              <b>{m.title}</b>
                              <small>{m.desc}</small>
                            </div>
                          </button>
                        );
                      })}
                    </div>

                    <div className="form-row-3">
                      <div className="input-field">
                        <label>Durasi target (Auto)</label>
                        <select value={duration} onChange={(e) => setDuration(e.target.value)} disabled={hasManualInputs}>
                          <option value="30-45">30–45 detik</option>
                          <option value="45-60">45–60 detik</option>
                          <option value="60-90">60–90 detik</option>
                        </select>
                      </div>

                      <div className="input-field">
                        <label>Jumlah klip (Auto)</label>
                        <select value={count} onChange={(e) => setCount(e.target.value)} disabled={hasManualInputs}>
                          <option value="3">3 klip</option>
                          <option value="5">5 klip</option>
                          <option value="10">10 klip</option>
                          <option value="15">15 klip</option>
                        </select>
                      </div>

                      <div className="input-field">
                        <label>Bahasa audio</label>
                        <select value={language} onChange={(e) => setLanguage(e.target.value)}>
                          <option>Auto detect</option>
                          <option>Indonesia</option>
                          <option>English</option>
                          <option>Malay</option>
                        </select>
                      </div>
                    </div>

                    <button
                      className="btn-dark"
                      style={{ width: '100%', padding: '11px 16px' }}
                      onClick={runAnalysis}
                      disabled={busy}
                    >
                      {busy
                        ? 'Sedang Memproses Video...'
                        : hasManualInputs
                        ? `Buat Klip (${customStartText} – ${customEndText}) + Subtitle`
                        : 'Cari Momen & Buat Subtitle Otomatis'}
                    </button>
                  </section>
                </div>

                {/* Right Column: Pipeline Klip & Transkrip */}
                <section className="white-card">
                  <div className="card-head">
                    <div>
                      <h2>{rightTab === 'clips' ? 'Pipeline Klip' : 'Transkrip Subtitle'}</h2>
                      <p>
                        {rightTab === 'clips'
                          ? clips.length
                            ? `${clips.length} klip siap diekspor dengan subtitle otomatis`
                            : 'Daftar potongan otomatis'
                          : 'Format SRT dengan timestamp'}
                      </p>
                    </div>
                    <div className="seg-control">
                      <button
                        className={`seg-btn ${rightTab === 'clips' ? 'active' : ''}`}
                        onClick={() => setRightTab('clips')}
                      >
                        <Scissors size={13} /> Klip {clips.length > 0 ? `(${clips.length})` : ''}
                      </button>
                      <button
                        className={`seg-btn ${rightTab === 'transcript' ? 'active' : ''}`}
                        onClick={() => setRightTab('transcript')}
                      >
                        <Subtitles size={13} /> SRT
                      </button>
                    </div>
                  </div>

                  {rightTab === 'clips' ? (
                    clips.length > 0 ? (
                      <div className="pipeline-list">
                        {clips.map((c, i) => (
                          <div className="pipeline-row" key={c.id}>
                            <span className="duration-chip">
                              {clock(c.start)}–{clock(c.end)}
                            </span>
                            <div className="row-details">
                              <b>{c.title}</b>
                              <small>{c.reason}</small>
                            </div>
                            <span className={`pill-tag ${c.score >= 75 ? 'green' : 'indigo'}`}>
                              {c.score === 100 ? 'Manual' : c.score}
                            </span>
                            <button className="btn-outline" onClick={() => openEditor(c, i)}>
                              Edit & Export <ArrowUpRight size={13} />
                            </button>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="empty-panel">
                        <span className="empty-badge">
                          <Film size={18} />
                        </span>
                        <h3>Belum ada kandidat klip</h3>
                        <p>
                          Tempel link YouTube, isi menit mulai–selesai (opsional) atau biarkan kosong agar AI mencarikannya otomatis.
                        </p>
                      </div>
                    )
                  ) : (
                    <div className="stack-col">
                      <textarea
                        className="srt-editor"
                        value={transcript}
                        onChange={(e) => setTranscript(e.target.value)}
                        placeholder={'1\n00:00:04,000 --> 00:00:07,200\nTeks percakapan video...'}
                      />
                      <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
                        <button
                          className="btn-dark"
                          onClick={scanManualSrt}
                          disabled={!transcript.trim()}
                        >
                          Pindai Transkrip
                        </button>
                      </div>
                    </div>
                  )}
                </section>
              </div>
            </>
          )}

          {page === 'My clips' && (
            <section className="white-card">
              <div className="card-head">
                <div>
                  <h2>Semua Kandidat Klip</h2>
                  <p>{clips.length} potongan tersimpan pada sesi ini</p>
                </div>
                <select
                  style={{
                    background: 'var(--surface-subtle)',
                    border: '1px solid var(--border)',
                    borderRadius: 10,
                    padding: '7px 12px',
                    fontSize: 13,
                    fontWeight: 500,
                  }}
                  value={filter}
                  onChange={(e) => setFilter(e.target.value)}
                >
                  <option>Semua</option>
                  <option>Skor tertinggi</option>
                </select>
              </div>

              {displayedClips.length ? (
                <div className="pipeline-list">
                  {displayedClips.map((c, i) => (
                    <div className="pipeline-row" key={c.id}>
                      <span className="duration-chip">
                        {clock(c.start)} – {clock(c.end)}
                      </span>
                      <div className="row-details">
                        <b>{c.title}</b>
                        <small>
                          {Math.round(c.end - c.start)} detik · {c.reason}
                        </small>
                      </div>
                      <span className={`pill-tag ${c.score >= 75 ? 'green' : 'indigo'}`}>
                        {c.score === 100 ? 'Manual' : `Skor ${c.score}`}
                      </span>
                      <button className="btn-outline" onClick={() => openEditor(c, i)}>
                        <Scissors size={13} /> Buka Editor
                      </button>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="empty-panel">
                  <span className="empty-badge">
                    <Film size={18} />
                  </span>
                  <h3>Belum ada klip</h3>
                  <p>Buat proyek baru dan jalankan analisis untuk mengisi daftar klip.</p>
                  <div style={{ marginTop: 14 }}>
                    <button className="btn-dark" onClick={() => setPage('New project')}>
                      Buat Proyek
                    </button>
                  </div>
                </div>
              )}
            </section>
          )}

          {page === 'Editor' && (
            <div className="editor-split">
              <div className="editor-canvas">
                <div
                  className={`video-viewport ${
                    layoutMode === 'split_cam'
                      ? ''
                      : aspect === '1:1'
                      ? 'r-1-1'
                      : aspect === '16:9'
                      ? 'r-16-9'
                      : ''
                  }`}
                >
                  {layoutMode === 'split_cam' ? (
                    <div className="split-preview-stack">
                      <div className={`split-half-top cam-${camPosition}`}>
                        {watermarkText.trim() && (
                          <div className="watermark-badge-preview">{watermarkText.trim()}</div>
                        )}
                        {fileUrl ? (
                          <video src={fileUrl} muted loop autoPlay playsInline />
                        ) : ytId ? (
                          <iframe
                            src={`https://www.youtube.com/embed/${ytId}?start=${Math.floor(start)}&controls=0`}
                            title="Facecam preview"
                          />
                        ) : null}
                      </div>

                      <div className="split-half-bottom">
                        {fileUrl ? (
                          <video src={fileUrl} controls />
                        ) : ytId ? (
                          <iframe
                            src={`https://www.youtube.com/embed/${ytId}?start=${Math.floor(start)}`}
                            title="Gameplay preview"
                            allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                            allowFullScreen
                          />
                        ) : null}
                      </div>

                      {burnSubtitles && (
                        <div className="seam-caption-preview">
                          {previewWords.map((w, idx) =>
                            idx === 0 ? (
                              <em key={idx}>{w} </em>
                            ) : (
                              <span key={idx}>{w} </span>
                            )
                          )}
                        </div>
                      )}

                      {hookText.trim() && (
                        <div className="hook-banner-preview">{hookText.trim()}</div>
                      )}
                    </div>
                  ) : (
                    <>
                      {watermarkText.trim() && (
                        <div className="watermark-badge-preview">{watermarkText.trim()}</div>
                      )}
                      {fileUrl ? (
                        <video src={fileUrl} controls />
                      ) : ytId ? (
                        <iframe
                          src={`https://www.youtube.com/embed/${ytId}?start=${Math.floor(start)}`}
                          title="Preview klip"
                          allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                          allowFullScreen
                        />
                      ) : (
                        <div className="empty-panel" style={{ border: 'none', background: 'transparent', paddingTop: 150, color: '#9ca3af' }}>
                          <Play size={22} />
                          <p style={{ color: '#9ca3af' }}>Belum ada sumber video</p>
                        </div>
                      )}
                      {burnSubtitles && (
                        <div className="viral-caption-preview">
                          {previewWords.map((w, idx) =>
                            idx === Math.min(1, previewWords.length - 1) ? (
                              <em key={idx}> {w} </em>
                            ) : (
                              <span key={idx}> {w} </span>
                            )
                          )}
                        </div>
                      )}
                    </>
                  )}
                </div>
              </div>

              <div className="white-card stack-col">
                <div>
                  <h2 style={{ margin: 0, fontSize: 16 }}>Potongan, Split-Cam & Ekspor MP4</h2>
                  <p style={{ margin: '2px 0 0', fontSize: 12.5, color: 'var(--ink-muted)' }}>
                    Durasi terpilih: {Math.max(0, Math.round(end - start))} detik
                  </p>
                </div>

                {clips.length > 1 && (
                  <div className="input-field">
                    <label>Pilih kandidat klip</label>
                    <select
                      value={selected}
                      onChange={(e) => {
                        const idx = Number(e.target.value);
                        const c = clips[idx];
                        if (c) openEditor(c, idx);
                      }}
                    >
                      {clips.map((c, idx) => (
                        <option key={c.id} value={idx}>
                          #{idx + 1} · {clock(c.start)}–{clock(c.end)} ({c.title.slice(0, 34)})
                        </option>
                      ))}
                    </select>
                  </div>
                )}

                <div className="input-field">
                  <label>Tata Letak Video</label>
                  <div className="trim-inputs">
                    <button
                      type="button"
                      className={layoutMode === 'split_cam' ? 'btn-dark' : 'btn-outline'}
                      onClick={() => {
                        setLayoutMode('split_cam');
                        setAspect('9:16');
                      }}
                    >
                      <Grid2X2 size={14} /> Split-Cam (Facecam + Game)
                    </button>
                    <button
                      type="button"
                      className={layoutMode === 'standard' ? 'btn-dark' : 'btn-outline'}
                      onClick={() => setLayoutMode('standard')}
                    >
                      Standard (Single Frame)
                    </button>
                  </div>
                </div>

                {layoutMode === 'split_cam' ? (
                  <div className="input-field">
                    <label>Posisi Kamera Facecam di Video Asli</label>
                    <select
                      value={camPosition}
                      onChange={(e) =>
                        setCamPosition(
                          e.target.value as 'bottom_left' | 'bottom_right' | 'top_left' | 'top_right'
                        )
                      }
                    >
                      <option value="bottom_left">Kiri Bawah (Umum untuk Streamer)</option>
                      <option value="bottom_right">Kanan Bawah</option>
                      <option value="top_left">Kiri Atas</option>
                      <option value="top_right">Kanan Atas</option>
                    </select>
                  </div>
                ) : (
                  <div className="input-field">
                    <label>Rasio bingkai</label>
                    <div className="ratio-switch">
                      {(['9:16', '1:1', '16:9'] as const).map((r) => (
                        <button
                          key={r}
                          className={aspect === r ? 'active' : ''}
                          onClick={() => setAspect(r)}
                        >
                          {r}
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                <div className="trim-inputs">
                  <div className="input-field">
                    <label>Mulai (detik)</label>
                    <input
                      type="number"
                      min={0}
                      step={0.5}
                      value={start}
                      onChange={(e) => setStart(Math.max(0, Number(e.target.value)))}
                    />
                  </div>
                  <div className="input-field">
                    <label>Selesai (detik)</label>
                    <input
                      type="number"
                      min={1}
                      step={0.5}
                      value={end}
                      onChange={(e) => setEnd(Math.max(0, Number(e.target.value)))}
                    />
                  </div>
                </div>

                <div className="input-field">
                  <label>Banner Hook di Atas Gameplay (Opsional)</label>
                  <input
                    value={hookText}
                    onChange={(e) => setHookText(e.target.value)}
                    placeholder="Contoh: ORANG NORMAL MINUM AIR, WINDAH DIKEJAR POLISI"
                  />
                </div>

                <div className="trim-inputs">
                  <div className="input-field">
                    <label>Watermark Sudut Kiri Atas</label>
                    <input
                      value={watermarkText}
                      onChange={(e) => setWatermarkText(e.target.value)}
                      placeholder="@clipforge"
                    />
                  </div>
                  <div className="input-field">
                    <label>Pratinjau teks subtitle</label>
                    <input
                      value={editCaption}
                      onChange={(e) => setEditCaption(e.target.value)}
                      placeholder="RAJA JALAN TOL"
                    />
                  </div>
                </div>

                <div className="toggle-row">
                  <div>
                    <b>Subtitle Otomatis ({layoutMode === 'split_cam' ? 'Garis Tengah' : 'Bawah'})</b>
                    <small>Huruf kapital putih tebal + sorotan biru cyan</small>
                  </div>
                  <button
                    className={burnSubtitles ? 'btn-dark' : 'btn-outline'}
                    onClick={() => setBurnSubtitles(!burnSubtitles)}
                  >
                    {burnSubtitles ? 'Aktif' : 'Nonaktif'}
                  </button>
                </div>

                <button className="btn-dark" onClick={doExport} disabled={busy}>
                  <Download size={15} />
                  {busy ? 'Merender MP4...' : 'Export MP4'}
                </button>

                {exportState && (
                  <p style={{ margin: 0, fontSize: 12.5, color: 'var(--ink-secondary)' }}>
                    {exportState}
                  </p>
                )}
              </div>
            </div>
          )}

          {page === 'Templates' && (
            <div className="template-grid">
              {TEMPLATES.map((t) => (
                <button
                  key={t.name}
                  className={`template-box ${preset === t.name ? 'active' : ''}`}
                  onClick={() => {
                    setPreset(t.name);
                    if (t.name === 'Split-Cam Viral') {
                      setLayoutMode('split_cam');
                      setAspect('9:16');
                    }
                  }}
                >
                  <span className="template-icon">Aa</span>
                  <div style={{ flex: 1 }}>
                    <b style={{ display: 'block', fontSize: 14, color: 'var(--ink)' }}>{t.name}</b>
                    <small style={{ color: 'var(--ink-muted)', fontSize: 12.5 }}>{t.desc}</small>
                  </div>
                  {preset === t.name ? (
                    <Check size={16} color="#111827" />
                  ) : (
                    <span className="pill-tag">{t.tag}</span>
                  )}
                </button>
              ))}
            </div>
          )}

          {page === 'Brand kit' && (
            <section className="white-card stack-col" style={{ maxWidth: 500 }}>
              <div className="input-field">
                <label>Handle watermark sudut kiri atas</label>
                <input
                  value={brand}
                  onChange={(e) => {
                    setBrand(e.target.value);
                    setWatermarkText(e.target.value);
                  }}
                />
              </div>
              <div className="input-field">
                <label>Tata letak bawaan</label>
                <select
                  value={layoutMode}
                  onChange={(e) => setLayoutMode(e.target.value as 'standard' | 'split_cam')}
                >
                  <option value="split_cam">Split-Cam (Facecam Atas + Gameplay Bawah)</option>
                  <option value="standard">Standard (Single Frame)</option>
                </select>
              </div>
              <div>
                <button
                  className="btn-dark"
                  onClick={() => setNotice('Pengaturan brand & tata letak disimpan untuk sesi ini.')}
                >
                  Simpan Perubahan
                </button>
              </div>
            </section>
          )}

          {page === 'Settings' && (
            <section className="white-card stack-col" style={{ maxWidth: 500 }}>
              <div className="input-field">
                <label>Rasio ekspor bawaan</label>
                <select value={aspect} onChange={(e) => setAspect(e.target.value)}>
                  <option value="9:16">9:16 (Vertikal / Shorts / Reels)</option>
                  <option value="1:1">1:1 (Persegi)</option>
                  <option value="16:9">16:9 (Lanskap)</option>
                </select>
              </div>
              <div className="input-field">
                <label>Endpoint backend lokal</label>
                <input value={API_BASE} readOnly />
              </div>
            </section>
          )}
        </main>
      </div>
    </div>
  );
}
'''

(app_dir / "page.tsx").write_text(page_tsx, encoding="utf-8")
print("Fitur Split-Cam (Facecam + Gameplay), Banner Hook, dan Subtitle Garis Tengah berhasil diterapkan!")
