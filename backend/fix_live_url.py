import py_compile
import re
from pathlib import Path

# 1. Pasang pembungkus global yt_dlp + normalisasi /live/ di services.py
svc_path = Path(r"D:\CLIP\backend\app\services.py")
s_code = svc_path.read_text(encoding="utf-8")

# Pastikan import Path tersedia di bagian atas
if "from pathlib import Path" not in s_code:
    s_code = "from pathlib import Path\n" + s_code

patch_marker = "# === GLOBAL_YTDLP_LIVE_PATCH ==="
if patch_marker not in s_code and "import yt_dlp" in s_code:
    patch_block = '''import yt_dlp

# === GLOBAL_YTDLP_LIVE_PATCH ===
_OrigYoutubeDL = yt_dlp.YoutubeDL

class _PatchedYoutubeDL(_OrigYoutubeDL):
    def __init__(self, params=None, auto_init=True):
        params = dict(params or {})
        cfile = Path(__file__).resolve().parent.parent / "cookies.txt"
        if cfile.exists() and cfile.stat().st_size > 100:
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
'''
    s_code = s_code.replace("import yt_dlp", patch_block, 1)

# Normalisasi /live/ pada fungsi validasi URL jika ada
s_code = s_code.replace(
    'clean_url = url.strip()',
    'clean_url = re.sub(r"https?://(?:www\\.)?youtube\\.com/live/([a-zA-Z0-9_-]{11})[^\\s]*", r"https://www.youtube.com/watch?v=\\1", url.strip())'
)
svc_path.write_text(s_code, encoding="utf-8")

# 2. Normalisasi /live/ di main.py jika ada validasi URL
main_path = Path(r"D:\CLIP\backend\app\main.py")
if main_path.exists():
    m_code = main_path.read_text(encoding="utf-8")
    if "youtube.com/live/" not in m_code and "youtu.be" in m_code:
        m_code = m_code.replace("youtu.be/", 'youtu.be/" in url or "youtube.com/live/')
        main_path.write_text(m_code, encoding="utf-8")

# 3. Tambahkan dukungan /live/ pada ekstraktor ID YouTube di frontend page.tsx
page_path = Path(r"D:\CLIP\app\page.tsx")
if page_path.exists():
    p_code = page_path.read_text(encoding="utf-8")
    p_code = p_code.replace(r"(?:v=|youtu\.be\/)", r"(?:v=|youtu\.be\/|youtube\.com\/live\/)")
    p_code = p_code.replace(r"(?:v=|\/embed\/|youtu\.be\/)", r"(?:v=|\/embed\/|youtu\.be\/|\/live\/)")
    page_path.write_text(p_code, encoding="utf-8")

# 4. Verifikasi sintaks dan uji langsung link /live/ asli milik user
py_compile.compile(str(svc_path), doraise=True)
if main_path.exists():
    py_compile.compile(str(main_path), doraise=True)
print("[OK] Sintaks backend bersih.")

import sys
sys.path.insert(0, r"D:\CLIP\backend")
from app import services

test_live_url = "https://www.youtube.com/live/mQ7Hd8780zU?si=xKX9T4McM7nZanEM"
with services.yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True}) as ydl:
    info = ydl.extract_info(test_live_url, download=False)
    print("[BERHASIL] Link /live/ terbaca:", info.get("title"))
