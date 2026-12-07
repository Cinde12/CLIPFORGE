import http.cookiejar
import py_compile
import socket
from pathlib import Path

print("=== 1. Cek Sintaks Backend ===")
for py_file in [Path(r"D:\CLIP\backend\app\main.py"), Path(r"D:\CLIP\backend\app\services.py")]:
    if py_file.exists():
        try:
            py_compile.compile(str(py_file), doraise=True)
            print(f"[OK] {py_file.name} normal.")
        except py_compile.PyCompileError as e:
            print(f"[ERROR] {py_file.name}: {e.msg}")

print("\n=== 2. Rapikan & Cek cookies.txt ===")
cookie_path = Path(r"D:\CLIP\backend\cookies.txt")
if cookie_path.exists():
    lines = cookie_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    fixed = []
    for line in lines:
        if not line.strip() or line.startswith("#"):
            fixed.append(line)
        elif "\t" in line and len(line.split("\t")) == 7:
            fixed.append(line)
        else:
            parts = line.split(None, 6)
            fixed.append("\t".join(parts) if len(parts) == 7 else line)
    cookie_path.write_text("\n".join(fixed) + "\n", encoding="utf-8")
    jar = http.cookiejar.MozillaCookieJar(str(cookie_path))
    jar.load(ignore_discard=True, ignore_expires=True)
    print(f"[OK] cookies.txt valid ({len(jar)} entri).")
else:
    print("[PERINGATAN] cookies.txt tidak ditemukan.")

print("\n=== 3. Cek Port Server ===")
for name, port in [("Backend FastAPI", 8000), ("Frontend Next.js", 3000)]:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        is_up = s.connect_ex(("127.0.0.1", port)) == 0
        print(f"[{'AKTIF' if is_up else 'MATI'}] {name} (port {port})")
