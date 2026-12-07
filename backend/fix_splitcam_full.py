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
    ffmpeg_bin = shutil.which(FFMPEG) or (FFMPEG if Path(FFMPEG).exists() else None)
    ydl_opts = {
        "format": (
            "bestvideo[height<=1080][vcodec!=none][ext!=mhtml]+bestaudio/"
            "best[height<=1080][vcodec!=none][ext!=mhtml]/"
            "bestvideo[vcodec!=none][ext!=mhtml]+bestaudio/"
            "best[vcodec!=none][ext!=mhtml]"
        ) if ffmpeg_bin else "best[height<=1080][vcodec!=none][ext!=mhtml]/best[vcodec!=none][ext!=mhtml]",
        "outtmpl": out_tmpl,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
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
        sub_margin_v = 928 if is_split else 210
        hook_margin_v = 1030 if is_split else 135
    elif aspect == "1:1":
        play_x, play_y, font_size, sub_margin_v, hook_margin_v = 1080, 1080, 56, 115, 80
    else:
        play_x, play_y, font_size, sub_margin_v, hook_margin_v = 1920, 1080, 60, 95, 70

    duration = max(0.1, clip_end - clip_start)
    events = []

    clean_wm = _clean_ass_text(watermark_text, upper=False)
    if clean_wm:
        events.append(
            f"Dialogue: 2,0:00:00.00,{_ass_timestamp(duration)},Watermark,,0,0,0,,{clean_wm}"
        )

    clean_hook = _clean_ass_text(hook_text, upper=True)
    if clean_hook:
        events.append(
            f"Dialogue: 1,0:00:00.00,{_ass_timestamp(duration)},HookBanner,,0,0,0,,{clean_hook}"
        )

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
    cam_position: str = "bottom_right",
    cam_x: Optional[float] = None,
    cam_y: Optional[float] = None,
    cam_zoom: float = 0.36,
    cam_stack: str = "top",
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
            presets = {
                "bottom_right": (0.98, 0.96),
                "bottom_left": (0.02, 0.96),
                "top_right": (0.98, 0.04),
                "top_left": (0.02, 0.04),
            }
            px, py = presets.get(cam_position, (0.98, 0.96))
            cx = max(0.0, min(1.0, cam_x if cam_x is not None else px))
            cy = max(0.0, min(1.0, cam_y if cam_y is not None else py))
            cz = max(0.20, min(0.75, cam_zoom))

            src_w = int(info["width"])
            src_h = int(info["height"])
            crop_h = max(64, min(src_h, int(round(src_h * cz))))
            crop_w = max(64, min(src_w, int(round(crop_h * (1080 / 960)))))
            crop_w -= crop_w % 2
            crop_h -= crop_h % 2
            crop_x = max(0, min(src_w - crop_w, int(round((src_w - crop_w) * cx))))
            crop_y = max(0, min(src_h - crop_h, int(round((src_h - crop_h) * cy))))

            cam_chain = f"[0:v:0]crop={crop_w}:{crop_h}:{crop_x}:{crop_y},scale=1080:960[cam]"
            game_chain = "[0:v:0]scale=1080:960:force_original_aspect_ratio=increase,crop=1080:960[game]"
            stack_inputs = "[cam][game]" if cam_stack == "top" else "[game][cam]"
            stack_chain = f"{stack_inputs}vstack=inputs=2,drawbox=x=0:y=956:w=1080:h=8:color=black@0.75:t=fill"
            if ass_file is not None:
                escaped_ass = str(ass_file.resolve()).replace("\\", "/").replace(":", "\\:")
                stack_chain += f",ass='{escaped_ass}'"
            stack_chain += "[vout]"
            filter_complex = f"{cam_chain};{game_chain};{stack_chain}"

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

app = FastAPI(title="CLIPFORGE Local AI Backend", version="0.3.1")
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

@app.get("/source-video/{video_id}")
def serve_source_video(video_id: str):
    safe_name = Path(video_id).name
    target = UPLOAD_DIR / safe_name
    if not target.exists() or not target.is_file():
        raise HTTPException(404, "Video sumber tidak ditemukan.")
    return FileResponse(target, media_type="video/mp4")

@app.post("/media/metadata")
async def metadata(file: Optional[UploadFile] = File(None), url: Optional[str] = Form(None)):
    path = await resolve_source(file, url)
    try:
        return {"filename": file.filename if file else path.name, "video_id": path.name, **probe_video(path)}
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
        return {"video": info, "video_id": path.name, **result}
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
            return {"video": info, "video_id": path.name, "transcript": transcript, "clips": clips,
                    "analysis_type": "manual_range"}

        transcript = await asyncio.to_thread(transcribe, path, language)
        clips = detect_clips(transcript["segments"], max_clips, min_duration, max_duration)
        return {"video": info, "video_id": path.name, "transcript": transcript, "clips": clips,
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
    cam_position: str = Form("bottom_right"),
    cam_x: Optional[float] = Form(None),
    cam_y: Optional[float] = Form(None),
    cam_zoom: float = Form(0.36),
    cam_stack: str = Form("top"),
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
            cam_x,
            cam_y,
            cam_zoom,
            cam_stack,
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

fullbleed_css = r'''
/* Exact 1:1 Full-Bleed Split-Cam Preview */
.split-pane {
  height: 50%;
  width: 100%;
  position: relative;
  overflow: hidden;
  background: #0f172a;
}

.split-pane.top-pane {
  border-bottom: 2px solid rgba(0, 0, 0, 0.85);
}

.cam-media-crop {
  position: absolute;
  top: 0;
  left: 0;
  aspect-ratio: 16 / 9;
  max-width: none !important;
  max-height: none !important;
  object-fit: cover;
  border: none;
  pointer-events: none;
}

.game-media-crop {
  position: absolute;
  top: 0;
  left: 50%;
  height: 100% !important;
  width: auto !important;
  aspect-ratio: 16 / 9;
  max-width: none !important;
  max-height: none !important;
  transform: translateX(-50%);
  object-fit: cover;
  border: none;
}

.crop-tune-box {
  padding: 12px 14px;
  border-radius: 12px;
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.slider-row {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.slider-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.slider-item label {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-secondary);
  display: flex;
  justify-content: space-between;
}

.slider-item input[type="range"] {
  width: 100%;
  accent-color: var(--primary);
  cursor: pointer;
}
'''

if ".split-pane" not in css:
    css_path.write_text(css + "\n" + fullbleed_css, encoding="utf-8")

page_path = app_dir / "page.tsx"
page_code = page_path.read_text(encoding="utf-8")

# Replace page.tsx cleanly with full-bleed Split-Cam preview, bottom_right default, top/bottom stack option, and X/Y/Zoom fine-tuning
new_page_tsx = r''''use client';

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
  { id: 'split', title: 'Split-Cam (Facecam)', desc: 'Full facecam + gameplay vertikal', icon: Grid2X2 },
  { id: 'manual', title: 'Custom Setup', desc: 'Atur durasi dan jumlah klip', icon: Settings2 },
  { id: 'overlay', title: 'Full Frame', desc: 'Crop penuh ke bingkai vertikal', icon: Layers3 },
];

const TEMPLATES = [
  { name: 'Split-Cam Viral', desc: 'Full facecam + gameplay + subtitle tengah & banner hook', tag: 'Populer' },
  { name: 'Viral Cyan Bold', desc: 'Huruf kapital putih tebal + sorotan biru cyan', tag: 'Default' },
  { name: 'Editorial Minimal', desc: 'Tipografi tenang untuk podcast dan wawancara', tag: 'Podcast' },
  { name: 'Subtle Frame', desc: 'Teks ringkas di bagian bawah layar', tag: 'Story' },
];

const CAM_PRESETS = {
  bottom_right: { label: 'Kanan Bawah (Streamer)', x: 0.98, y: 0.96 },
  bottom_left: { label: 'Kiri Bawah', x: 0.02, y: 0.96 },
  top_right: { label: 'Kanan Atas', x: 0.98, y: 0.04 },
  top_left: { label: 'Kiri Atas', x: 0.02, y: 0.04 },
} as const;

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
  const [camPosition, setCamPosition] = useState<'bottom_right' | 'bottom_left' | 'top_right' | 'top_left'>('bottom_right');
  const [camX, setCamX] = useState(0.98);
  const [camY, setCamY] = useState(0.96);
  const [camZoom, setCamZoom] = useState(0.36);
  const [camStack, setCamStack] = useState<'top' | 'bottom'>('top');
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
  const [backendVideoUrl, setBackendVideoUrl] = useState('');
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

  function handleCamPresetChange(pos: 'bottom_right' | 'bottom_left' | 'top_right' | 'top_left') {
    setCamPosition(pos);
    const p = CAM_PRESETS[pos];
    setCamX(p.x);
    setCamY(p.y);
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
      setBackendVideoUrl('');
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
    setBackendVideoUrl('');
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
      if (data.video_id) {
        setBackendVideoUrl(`${API_BASE}/source-video/${encodeURIComponent(data.video_id)}`);
      }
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

      if (data.video_id) {
        setBackendVideoUrl(`${API_BASE}/source-video/${encodeURIComponent(data.video_id)}`);
      }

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
        ? 'Merender Split-Cam (Full Facecam + Gameplay) + Subtitle dengan FFmpeg...'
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
      form.append('cam_x', String(camX));
      form.append('cam_y', String(camY));
      form.append('cam_zoom', String(camZoom));
      form.append('cam_stack', camStack);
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
  const directVideoSrc = fileUrl || backendVideoUrl;
  const hasManualInputs = Boolean(customStartText.trim() || customEndText.trim());
  const previewWords = (editCaption.trim() || 'RAJA JALAN TOL')
    .split(/\s+/)
    .slice(0, 3);

  // Exact CSS math matching FFmpeg crop=crop_w:crop_h:crop_x:crop_y inside a 1080:960 (1.125) pane
  const cropHeightPct = camZoom * 100;
  const cropWidthPct = Math.min(100, (camZoom * 1.125 / (16 / 9)) * 100);
  const camStyle = {
    height: `${100 / camZoom}%`,
    transform: `translate(${-camX * (100 - cropWidthPct)}%, ${-camY * (100 - cropHeightPct)}%)`,
  };

  const renderCamPane = (isTop: boolean) => (
    <div className={`split-pane ${isTop ? 'top-pane' : ''}`}>
      {isTop && watermarkText.trim() && (
        <div className="watermark-badge-preview">{watermarkText.trim()}</div>
      )}
      {directVideoSrc ? (
        <video
          className="cam-media-crop"
          style={camStyle}
          src={`${directVideoSrc}#t=${Math.floor(start)}`}
          muted
          loop
          autoPlay
          playsInline
        />
      ) : ytId ? (
        <iframe
          className="cam-media-crop"
          style={camStyle}
          src={`https://www.youtube.com/embed/${ytId}?start=${Math.floor(start)}&controls=0&modestbranding=1&rel=0`}
          title="Facecam preview"
        />
      ) : null}
    </div>
  );

  const renderGamePane = (isTop: boolean) => (
    <div className={`split-pane ${isTop ? 'top-pane' : ''}`}>
      {isTop && watermarkText.trim() && (
        <div className="watermark-badge-preview">{watermarkText.trim()}</div>
      )}
      {directVideoSrc ? (
        <video
          className="game-media-crop"
          src={`${directVideoSrc}#t=${Math.floor(start)}`}
          controls
          playsInline
        />
      ) : ytId ? (
        <iframe
          className="game-media-crop"
          src={`https://www.youtube.com/embed/${ytId}?start=${Math.floor(start)}&modestbranding=1&rel=0`}
          title="Gameplay preview"
          allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
          allowFullScreen
        />
      ) : null}
    </div>
  );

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
                  ? 'Sesuaikan posisi Full Facecam (atas/bawah), teks hook, dan ekspor berkas MP4.'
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
                              setBackendVideoUrl('');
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
                          Pilih format Split-Cam (Full Facecam + Gameplay) atau potong penuh standar.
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
                      {camStack === 'top' ? (
                        <>
                          {renderCamPane(true)}
                          {renderGamePane(false)}
                        </>
                      ) : (
                        <>
                          {renderGamePane(true)}
                          {renderCamPane(false)}
                        </>
                      )}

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
                      {directVideoSrc ? (
                        <video src={`${directVideoSrc}#t=${Math.floor(start)}`} controls />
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
                  <h2 style={{ margin: 0, fontSize: 16 }}>Potongan, Full Facecam & Ekspor MP4</h2>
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
                      <Grid2X2 size={14} /> Split-Cam (Full Facecam)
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
                  <div className="crop-tune-box">
                    <div className="trim-inputs">
                      <div className="input-field">
                        <label>Susunan Facecam</label>
                        <select
                          value={camStack}
                          onChange={(e) => setCamStack(e.target.value as 'top' | 'bottom')}
                        >
                          <option value="top">Facecam Atas · Gameplay Bawah</option>
                          <option value="bottom">Gameplay Atas · Facecam Bawah</option>
                        </select>
                      </div>

                      <div className="input-field">
                        <label>Sudut Kamera di Video Asli</label>
                        <select
                          value={camPosition}
                          onChange={(e) =>
                            handleCamPresetChange(
                              e.target.value as 'bottom_right' | 'bottom_left' | 'top_right' | 'top_left'
                            )
                          }
                        >
                          {Object.entries(CAM_PRESETS).map(([k, v]) => (
                            <option key={k} value={k}>
                              {v.label}
                            </option>
                          ))}
                        </select>
                      </div>
                    </div>

                    <div className="slider-row">
                      <div className="slider-item">
                        <label>
                          <span>Geser X</span>
                          <span>{Math.round(camX * 100)}%</span>
                        </label>
                        <input
                          type="range"
                          min={0}
                          max={1}
                          step={0.01}
                          value={camX}
                          onChange={(e) => setCamX(Number(e.target.value))}
                        />
                      </div>

                      <div className="slider-item">
                        <label>
                          <span>Geser Y</span>
                          <span>{Math.round(camY * 100)}%</span>
                        </label>
                        <input
                          type="range"
                          min={0}
                          max={1}
                          step={0.01}
                          value={camY}
                          onChange={(e) => setCamY(Number(e.target.value))}
                        />
                      </div>

                      <div className="slider-item">
                        <label>
                          <span>Zoom Wajah</span>
                          <span>{Math.round((1 / camZoom) * 10) / 10}x</span>
                        </label>
                        <input
                          type="range"
                          min={0.22}
                          max={0.60}
                          step={0.01}
                          value={camZoom}
                          onChange={(e) => setCamZoom(Number(e.target.value))}
                        />
                      </div>
                    </div>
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
                  <option value="split_cam">Split-Cam (Full Facecam + Gameplay)</option>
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

page_path.write_text(new_page_tsx, encoding="utf-8")
print("Full-bleed Split-Cam (Facecam Atas/Bawah + Geser X/Y/Zoom) berhasil diterapkan!")
