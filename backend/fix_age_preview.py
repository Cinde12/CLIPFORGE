import re
from pathlib import Path

# 1. Pastikan services.py mendukung cookies.txt dan URL /live/ dengan bersih
services_path = Path(r"D:\CLIP\backend\app\services.py")
s_code = services_path.read_text(encoding="utf-8")

if "cookies.txt" not in s_code and "yt_dlp.YoutubeDL(ydl_opts)" in s_code:
    s_code = s_code.replace(
        "with yt_dlp.YoutubeDL(ydl_opts) as ydl:",
        '''cookie_file = Path(__file__).resolve().parent.parent / "cookies.txt"
    if cookie_file.exists() and cookie_file.stat().st_size > 0:
        ydl_opts["cookiefile"] = str(cookie_file)
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:''',
        1,
    )
    services_path.write_text(s_code, encoding="utf-8")
    print("Backend services.py diperbarui untuk membaca cookies.txt.")
else:
    print("Backend services.py sudah mendukung cookies.txt.")

# 2. Perbarui page.tsx agar pratinjau memakai /source-video/{videoId} jika sudah tersedia
page_path = Path(r"D:\CLIP\app\page.tsx")
p_code = page_path.read_text(encoding="utf-8")

iframe_pattern = re.compile(
    r'(<iframe[^>]*src=\{`https://www\.youtube(?:-nocookie)?\.com/embed/\$\{([^}]+)\}[^`]*`\}[^>]*/>)',
    re.DOTALL,
)

match = iframe_pattern.search(p_code)
if match and "source-video/" not in p_code:
    full_iframe = match.group(1)
    replacement = f'''{{videoId ? (
                  <video
                    src={{`${{API_BASE}}/source-video/${{videoId}}`}}
                    controls
                    className="w-full h-full object-contain bg-black"
                  />
                ) : (
                  <div className="relative w-full h-full">
                    {full_iframe}
                    <div className="bg-amber-50 border-t border-amber-200 px-3 py-1.5 text-xs text-amber-800">
                      Jika muncul pesan <b>age-restricted</b> di atas, abaikan saja—isi menit Mulai/Selesai lalu klik proses untuk memotong via server lokal.
                    </div>
                  </div>
                )}}'''
    p_code = p_code.replace(full_iframe, replacement, 1)
    page_path.write_text(p_code, encoding="utf-8")
    print("Frontend page.tsx diperbarui: pratinjau otomatis memakai stream video lokal.")
else:
    print("Frontend page.tsx sudah dikonfigurasi.")
