import subprocess
import sys
from pathlib import Path

print("=== 1. Memperbarui yt-dlp ke versi terbaru ===")
subprocess.run([sys.executable, "-m", "pip", "install", "-U", "yt-dlp"], check=False)

svc = Path(r"D:\CLIP\backend\app\services.py")
if svc.exists():
    code = svc.read_text(encoding="utf-8")
    if "youtube.com/live/" not in code and "ydl_opts = {" in code:
        helper = '''    if "youtube.com/live/" in clean_url:
        vid_part = clean_url.split("youtube.com/live/")[1].split("?")[0].split("/")[0]
        clean_url = f"https://www.youtube.com/watch?v={vid_part}"
'''
        code = code.replace("    ydl_opts = {", helper + "\n    ydl_opts = {", 1)
        svc.write_text(code, encoding="utf-8")
        print("[OK] Format URL /live/ otomatis diubah ke watch?v= di services.py")

print("\n=== 2. Menguji Akses ke Video YouTube ===")
cookie_file = Path(r"D:\CLIP\backend\cookies.txt")
test_url = "https://www.youtube.com/watch?v=mQ7Hd8780zU"
cmd = [sys.executable, "-m", "yt_dlp", "--simulate", "--no-warnings", "--print", "title"]
if cookie_file.exists():
    cmd += ["--cookies", str(cookie_file)]
cmd.append(test_url)

res = subprocess.run(cmd, capture_output=True, text=True)
if res.returncode == 0:
    print(f"[BERHASIL] Video terbaca! Judul: {res.stdout.strip()}")
else:
    print("[GAGAL] Pesan asli dari YouTube:")
    print(res.stderr.strip() or res.stdout.strip())
