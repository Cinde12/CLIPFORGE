import re
from pathlib import Path

services_path = Path(r"D:\CLIP\backend\app\services.py")
code = services_path.read_text(encoding="utf-8")

pattern = re.compile(
    r'    cookie_file = Path\(__file__\)\.resolve\(\)\.parent\.parent / "cookies\.txt".*?raise\n',
    re.DOTALL,
)

replacement = '''    backend_dir = Path(__file__).resolve().parent.parent
    downloads_dir = Path.home() / "Downloads"
    cookie_candidates = [
        backend_dir / "cookies.txt",
        backend_dir / "www.youtube.com_cookies.txt",
        downloads_dir / "cookies.txt",
        downloads_dir / "www.youtube.com_cookies.txt",
    ]
    cookie_file = next((p for p in cookie_candidates if p.exists() and p.stat().st_size > 100), None)
    if cookie_file:
        ydl_opts["cookiefile"] = str(cookie_file)

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.extract_info(clean_url, download=True)
    except Exception as e:
        if "confirm your age" in str(e).lower():
            raise RuntimeError(
                r"Video dibatasi usia (18+). Ekspor cookies YouTube (cookies.txt) ke folder Downloads atau D:\CLIP\backend\cookies.txt lalu coba lagi."
            )
        raise
'''

match = pattern.search(code)
if match:
    code = code[:match.start()] + replacement + code[match.end():]
else:
    old_dl = '''    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.extract_info(clean_url, download=True)'''
    assert old_dl in code, "Blok yt_dlp tidak ditemukan di services.py"
    code = code.replace(old_dl, replacement.rstrip(), 1)

services_path.write_text(code, encoding="utf-8")
print("1. Pembaruan services.py BERHASIL.")

candidates = [
    Path(r"D:\CLIP\backend\cookies.txt"),
    Path(r"D:\CLIP\backend\www.youtube.com_cookies.txt"),
    Path.home() / "Downloads" / "cookies.txt",
    Path.home() / "Downloads" / "www.youtube.com_cookies.txt",
]
found = next((p for p in candidates if p.exists() and p.stat().st_size > 100), None)
if found:
    print(f"2. File cookies DITEMUKAN di: {found}")
else:
    print("2. File cookies BELUM ADA. Ekspor dari ekstensi 'Get cookies.txt LOCALLY' di youtube.com ke folder Downloads.")
