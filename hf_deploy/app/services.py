import json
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

# === GLOBAL_YTDLP_LIVE_PATCH ===
_OrigYoutubeDL = yt_dlp.YoutubeDL

def _find_latest_youtube_cookies():
    candidates = []
    folders = [Path(__file__).resolve().parent.parent, Path.home() / "Downloads"]
    for folder in folders:
        if not folder.exists():
            continue
        for f in folder.glob("*cookies*.txt"):
            try:
                if f.is_file() and f.stat().st_size > 100 and ".youtube.com" in f.read_text(encoding="utf-8", errors="ignore"):
                    candidates.append(f)
            except Exception:
                pass
    if not candidates:
        return None
    return max(candidates, key=lambda p: p.stat().st_mtime)

class _PatchedYoutubeDL(_OrigYoutubeDL):
    def __init__(self, params=None, auto_init=True):
        params = dict(params or {})
        cfile = _find_latest_youtube_cookies()
        if cfile:
            params["cookiefile"] = str(cfile)
        try:
            params["js_runtimes"] = yt_dlp.parse_options(
                ["--js-runtimes", "deno", "--js-runtimes", "node"]
            ).ydl_opts.get("js_runtimes", {"deno": {}, "node": {}})
        except Exception:
            params["js_runtimes"] = {"deno": {}, "node": {}}
        super().__init__(params, auto_init=auto_init)

    def extract_info(self, url, *args, **kwargs):
        if isinstance(url, str) and "youtube.com/live/" in url:
            vid = url.split("youtube.com/live/")[1].split("?")[0].split("/")[0]
            url = f"https://www.youtube.com/watch?v={vid}"
        return super().extract_info(url, *args, **kwargs)

yt_dlp.YoutubeDL = _PatchedYoutubeDL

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
    url = re.sub(r"https?://(?:www\.)?youtube\.com/live/([a-zA-Z0-9_-]{11})[^\s]*", r"https://www.youtube.com/watch?v=\1", url.strip())
    clean_url = re.sub(r"https?://(?:www\.)?youtube\.com/live/([a-zA-Z0-9_-]{11})[^\s]*", r"https://www.youtube.com/watch?v=\1", url.strip())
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
    if "youtube.com/live/" in clean_url:
        vid_part = clean_url.split("youtube.com/live/")[1].split("?")[0].split("/")[0]
        clean_url = f"https://www.youtube.com/watch?v={vid_part}"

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

    backend_dir = Path(__file__).resolve().parent.parent
    downloads_dir = Path.home() / "Downloads"
    cookie_candidates = [
        backend_dir / "cookies.txt",
        backend_dir / "www.youtube.com_cookies.txt",
        downloads_dir / "cookies.txt",
        downloads_dir / "www.youtube.com_cookies.txt",
    ]
    cookie_file = next((p for p in cookie_candidates if p.exists() and p.stat().st_size > 100), None)
    if cookie_file:
        ydl_opts["cookiefile"] = str(cookie_file)

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.extract_info(clean_url, download=True)
    except Exception as e:
        if "confirm your age" in str(e).lower():
            raise RuntimeError(
                r"Video dibatasi usia (18+). Ekspor cookies YouTube (cookies.txt) ke folder Downloads atau D:\CLIPackend\cookies.txt lalu coba lagi."
            )
        raise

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

def detect_facecam_box(source: Path, start: float = 0.0, end: Optional[float] = None) -> dict:
    """Detect streamer webcam coordinates (including capped/angled faces) and snap cleanly to webcam borders."""
    fallback = {"x": 0.99, "y": 0.99, "zoom": 0.35, "detected": False}
    try:
        import cv2
        info = probe_video(source)
        src_w = int(info.get("width") or 0)
        src_h = int(info.get("height") or 0)
        dur = float(info.get("duration") or 0)
        if src_w <= 0 or src_h <= 0:
            return fallback

        cascade_dir = Path(cv2.data.haarcascades)
        cascades = []
        for cname in ("haarcascade_frontalface_default.xml", "haarcascade_frontalface_alt2.xml", "haarcascade_profileface.xml"):
            cpath = cascade_dir / cname
            if cpath.exists():
                clf = cv2.CascadeClassifier(str(cpath))
                if not clf.empty():
                    cascades.append((cname, clf))

        t0 = max(0.0, start)
        t1 = min(dur, end) if (end and dur > 0) else (end or min(dur, t0 + 30.0))
        if t1 <= t0:
            t1 = min(dur, t0 + 5.0) if dur > 0 else t0 + 5.0

        sample_times = [t0 + (t1 - t0) * r for r in (0.12, 0.30, 0.50, 0.70, 0.88)]
        hits = []
        for idx, ts in enumerate(sample_times):
            tmp_jpg = source.parent / f"face-{uuid.uuid4().hex}-{idx}.jpg"
            try:
                cmd = [FFMPEG, "-y", "-ss", f"{ts:.2f}", "-i", str(source), "-frames:v", "1", "-q:v", "4", str(tmp_jpg)]
                subprocess.run(cmd, capture_output=True, text=True, check=True)
                img = cv2.imread(str(tmp_jpg))
                if img is None:
                    continue
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                gray = cv2.equalizeHist(gray)
                min_sz = (max(32, src_w // 32), max(32, src_h // 32))

                for cname, clf in cascades:
                    faces = clf.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=4, minSize=min_sz)
                    for (fx, fy, fw, fh) in faces:
                        cx_norm = (fx + fw * 0.5) / src_w
                        cy_norm = (fy + fh * 0.5) / src_h
                        is_corner = (cx_norm < 0.35 or cx_norm > 0.65) and (cy_norm < 0.38 or cy_norm > 0.62)
                        weight = (fw * fh) * (2.2 if is_corner else 0.5)
                        hits.append((weight, cx_norm, cy_norm, fh / src_h))

                    if "profileface" in cname:
                        flipped = cv2.flip(gray, 1)
                        pfaces = clf.detectMultiScale(flipped, scaleFactor=1.1, minNeighbors=4, minSize=min_sz)
                        for (fx, fy, fw, fh) in pfaces:
                            orig_fx = src_w - (fx + fw)
                            cx_norm = (orig_fx + fw * 0.5) / src_w
                            cy_norm = (fy + fh * 0.5) / src_h
                            is_corner = (cx_norm < 0.35 or cx_norm > 0.65) and (cy_norm < 0.38 or cy_norm > 0.62)
                            weight = (fw * fh) * (2.2 if is_corner else 0.5)
                            hits.append((weight, cx_norm, cy_norm, fh / src_h))
            except Exception:
                pass
            finally:
                tmp_jpg.unlink(missing_ok=True)

        if not hits:
            return fallback

        hits.sort(key=lambda item: item[0], reverse=True)
        top_hits = hits[:3]
        avg_fx = sum(h[1] for h in top_hits) / len(top_hits)
        avg_fy = sum(h[2] for h in top_hits) / len(top_hits)
        avg_fh = sum(h[3] for h in top_hits) / len(top_hits)

        cz = max(0.32, min(0.46, round(max(0.35, avg_fh * 2.3), 2)))
        crop_h = src_h * cz
        crop_w = min(src_w, crop_h * (1080.0 / 960.0))

        desired_left = avg_fx * src_w - crop_w * 0.5
        desired_top = avg_fy * src_h - crop_h * 0.45

        cx = max(0.0, min(1.0, desired_left / max(1.0, src_w - crop_w)))
        cy = max(0.0, min(1.0, desired_top / max(1.0, src_h - crop_h)))

        # Snap flush to screen border when webcam sits in a corner
        if avg_fy > 0.65:
            cy = max(0.96, cy)
        elif avg_fy < 0.35:
            cy = min(0.04, cy)
        if avg_fx > 0.68:
            cx = max(0.96, cx)
        elif avg_fx < 0.32:
            cx = min(0.04, cx)

        return {"x": round(cx, 3), "y": round(cy, 3), "zoom": round(cz, 2), "detected": True}
    except Exception:
        return fallback

def _is_valid_caption(text: str) -> bool:
    t = text.strip()
    if len(t) < 2:
        return False
    # Filter out single-character punctuation or repeated hallucination artifacts
    if re.fullmatch(r"[\W_]+", t):
        return False
    return True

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
                vad_parameters={"threshold": 0.20, "min_speech_duration_ms": 80, "min_silence_duration_ms": 350, "speech_pad_ms": 350},
                word_timestamps=True,
                condition_on_previous_text=False,
                no_speech_threshold=0.92,
                compression_ratio_threshold=2.2,
                log_prob_threshold=-1.0,
            )
            rows = []
            for s in segments:
                clean_seg_text = s.text.strip()
                if not _is_valid_caption(clean_seg_text):
                    continue
                words = []
                if getattr(s, "words", None):
                    for w in s.words:
                        wt = (w.word or "").strip()
                        if wt and _is_valid_caption(wt):
                            words.append({
                                "word": wt,
                                "start": round(float(w.start) + offset, 3),
                                "end": round(float(w.end) + offset, 3),
                            })
                rows.append({
                    "start": round(float(s.start) + offset, 3),
                    "end": round(float(s.end) + offset, 3),
                    "text": clean_seg_text,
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
                "-vn", "-acodec", "pcm_s16le", "-ar", "16000", "-af", "highpass=f=85,lowpass=f=7800,dynaudnorm=f=150:g=15", "-ac", "1", str(temp_wav)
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
        play_x, play_y, font_size = 1080, 1920, 68
        sub_margin_v = 924 if is_split else 210
        hook_margin_v = 1045 if is_split else 135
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
Style: Default,Arial Black,{font_size},&H00FFFFFF,&H00FFF000,&H00000000,&H96000000,-1,0,0,0,100,100,1,0,1,4.8,1.5,2,40,40,{sub_margin_v},1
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
    cam_position: str = "auto",
    cam_x: Optional[float] = None,
    cam_y: Optional[float] = None,
    cam_zoom: float = 0.44,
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
            tr = transcribe(source, "id", clip_start=start, clip_end=end)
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
            if cam_position == "auto" and cam_x is None and cam_y is None:
                auto_box = detect_facecam_box(source, start, end)
                cx, cy, cz = auto_box["x"], auto_box["y"], auto_box["zoom"]
            else:
                presets = {
                    "bottom_right": (0.99, 0.99),
                    "bottom_left": (0.01, 0.99),
                    "top_right": (0.99, 0.01),
                    "top_left": (0.01, 0.01),
                }
                px, py = presets.get(cam_position, (0.99, 0.99))
                cx = max(0.0, min(1.0, cam_x if cam_x is not None else px))
                cy = max(0.0, min(1.0, cam_y if cam_y is not None else py))
                cz = max(0.24, min(0.75, cam_zoom))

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
