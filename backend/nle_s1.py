import py_compile
from pathlib import Path

main_path = Path(r"D:\CLIP\backend\app\main.py")
m_code = main_path.read_text(encoding="utf-8")

marker = "# === NLE_STUDIO_ENDPOINTS ==="
if marker in m_code:
    m_code = m_code[:m_code.index(marker)].rstrip()

nle_backend = r'''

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

def _nle_find_source_video(video_id: str) -> Path:
    exts = (".mp4", ".mkv", ".webm", ".mov")
    candidates = [p for p in _NLE_BASE_DIR.rglob(f"*{video_id}*") if p.is_file() and p.suffix.lower() in exts and "nle_exports" not in str(p)]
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
    voice_volume: float = 1.0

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

@app.post("/api/nle/export")
async def nle_export_video(req: _NleExportRequest):
    src_video = _nle_find_source_video(req.video_id)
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
        for sub in req.subtitles:
            ov_s, ov_e = max(seg.start, sub.start), min(seg.end, sub.end)
            if ov_e - ov_s > 0.08 and sub.text.strip():
                ass_lines.append(f"Dialogue: 5,{_nle_ass_time(acc_time + ov_s - seg.start)},{_nle_ass_time(acc_time + ov_e - seg.start)},ViralSub,,0,0,0,,{{\\pos(540,{sub_pos_y})}}{sub.text.strip().upper()}")
        acc_time += seg.end - seg.start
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
        cz, cx, cy = max(0.25, min(0.75, req.cam_zoom)), max(0.0, min(1.0, req.cam_x)), max(0.0, min(1.0, req.cam_y))
        fc.append(f"{v_cur}split=2[vt][vb]")
        cam_f = f"crop=w='min(iw,ih*{cz:.3f}*(1080/960))':h='ih*{cz:.3f}':x='(iw-ow)*{cx:.3f}':y='(ih-oh)*{cy:.3f}',scale=1080:960:flags=lanczos,setsar=1"
        gam_f = "crop=w='min(iw,ih*(1080/960))':h='ih':x='(iw-ow)/2':y=0,scale=1080:960:flags=lanczos,setsar=1"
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
'''
main_path.write_text(m_code + nle_backend, encoding="utf-8")
py_compile.compile(str(main_path), doraise=True)
print("[OK 1/4] Backend NLE endpoints berhasil dipasang!")
