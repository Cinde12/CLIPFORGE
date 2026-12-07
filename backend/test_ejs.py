from pathlib import Path
import yt_dlp

# 1. Konfigurasi js_runtimes otomatis di services.py agar backend memakai Deno & Node.js
svc = Path(r"D:\CLIP\backend\app\services.py")
code = svc.read_text(encoding="utf-8")
if "js_runtimes" not in code and "ydl_opts = {" in code:
    js_block = '''    try:
        ydl_opts["js_runtimes"] = yt_dlp.parse_options(["--js-runtimes", "deno", "--js-runtimes", "node"]).ydl_opts.get("js_runtimes", {"deno": {}, "node": {}})
    except Exception:
        ydl_opts["js_runtimes"] = {"deno": {}, "node": {}}
'''
    code = code.replace("    with yt_dlp.YoutubeDL(ydl_opts) as ydl:", js_block + "\n    with yt_dlp.YoutubeDL(ydl_opts) as ydl:", 1)
    svc.write_text(code, encoding="utf-8")
    print("[OK] js_runtimes (Deno & Node) ditambahkan ke services.py")

# 2. Uji akses video 18+ langsung dengan runtime JS + cookies.txt
opts = yt_dlp.parse_options([
    "--js-runtimes", "deno",
    "--js-runtimes", "node",
    "--cookies", r"D:\CLIP\backend\cookies.txt",
    "--simulate",
    "--print", "title",
]).ydl_opts

with yt_dlp.YoutubeDL(opts) as ydl:
    info = ydl.extract_info("https://www.youtube.com/watch?v=mQ7Hd8780zU", download=False)
    print("[BERHASIL] Judul video terbaca:", info.get("title"))
