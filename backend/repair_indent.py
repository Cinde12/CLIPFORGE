import py_compile
import re
import sys
from pathlib import Path

svc_path = Path(r"D:\CLIP\backend\app\services.py")
code = svc_path.read_text(encoding="utf-8")

# Pastikan import re tersedia
if "import re\n" not in code:
    code = "import re\n" + code

# Perbaiki blok try ganda di sekitar baris 143
broken_try_pattern = re.compile(
    r'    try:\s*\n\s*try:\s*\n\s*ydl_opts\["js_runtimes"\].*?except Exception:\s*\n\s*ydl_opts\["js_runtimes"\][^\n]*\n\s*with yt_dlp\.YoutubeDL\(ydl_opts\) as ydl:',
    re.DOTALL,
)

clean_try = '''    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:'''

if broken_try_pattern.search(code):
    code = broken_try_pattern.sub(clean_try, code, count=1)
else:
    # Cadangan jika format spasi sedikit berbeda
    code = re.sub(
        r'(\n[ \t]*try:\s*\n)[ \t]*try:\s*\n.*?ydl_opts\["js_runtimes"\].*?except Exception:[^\n]*\n[^\n]*\n([ \t]*with yt_dlp\.YoutubeDL\(ydl_opts\) as ydl:)',
        r'\1        with yt_dlp.YoutubeDL(ydl_opts) as ydl:',
        code,
        count=1,
        flags=re.DOTALL,
    )

# Pastikan link /live/ langsung dinormalisasi di awal fungsi mana pun yang menerima url
code = re.sub(
    r'(def [a-zA-Z0-9_]+\([^)]*\burl\s*:\s*str[^)]*\)\s*(?:->[^:]+)?:\s*\n)',
    r'\1    url = re.sub(r"https?://(?:www\\.)?youtube\\.com/live/([a-zA-Z0-9_-]{11})[^\\s]*", r"https://www.youtube.com/watch?v=\\1", url.strip())\n',
    code,
)

svc_path.write_text(code, encoding="utf-8")

# 1. Verifikasi sintaks backend
py_compile.compile(str(svc_path), doraise=True)
main_path = Path(r"D:\CLIP\backend\app\main.py")
if main_path.exists():
    py_compile.compile(str(main_path), doraise=True)
print("[OK] Sintaks services.py & main.py sudah bersih tanpa IndentationError.")

# 2. Uji akses langsung ke tautan /live/ asli milik user
sys.path.insert(0, r"D:\CLIP\backend")
from app import services

test_live_url = "https://www.youtube.com/live/mQ7Hd8780zU?si=xKX9T4McM7nZanEM"
with services.yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True}) as ydl:
    info = ydl.extract_info(test_live_url, download=False)
    print("[BERHASIL] Link /live/ terbaca:", info.get("title"))
