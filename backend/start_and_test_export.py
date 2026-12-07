import json, os, socket, subprocess, time, urllib.error, urllib.request
from pathlib import Path

def is_port_open(port: int) -> bool:
    s = socket.socket()
    ok = s.connect_ex(("127.0.0.1", port)) == 0
    s.close()
    return ok

CREATE_NEW_CONSOLE = getattr(subprocess, "CREATE_NEW_CONSOLE", 0x00000010)

if not is_port_open(8000):
    print("[INFO] Menyalakan Backend FastAPI di port 8000...")
    py_exe = r"D:\CLIP\backend\.venv\Scripts\python.exe"
    if not os.path.exists(py_exe):
        py_exe = "python"
    subprocess.Popen(
        [py_exe, "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"],
        cwd=r"D:\CLIP\backend",
        creationflags=CREATE_NEW_CONSOLE,
    )

if not is_port_open(3000):
    print("[INFO] Menyalakan Frontend Next.js di port 3000...")
    subprocess.Popen(
        ["cmd.exe", "/k", "npm run dev"],
        cwd=r"D:\CLIP",
        creationflags=CREATE_NEW_CONSOLE,
    )

for _ in range(20):
    if is_port_open(8000):
        break
    time.sleep(1)

if not is_port_open(8000):
    print("[ERROR] Port 8000 tetap gagal menyala. Periksa jendela terminal hitam baru yang muncul.")
    raise SystemExit(1)

print("[OK] Server Backend (8000) aktif! Menguji render /api/nle/export...")
payload = {
    "video_id": "latest_raw",
    "fallback_url": "",
    "segments": [{"start": 0.0, "end": 2.0, "timeline_start": 0.0}],
    "layout": "split",
    "cam_position": "bottom",
    "cam_zoom": 1.0,
    "cam_x": 50,
    "cam_y": 50,
    "hook_text": "",
    "watermark": "",
    "subtitles": [],
    "texts": [],
    "stickers": [],
    "sub_y": 32,
    "filter_name": "none",
    "audio_id": None,
    "music_volume": 0.3,
    "orig_volume": 1.0,
    "orig_audio_start": 0.0,
    "orig_audio_end": 2.0,
    "bgm_start": 0.0,
    "bgm_end": 2.0,
    "tts_tracks": [],
    "images": [],
}

try:
    req = urllib.request.Request(
        "http://127.0.0.1:8000/api/nle/export",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    resp = urllib.request.urlopen(req, timeout=90).read().decode("utf-8", errors="replace")
    print("[OK] EXPORT BERHASIL:", resp)
except urllib.error.HTTPError as e:
    print(f"[HTTP ERROR {e.code}]:", e.read().decode("utf-8", errors="replace"))
    lines = Path(r"D:\CLIP\backend\app\main.py").read_text(encoding="utf-8").splitlines()
    for k in range(478, min(len(lines), 570)):
        print(f"{k+1}: {lines[k]}")
except Exception as e:
    print("[ERROR]:", repr(e))
