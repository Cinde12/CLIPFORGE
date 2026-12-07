import json, socket, sys, traceback, urllib.error, urllib.request
from pathlib import Path

print("=== 1. CEK PORT 8000 & TEST EXPORT ===")
s = socket.socket()
port_open = s.connect_ex(("127.0.0.1", 8000)) == 0
s.close()
print("Port 8000 aktif:", port_open)

if port_open:
    try:
        req = urllib.request.Request(
            "http://127.0.0.1:8000/api/nle/export",
            data=json.dumps({
                "video_id": "latest_raw",
                "segments": [{"start": 0, "end": 2, "timeline_start": 0}],
                "layout": "split"
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        resp = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", errors="replace")
        print("[OK] TEST EXPORT BACKEND BERHASIL:", resp)
    except urllib.error.HTTPError as e:
        print(f"[ERROR HTTP {e.code}]:", e.read().decode("utf-8", errors="replace"))
    except Exception as e:
        print("[ERROR KONEKSI/LAINNYA]:", repr(e))
else:
    print("[PERINGATAN] Port 8000 mati! Menguji import app.main secara langsung...")
    sys.path.insert(0, r"D:\CLIP\backend")
    try:
        import app.main as m
        print("[OK] app.main berhasil di-import (server hanya belum menyala).")
    except Exception:
        traceback.print_exc()

print("\n=== 2. KODE /api/nle/export DI main.py ===")
main_path = Path(r"D:\CLIP\backend\app\main.py")
if main_path.exists():
    lines = main_path.read_text(encoding="utf-8").splitlines()
    for idx, line in enumerate(lines):
        if "/api/nle/export" in line:
            for k in range(max(0, idx - 2), min(len(lines), idx + 85)):
                print(f"{k+1}: {lines[k]}")
            break

print("\n=== 3. KODE EXPORT DI NleVideoEditor.tsx ===")
for tsx in Path(r"D:\CLIP").rglob("NleVideoEditor.tsx"):
    txt = tsx.read_text(encoding="utf-8").splitlines()
    for idx, line in enumerate(txt):
        if "/api/nle/export" in line:
            start = max(0, idx - 15)
            end = min(len(txt), idx + 25)
            print(f"File: {tsx} (baris {start+1}-{end})")
            for k in range(start, end):
                print(f"{k+1}: {txt[k]}")
            break
