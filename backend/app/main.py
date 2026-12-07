import re
import os
import tempfile
import asyncio
import json
import uuid
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from .config import UPLOAD_DIR, OUTPUT_DIR, MAX_UPLOAD_MB, FFMPEG, FFPROBE
from .services import (
    probe_video,
    transcribe,
    detect_clips,
    render_clip,
    download_youtube_video,
    detect_facecam_box,
)

app = FastAPI(title="CLIPFORGE Local AI Backend", version="0.3.2")
app.add_middleware(CORSMiddleware, allow_origin_regex=".*",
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








def _nle_fallback_find_video(video_id="", fallback_url=""):
    import os, tempfile
    from pathlib import Path
    from urllib.parse import urlparse, unquote

    candidates = []
    for raw_val in [fallback_url, video_id]:
        if not raw_val:
            continue
        parsed = unquote(urlparse(str(raw_val)).path).rstrip("/")
        base = Path(parsed).name if "/" in parsed else str(raw_val).strip()
        stem = Path(base).stem
        for c in [base, stem]:
            if c and c not in ("latest_clip", "latest_raw") and c not in candidates:
                candidates.append(c)

    exts = {".mp4", ".mkv", ".webm", ".mov", ".avi"}
    skip_dirs = {"node_modules", ".next", ".venv", "venv", ".git", "__pycache__"}
    all_videos = []

    tmp_root = Path(tempfile.gettempdir())
    if tmp_root.exists():
        base_depth = len(tmp_root.parts)
        for cur_root, dirs, files in os.walk(str(tmp_root)):
            if len(Path(cur_root).parts) - base_depth >= 3:
                dirs[:] = []
            for fn in files:
                p = Path(cur_root) / fn
                if p.suffix.lower() in exts and not p.name.startswith("nle_export"):
                    all_videos.append(p)

    clip_root = Path("D:/CLIP")
    if clip_root.exists():
        for cur_root, dirs, files in os.walk(str(clip_root)):
            dirs[:] = [d for d in dirs if d not in skip_dirs]
            for fn in files:
                p = Path(cur_root) / fn
                if p.suffix.lower() in exts and not p.name.startswith("nle_export"):
                    all_videos.append(p)

    for cand in candidates:
        for f in all_videos:
            if f.name == cand or f.stem == cand or cand in f.stem:
                return str(f)

    if str(video_id).strip() == "latest_clip":
        clip_vids = [f for f in all_videos if "clip" in str(f.parent).lower() or "clip" in f.stem.lower()]
        if clip_vids:
            clip_vids.sort(key=lambda x: x.stat().st_mtime, reverse=True)
            return str(clip_vids[0])

    if all_videos:
        all_videos.sort(key=lambda x: x.stat().st_mtime, reverse=True)
        return str(all_videos[0])
    return None


@app.middleware("http")
async def _cors_fix(req, call_next):
    from fastapi.responses import Response, JSONResponse
    if req.method == "OPTIONS":
        r = Response(status_code=204)
    else:
        try:
            r = await call_next(req)
        except Exception as e:
            r = JSONResponse(status_code=500, content={"detail": str(e)})
    r.headers["Access-Control-Allow-Origin"] = "*"
    r.headers["Access-Control-Allow-Methods"] = "*"
    r.headers["Access-Control-Allow-Headers"] = "*"
    return r

@app.middleware("http")
async def _cors_pna(req, call_next):
    from fastapi.responses import Response
    r = Response(status_code=204) if req.method == "OPTIONS" else await call_next(req)
    r.headers["Access-Control-Allow-Origin"] = req.headers.get("origin") or "*"
    r.headers["Access-Control-Allow-Methods"] = "*"
    r.headers["Access-Control-Allow-Headers"] = "*"
    r.headers["Access-Control-Allow-Private-Network"] = "true"
    return r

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
        fb = _nle_fallback_find_video(video_id, "")
        if fb and os.path.exists(str(fb)):
            target = Path(fb)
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
                           language: Optional[str] = Form("id")):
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
                  language: Optional[str] = Form("id"), max_clips: int = Form(5),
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
            detected_cam = await asyncio.to_thread(detect_facecam_box, path, clip_start, safe_end)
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
            return {
                "video": info,
                "video_id": path.name,
                "detected_cam": detected_cam,
                "transcript": transcript,
                "clips": clips,
                "analysis_type": "manual_range",
            }

        transcript = await asyncio.to_thread(transcribe, path, language)
        clips = detect_clips(transcript["segments"], max_clips, min_duration, max_duration)
        sample_start = clips[0]["start"] if clips else 0.0
        sample_end = clips[0]["end"] if clips else min(total_dur, 30.0)
        detected_cam = await asyncio.to_thread(detect_facecam_box, path, sample_start, sample_end)
        return {
            "video": info,
            "video_id": path.name,
            "detected_cam": detected_cam,
            "transcript": transcript,
            "clips": clips,
            "analysis_type": "transcript_heuristics",
            "notice": "Skor momen berbasis teks/transkrip, bukan pemahaman visual adegan.",
        }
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
    cam_position: str = Form("auto"),
    cam_x: Optional[float] = Form(None),
    cam_y: Optional[float] = Form(None),
    cam_zoom: float = Form(0.44),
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

# === NLE_STUDIO_ENDPOINTS ===
import shutil as _nle_shutil
import subprocess as _nle_subprocess
import uuid as _nle_uuid
from fastapi import File as _NleFile, UploadFile as _NleUploadFile, HTTPException as _NleHTTPException
from fastapi.responses import FileResponse as _NleFileResponse
from pydantic import BaseModel as _NleBaseModel
from typing import List as _NleList, Optional as _NleOptional

_NLE_BASE_DIR = Path(__file__).resolve().parent.parent
_NLE_AUDIO_DIR = _NLE_BASE_DIR / "storage" / "nle_audio"
_NLE_EXPORT_DIR = _NLE_BASE_DIR / "storage" / "nle_exports"
_NLE_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
_NLE_EXPORT_DIR.mkdir(parents=True, exist_ok=True)
_NLE_FFMPEG = _nle_shutil.which("ffmpeg") or "ffmpeg"

def _nle_find_source_video(video_id: str, fallback_url: str = "") -> Path:
    exts = (".mp4", ".mkv", ".webm", ".mov")
    candidates = [p for p in _NLE_BASE_DIR.rglob(f"*{video_id}*") if p.is_file() and p.suffix.lower() in exts and "nle_exports" not in str(p)]
    if not candidates:
        fb = _nle_fallback_find_video(video_id, fallback_url)
        if fb and os.path.exists(str(fb)):
            candidates = [Path(fb)]
    if not candidates:
        raise _NleHTTPException(status_code=404, detail=f"Video sumber '{video_id}' tidak ditemukan.")
    candidates.sort(key=lambda x: (0 if "clip" not in x.name.lower() else 1, -x.stat().st_size))
    return candidates[0]

def _nle_ass_time(sec: float) -> str:
    sec = max(0.0, float(sec))
    h, m, s = int(sec // 3600), int((sec % 3600) // 60), int(sec % 60)
    cs = int(round((sec - int(sec)) * 100))
    if cs >= 100:
        s += 1
        cs = 0
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

def _nle_hex_to_ass(hex_color: str) -> str:
    c = (hex_color or "#FFFFFF").strip().lstrip("#")
    return f"&H00{c[4:6]}{c[2:4]}{c[0:2]}".upper() if len(c) == 6 else "&H00FFFFFF"

class _NleSegment(_NleBaseModel):
    start: float
    end: float

class _NleTextLayer(_NleBaseModel):
    text: str
    start: float
    end: float
    x: float = 50.0
    y: float = 22.0
    fontSize: int = 38
    color: str = "#FFFFFF"
    bgStyle: str = "pill"

class _NleSubtitleItem(_NleBaseModel):
    start: float
    end: float
    text: str

class _NleExportRequest(_NleBaseModel):
    video_id: str
    fallback_url: Optional[str] = None
    clip_start: float = 0.0
    clip_end: float = 30.0
    segments: _NleList[_NleSegment] = []
    layout: str = "split"
    cam_position: str = "top"
    cam_x: float = 0.99
    cam_y: float = 0.99
    cam_zoom: float = 0.35
    effect: str = "none"
    hook_text: str = ""
    watermark: str = "@clipforge"
    text_layers: _NleList[_NleTextLayer] = []
    subtitles: _NleList[_NleSubtitleItem] = []
    sub_color: str = "#38BDF8"
    sub_y: float = 52.0
    audio_id: _NleOptional[str] = None
    music_volume: float = 0.35
    tts_tracks: list = []
    images: list = []
    orig_audio_start: float = 0.0
    orig_audio_end: float = 0.0
    bgm_start: float = 0.0
    bgm_end: float = 0.0
    voice_volume: float = 1.0


@app.get("/api/nle/source-video/{video_id}")
async def nle_source_video(video_id: str):
    src = _nle_find_source_video(video_id)
    return _NleFileResponse(src, media_type="video/mp4")

@app.post("/api/nle/upload-audio")
async def nle_upload_audio(file: _NleUploadFile = _NleFile(...)):
    ext = Path(file.filename or "soundtrack.mp3").suffix.lower()
    if ext not in (".mp3", ".wav", ".m4a", ".aac", ".ogg"):
        ext = ".mp3"
    audio_id = _nle_uuid.uuid4().hex[:12]
    dest = _NLE_AUDIO_DIR / f"{audio_id}{ext}"
    with dest.open("wb") as out:
        _nle_shutil.copyfileobj(file.file, out)
    return {"audio_id": audio_id, "filename": file.filename or dest.name, "url": f"/api/nle/audio/{audio_id}"}

@app.get("/api/nle/audio/{audio_id}")
async def nle_get_audio(audio_id: str):
    matches = list(_NLE_AUDIO_DIR.glob(f"{audio_id}.*"))
    if not matches:
        raise _NleHTTPException(status_code=404, detail="Soundtrack tidak ditemukan.")
    return _NleFileResponse(matches[0])

@app.get("/api/nle/download/{filename}")
async def nle_download_export(filename: str):
    target = (_NLE_EXPORT_DIR / Path(filename).name).resolve()
    if not target.exists():
        raise _NleHTTPException(status_code=404, detail="Hasil ekspor tidak ditemukan.")
    return _NleFileResponse(target, media_type="video/mp4", filename=target.name)






for _cls in list(globals().values()):
    if isinstance(_cls, type) and _cls.__name__.startswith("_Nle") and (hasattr(_cls, "model_fields") or hasattr(_cls, "__fields__")):
        if not hasattr(_cls, "get"):
            _cls.get = lambda self, k, d=None: getattr(self, k, d)


def _nle_ass_ts(sec: float) -> str:
    t = max(0.0, float(sec))
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = int(t % 60)
    cs = int(round((t - int(t)) * 100))
    if cs >= 100:
        s += 1
        cs = 0
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

@app.post("/api/nle/export")
async def nle_export_video(req: _NleExportRequest):
    src_video = _nle_find_source_video(req.video_id, getattr(req, "fallback_url", "") or "")
    segs = req.segments or [_NleSegment(start=0.0, end=max(1.0, req.clip_end - req.clip_start))]
    valid_segs = [s for s in segs if (s.end - s.start) > 0.15]
    if not valid_segs:
        raise _NleHTTPException(status_code=400, detail="Minimal harus ada 1 segmen video.")

    job_id = _nle_uuid.uuid4().hex[:10]
    ass_path = _NLE_EXPORT_DIR / f"overlay_{job_id}.ass"
    out_path = _NLE_EXPORT_DIR / f"clipforge-edit-{job_id}.mp4"
    sub_primary = _nle_hex_to_ass(req.sub_color)
    sub_pos_y = int(max(120, min(1800, (req.sub_y / 100.0) * 1920)))

    ass_lines = [
        "[Script Info]", "ScriptType: v4.00+", "PlayResX: 1080", "PlayResY: 1920", "ScaledBorderAndShadow: yes", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: ViralSub,Arial,62,{sub_primary},&H00FFFFFF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,4,2,5,40,40,40,1",
        "Style: HookBanner,Arial,52,&H00FFFFFF,&H00FFFFFF,&H00000000,&HC8000000,-1,0,0,0,100,100,0,0,3,14,0,5,50,50,40,1",
        "Style: Watermark,Arial,30,&H88FFFFFF,&H88FFFFFF,&H66000000,&H00000000,-1,0,0,0,100,100,0,0,1,2,0,7,36,36,36,1",
        "Style: CustomText,Arial,48,&H00FFFFFF,&H00FFFFFF,&H00000000,&HB4000000,-1,0,0,0,100,100,0,0,1,3,2,5,30,30,30,1", "",
        "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    total_dur = sum(s.end - s.start for s in valid_segs)
    if req.watermark.strip():
        ass_lines.append(f"Dialogue: 2,0:00:00.00,{_nle_ass_time(total_dur)},Watermark,,0,0,0,,{{\\pos(44,48)}}{req.watermark.strip()}")
    if req.hook_text.strip():
        hk_y = 1045 if req.layout == "split" else 340
        ass_lines.append(f"Dialogue: 3,0:00:00.00,{_nle_ass_time(total_dur)},HookBanner,,0,0,0,,{{\\pos(540,{hk_y})}}{req.hook_text.strip().upper()}")

    for tl in req.text_layers:
        if tl.text.strip() and tl.end > tl.start:
            tx, ty = int((tl.x / 100.0) * 1080), int((tl.y / 100.0) * 1920)
            tc = _nle_hex_to_ass(tl.color)
            bstyle = "\\bord12\\3c&H000000&" if tl.bgStyle == "pill" else ("\\bord4\\shad2" if tl.bgStyle == "dark" else "\\bord2\\shad0")
            ass_lines.append(f"Dialogue: 4,{_nle_ass_time(tl.start)},{_nle_ass_time(tl.end)},CustomText,,0,0,0,,{{\\pos({tx},{ty})\\fs{tl.fontSize}\\c{tc}{bstyle}}}{tl.text.strip()}")

    acc_time = 0.0
    for seg in valid_segs:
        for tx in getattr(req, "texts", []) or []:
            t_txt = str(tx.get("text", "")).strip()
            if not t_txt: continue
            ts, te = _nle_ass_ts(float(tx.get("start", 0))), _nle_ass_ts(float(tx.get("end", 5)))
            px = int(max(60, min(1020, float(tx.get("x", 50)) / 100.0 * 1080)))
            py = int(max(80, min(1840, float(tx.get("y", 25)) / 100.0 * 1920)))
            fs = int(tx.get("fontSize", 46))
            esc = t_txt.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")
            ass_lines.append(f"Dialogue: 2,{ts},{te},Default,,0,0,0,,{{\\an5\\pos({px},{py})\\fs{fs}\\b1\\c&H00FFFFFF&\\3c&H00000000&\\bord4}}{esc}")
        for st in getattr(req, "stickers", []) or []:
            s_txt = str(st.get("label", "")).strip()
            if not s_txt: continue
            ts, te = _nle_ass_ts(float(st.get("start", 0))), _nle_ass_ts(float(st.get("end", 4)))
            px = int(max(80, min(1000, float(st.get("x", 50)) / 100.0 * 1080)))
            py = int(max(100, min(1820, float(st.get("y", 55)) / 100.0 * 1920)))
            esc = s_txt.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")
            ass_lines.append(f"Dialogue: 3,{ts},{te},Default,,0,0,0,,{{\\an5\\pos({px},{py})\\fs52\\b1\\c&H0000E5FF&\\3c&H00111111&\\bord5}}{esc}")
        for sub in (req.subtitles or []):
            raw_txt = str(sub.get("text", "")).strip().upper()
            if not raw_txt:
                continue
            s_start = float(sub.get("start", 0.0))
            s_end = max(s_start + 0.15, float(sub.get("end", s_start + 1.0)))
            py = int(max(120, min(1800, float(getattr(req, 'sub_y', 32)) / 100.0 * 1920)))
            words = [w for w in raw_txt.split() if w]
            w_dur = (s_end - s_start) / max(1, len(words))
            for wi in range(len(words)):
                ws = _nle_ass_ts(s_start + wi * w_dur)
                we = _nle_ass_ts(s_start + (wi + 1) * w_dur)
                parts = []
                for idx_w, w in enumerate(words):
                    ew = w.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")
                    col = "\\c&H00FFE500&" if idx_w == wi else "\\c&H00FFFFFF&"
                    parts.append("{" + col + "}" + ew)
                line_txt = " ".join(parts)
                ass_lines.append(f"Dialogue: 1,{ws},{we},Default,,0,0,0,,{{\\an5\\pos(540,{py})\\fs60\\b1\\bord6\\shad2\\3c&H00000000&\\4c&H80000000&}}{line_txt}")
    ass_path.write_text("\n".join(ass_lines) + "\n", encoding="utf-8")

    fc, c_in = [], []
    for i, seg in enumerate(valid_segs):
        a_s, a_e = max(0.0, req.clip_start + seg.start), max(0.15, req.clip_start + seg.end)
        fc.append(f"[0:v]trim=start={a_s:.3f}:end={a_e:.3f},setpts=PTS-STARTPTS[vs{i}]")
        fc.append(f"[0:a]atrim=start={a_s:.3f}:end={a_e:.3f},asetpts=PTS-STARTPTS[as{i}]")
        c_in.append(f"[vs{i}][as{i}]")
    if len(valid_segs) > 1:
        fc.append(f"{''.join(c_in)}concat=n={len(valid_segs)}:v=1:a=1[vc][ac]")
        v_cur, a_cur = "[vc]", "[ac]"
    else:
        v_cur, a_cur = "[vs0]", "[as0]"

    if req.layout == "split":
        cz, cx, cy = max(0.30, min(0.80, req.cam_zoom)), max(0.0, min(1.0, req.cam_x)), max(0.0, min(1.0, req.cam_y))
        fc.append(f"{v_cur}split=2[vt][vb]")
        cam_f = f"crop=w='min(iw,ih*{cz:.3f}*(1080/672))':h='ih*{cz:.3f}':x='(iw-ow)*{cx:.3f}':y='(ih-oh)*{cy:.3f}',scale=1080:672:flags=lanczos,setsar=1"
        gam_f = "crop=w='min(iw,ih*(1080/1248))':h='ih':x='(iw-ow)/2':y='(ih-oh)/2',scale=1080:1248:flags=lanczos,setsar=1"
        fc.append(f"[vt]{gam_f if req.cam_position == 'bottom' else cam_f}[v1]")
        fc.append(f"[vb]{cam_f if req.cam_position == 'bottom' else gam_f}[v2]")
        fc.append("[v1][v2]vstack=inputs=2[vl]")
    else:
        fc.append(f"{v_cur}crop=w='min(iw,ih*(9/16))':h='ih':x='(iw-ow)/2':y=0,scale=1080:1920:flags=lanczos,setsar=1[vl]")
    v_cur = "[vl]"

    ef_map = {
        "vivid": "eq=contrast=1.14:saturation=1.32:brightness=0.02",
        "cinematic": "eq=contrast=1.22:saturation=0.86:brightness=-0.03",
        "warm": "colorbalance=rs=0.08:gs=0.02:bs=-0.08,eq=saturation=1.15",
        "vintage": "curves=vintage,eq=saturation=0.85",
        "bw": "hue=s=0,eq=contrast=1.24",
    }
    if req.effect in ef_map:
        fc.append(f"{v_cur}{ef_map[req.effect]}[ve]")
        v_cur = "[ve]"

    ass_esc = str(ass_path).replace("\\", "/").replace(":", "\\:")
    fc.append(f"{v_cur}ass='{ass_esc}'[vout]")

    cmd = [_NLE_FFMPEG, "-y", "-i", str(src_video)]
    aud_m = list(_NLE_AUDIO_DIR.glob(f"{req.audio_id}.*")) if req.audio_id else []
    if aud_m:
        cmd += ["-stream_loop", "-1", "-i", str(aud_m[0])]
        fc.append(f"{a_cur}volume={req.voice_volume:.2f}[av]")
        fc.append(f"[1:a]atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,volume={req.music_volume:.2f}[am]")
        fc.append("[av][am]amix=inputs=2:duration=first:dropout_transition=2[aout]")
    else:
        fc.append(f"{a_cur}volume={req.voice_volume:.2f}[aout]")

    cmd += ["-filter_complex", ";".join(fc), "-map", "[vout]", "-map", "[aout]", "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out_path)]
    proc = _nle_subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not out_path.exists():
        raise _NleHTTPException(status_code=500, detail=f"Gagal render: {proc.stderr[-300:]}")
    return {"status": "ok", "filename": out_path.name, "download_url": f"/api/nle/download/{out_path.name}"}

@app.get("/api/nle/latest-clip")
def nle_latest_clip():
    try:
        p = Path(_nle_find_source_video("latest_clip"))
        return {"url": f"/api/nle/source-video/{p.stem}", "filename": p.name, "is_clip": True}
    except Exception:
        return {"url": "", "filename": "", "is_clip": False}


def _nle_mix_tts_tracks(video_path: str, tts_tracks: list) -> None:
    if not tts_tracks or not os.path.exists(video_path):
        return
    tts_dir = Path(tempfile.gettempdir()) / "clipforge_nle_tts"
    valid = []
    for item in tts_tracks:
        tid = Path(str(item.get("tts_id", ""))).stem
        mp3 = tts_dir / f"{tid}.mp3"
        if tid and mp3.exists():
            valid.append((str(mp3), max(0.0, float(item.get("start", 0.0))), max(0.1, float(item.get("volume", 1.2)))))
    if not valid:
        return
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", video_path],
        capture_output=True, text=True
    )
    has_audio = bool(probe.stdout.strip())
    cmd = ["ffmpeg", "-y", "-i", video_path]
    for mp3, _, _ in valid:
        cmd.extend(["-i", mp3])
    filters = []
    labels = []
    if has_audio:
        filters.append("[0:a]aresample=44100[base_a]")
        labels.append("[base_a]")
    else:
        filters.append("anullsrc=r=44100:cl=stereo[base_a]")
        labels.append("[base_a]")
    for idx, (_, start_sec, vol) in enumerate(valid):
        delay_ms = int(round(start_sec * 1000))
        lbl = f"[tts_{idx}]"
        filters.append(f"[{idx + 1}:a]aresample=44100,adelay={delay_ms}|{delay_ms},volume={vol:.2f}{lbl}")
        labels.append(lbl)
    filters.append(f"{''.join(labels)}amix=inputs={len(labels)}:duration=first:dropout_transition=0:normalize=0[aout]")
    tmp_out = f"{video_path}.ttsmix.mp4"
    cmd.extend(["-filter_complex", ";".join(filters), "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", tmp_out])
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0 and os.path.exists(tmp_out):
        os.replace(tmp_out, video_path)
    elif os.path.exists(tmp_out):
        os.remove(tmp_out)

@app.post("/api/nle/tts")
async def nle_generate_tts(payload: dict):
    text = str(payload.get("text", "")).strip()
    if not text:
        raise HTTPException(status_code=400, detail="Teks suara tidak boleh kosong.")
    voice = str(payload.get("voice", "id-ID-ArdiNeural")).strip() or "id-ID-ArdiNeural"
    rate = str(payload.get("rate", "+0%")).strip() or "+0%"
    tts_dir = Path(tempfile.gettempdir()) / "clipforge_nle_tts"
    tts_dir.mkdir(parents=True, exist_ok=True)
    tts_id = f"tts_{uuid.uuid4().hex[:12]}"
    out_mp3 = tts_dir / f"{tts_id}.mp3"
    try:
        import edge_tts
        communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
        await communicate.save(str(out_mp3))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gagal membuat suara TTS: {e}")
    dur = 2.5
    try:
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(out_mp3)],
            capture_output=True, text=True, timeout=10
        )
        val = float(probe.stdout.strip())
        if val > 0:
            dur = round(val, 2)
    except Exception:
        dur = round(max(1.2, len(text.split()) * 0.42), 2)
    return {
        "tts_id": tts_id,
        "audio_url": f"/api/nle/tts-audio/{tts_id}",
        "duration": dur,
        "text": text,
        "voice": voice,
    }

@app.get("/api/nle/tts-audio/{tts_id}")
def nle_get_tts_audio(tts_id: str):
    safe_id = Path(tts_id).stem
    mp3_path = Path(tempfile.gettempdir()) / "clipforge_nle_tts" / f"{safe_id}.mp3"
    if not mp3_path.exists():
        raise HTTPException(status_code=404, detail="File audio TTS tidak ditemukan.")
    return FileResponse(str(mp3_path), media_type="audio/mpeg")

@app.get("/api/nle/frame")
def nle_extract_frame(video_id: str = "latest_clip", t: float = 0.0):
    src = _nle_find_source_video(video_id)
    frame_dir = Path(tempfile.gettempdir()) / "clipforge_nle_tts"
    frame_dir.mkdir(parents=True, exist_ok=True)
    out_jpg = frame_dir / f"frame_{uuid.uuid4().hex[:10]}.jpg"
    subprocess.run(
        ["ffmpeg", "-y", "-ss", f"{max(0.0, float(t)):.2f}", "-i", src, "-frames:v", "1", "-q:v", "2", str(out_jpg)],
        capture_output=True, timeout=15
    )
    if not out_jpg.exists():
        raise HTTPException(status_code=500, detail="Gagal mengambil frame video.")
    return FileResponse(str(out_jpg), media_type="image/jpeg")


def _nle_overlay_images(video_path: str, images: list) -> None:
    if not images or not os.path.exists(video_path):
        return
    media_dir = Path(tempfile.gettempdir()) / "clipforge_nle_media"
    valid = []
    for item in images:
        iid = Path(str(item.get("image_id", ""))).stem
        matches = list(media_dir.glob(f"{iid}.*")) if iid else []
        if matches and matches[0].exists():
            valid.append((
                str(matches[0]),
                max(0.0, float(item.get("start", 0.0))),
                max(0.2, float(item.get("end", 5.0))),
                max(0.0, min(100.0, float(item.get("x", 50.0)))),
                max(0.0, min(100.0, float(item.get("y", 50.0)))),
                max(5.0, min(200.0, float(item.get("scale", 35.0)))),
                bool(item.get("full_cover", False)),
            ))
    if not valid:
        return
    cmd = ["ffmpeg", "-y", "-i", video_path]
    for img_p, _, _, _, _, _, _ in valid:
        cmd.extend(["-loop", "1", "-i", img_p])
    filters = ["[0:v]format=yuv420p[vbase]"]
    prev_v = "[vbase]"
    for idx, (_, st, en, xp, yp, sc, full_cover) in enumerate(valid):
        img_lbl = f"[ovimg_{idx}]"
        out_lbl = f"[vov_{idx}]"
        if full_cover:
            filters.append(f"[{idx + 1}:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,format=rgba{img_lbl}")
            filters.append(f"{prev_v}{img_lbl}overlay=x=0:y=0:enable='between(t,{st:.2f},{en:.2f})':shortest=1:format=auto{out_lbl}")
        else:
            target_w = max(40, int(round(1080 * (sc / 100.0))))
            if target_w % 2 != 0:
                target_w += 1
            filters.append(f"[{idx + 1}:v]scale={target_w}:-2:flags=lanczos,format=rgba{img_lbl}")
            filters.append(
                f"{prev_v}{img_lbl}overlay=x='main_w*{xp:.2f}/100-overlay_w/2':y='main_h*{yp:.2f}/100-overlay_h/2':enable='between(t,{st:.2f},{en:.2f})':shortest=1:format=auto{out_lbl}"
            )
        prev_v = out_lbl
    tmp_out = f"{video_path}.imgov.mp4"
    cmd.extend([
        "-filter_complex", ";".join(filters),
        "-map", prev_v,
        "-map", "0:a?",
        "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "copy",
        tmp_out,
    ])
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0 and os.path.exists(tmp_out):
        os.replace(tmp_out, video_path)
    elif os.path.exists(tmp_out):
        os.remove(tmp_out)


@app.post("/api/nle/upload-image")
async def nle_upload_image(file: UploadFile = File(...)):
    media_dir = Path(tempfile.gettempdir()) / "clipforge_nle_media"
    media_dir.mkdir(parents=True, exist_ok=True)
    ext = Path(file.filename or "image.png").suffix.lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
        ext = ".png"
    img_id = f"img_{uuid.uuid4().hex[:12]}"
    out_path = media_dir / f"{img_id}{ext}"
    content = await file.read()
    out_path.write_bytes(content)
    return {
        "image_id": img_id,
        "image_url": f"/api/nle/media-image/{img_id}",
        "filename": file.filename or out_path.name,
    }

@app.get("/api/nle/media-image/{image_id}")
def nle_get_media_image(image_id: str):
    safe_id = Path(image_id).stem
    media_dir = Path(tempfile.gettempdir()) / "clipforge_nle_media"
    matches = list(media_dir.glob(f"{safe_id}.*"))
    if not matches or not matches[0].exists():
        raise HTTPException(status_code=404, detail="Gambar tidak ditemukan.")
    return FileResponse(str(matches[0]))


def _nle_apply_track_offsets(video_path: str, segments: list, orig_audio_start: float = 0.0, orig_audio_end: float = 0.0) -> None:
    if not os.path.exists(video_path):
        return
    lead_gap = 0.0
    if segments:
        lead_gap = max(0.0, float(segments[0].get("timeline_start", 0.0)))
    a_start = max(0.0, float(orig_audio_start or 0.0))
    a_end = max(0.0, float(orig_audio_end or 0.0))
    if lead_gap <= 0.05 and a_start <= 0.05 and a_end <= 0.05:
        return
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", video_path],
        capture_output=True, text=True
    )
    has_audio = bool(probe.stdout.strip())
    tmp_out = f"{video_path}.shift.mp4"
    filters = []
    if lead_gap > 0.05:
        filters.append(f"color=c=black:s=1080x1920:r=30:d={lead_gap:.2f}[vgap]")
        filters.append("[0:v]setpts=PTS-STARTPTS[vmain]")
        filters.append("[vgap][vmain]concat=n=2:v=1:a=0[vout]")
        v_map = "[vout]"
    else:
        v_map = "0:v"

    if has_audio:
        a_chain = "[0:a]aresample=44100"
        if a_end > a_start + 0.1:
            a_chain += f",atrim=0:{max(0.1, a_end - a_start):.2f},asetpts=PTS-STARTPTS"
        total_delay_ms = int(round((lead_gap + a_start) * 1000))
        if total_delay_ms > 0:
            a_chain += f",adelay={total_delay_ms}|{total_delay_ms}"
        a_chain += "[aout]"
        filters.append(a_chain)
        a_map = "[aout]"
    else:
        a_map = None

    if not filters:
        return
    cmd = ["ffmpeg", "-y", "-i", video_path, "-filter_complex", ";".join(filters), "-map", v_map]
    if a_map:
        cmd.extend(["-map", a_map, "-c:a", "aac", "-b:a", "192k"])
    cmd.extend(["-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p", tmp_out])
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0 and os.path.exists(tmp_out):
        os.replace(tmp_out, video_path)
    elif os.path.exists(tmp_out):
        os.remove(tmp_out)


@app.get("/api/nle/audio-file/{audio_id}")
async def nle_get_audio_file(audio_id: str):
    from fastapi.responses import FileResponse
    safe_stem = Path(audio_id).stem
    for folder_name in ["clipforge_nle_audio", "clipforge_nle_media"]:
        d = Path(tempfile.gettempdir()) / folder_name
        if d.exists():
            matches = list(d.glob(f"{safe_stem}.*"))
            if matches and matches[0].exists():
                return FileResponse(str(matches[0]))
    raise HTTPException(status_code=404, detail="File audio tidak ditemukan")
