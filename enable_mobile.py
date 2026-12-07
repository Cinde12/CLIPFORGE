from pathlib import Path

# 1. Buat API_BASE di frontend otomatis mengikuti alamat IP PC saat dibuka dari HP
page_path = Path(r"D:\CLIP\app\page.tsx")
page_code = page_path.read_text(encoding="utf-8")
old_api = "const API_BASE = process.env.NEXT_PUBLIC_CLIPFORGE_API || 'http://127.0.0.1:8000';"
new_api = """const API_BASE =
  process.env.NEXT_PUBLIC_CLIPFORGE_API ||
  (typeof window !== 'undefined'
    ? `http://${window.location.hostname}:8000`
    : 'http://127.0.0.1:8000');"""
if old_api in page_code:
    page_path.write_text(page_code.replace(old_api, new_api, 1), encoding="utf-8")

# 2. Izinkan CORS dari IP HP di backend FastAPI
main_path = Path(r"D:\CLIP\backend\app\main.py")
main_code = main_path.read_text(encoding="utf-8")
old_cors = 'allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],'
if old_cors in main_code:
    main_path.write_text(main_code.replace(old_cors, 'allow_origin_regex=".*",', 1), encoding="utf-8")

# 3. Ubah Start-Clipforge.bat agar mendengarkan koneksi jaringan (0.0.0.0)
bat_path = Path(r"D:\CLIP\Start-Clipforge.bat")
if bat_path.exists():
    bat_code = bat_path.read_text(encoding="ascii")
    bat_code = bat_code.replace("--host 127.0.0.1 --port 8000", "--host 0.0.0.0 --port 8000")
    bat_code = bat_code.replace("npm run dev", "npx next dev -H 0.0.0.0 -p 3000")
    bat_path.write_text(bat_code, encoding="ascii")

print("Konfigurasi akses HP berhasil diterapkan!")
