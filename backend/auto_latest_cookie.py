import py_compile
import re
from pathlib import Path

svc_path = Path(r"D:\CLIP\backend\app\services.py")
code = svc_path.read_text(encoding="utf-8")

new_patch = '''# === GLOBAL_YTDLP_LIVE_PATCH ===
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

yt_dlp.YoutubeDL = _PatchedYoutubeDL'''

pattern = re.compile(
    r"# === GLOBAL_YTDLP_LIVE_PATCH ===.*?yt_dlp\.YoutubeDL = _PatchedYoutubeDL",
    re.DOTALL,
)
match = pattern.search(code)
assert match, "Blok GLOBAL_YTDLP_LIVE_PATCH tidak ditemukan di services.py"
code = code[:match.start()] + new_patch + code[match.end():]
svc_path.write_text(code, encoding="utf-8")

py_compile.compile(str(svc_path), doraise=True)
print("[OK] Auto-deteksi cookies terbaru dari Downloads aktif & sintaks bersih!")
