import os, py_compile, re, subprocess, tempfile, uuid
from pathlib import Path

# ==========================================
# 1. UPDATE BACKEND (main.py): TTS + FRAME + MIX EXPORT
# ==========================================
main_path = Path(r"D:\CLIP\backend\app\main.py")
m_code = main_path.read_text(encoding="utf-8")

for imp in ["import os", "import subprocess", "import uuid", "import tempfile"]:
    if imp not in m_code:
        m_code = imp + "\n" + m_code

# Tambahkan field tts_tracks pada Pydantic model export jika ada
m_code = re.sub(
    r"(music_volume\s*:\s*float\s*=\s*[^\n]+)",
    r"\1\n    tts_tracks: list = []",
    m_code,
    count=1,
)

# Tambahkan endpoint /api/nle/tts, /api/nle/tts-audio/{tts_id}, /api/nle/frame, dan helper mix audio
tts_endpoints = '''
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
'''

if "/api/nle/tts" not in m_code:
    m_code += "\n" + tts_endpoints

# Panggil _nle_mix_tts_tracks sebelum return download_url pada /api/nle/export
if "_nle_mix_tts_tracks(" not in m_code:
    m_code = re.sub(
        r'(\n[ \t]*)(return\s*\{\s*["\']download_url["\']\s*:\s*f["\']/api/nle/[^"\']+["\'])',
        r'\1_nle_mix_tts_tracks(str(out_path), getattr(req, "tts_tracks", []) or [])\1\2',
        m_code,
        count=1,
    )

main_path.write_text(m_code, encoding="utf-8")
py_compile.compile(str(main_path), doraise=True)
print("[OK 1/2] Backend TTS & Thumbnail Frame aktif!")
