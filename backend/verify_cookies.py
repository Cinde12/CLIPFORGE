import http.cookiejar
from pathlib import Path

cookie_path = Path(r"D:\CLIP\backend\cookies.txt")
lines = cookie_path.read_text(encoding="utf-8").splitlines()
fixed_lines = []
for line in lines:
    if not line.strip() or line.startswith("#"):
        fixed_lines.append(line)
    elif "\t" in line and len(line.split("\t")) == 7:
        fixed_lines.append(line)
    else:
        parts = line.split(None, 6)
        fixed_lines.append("\t".join(parts) if len(parts) == 7 else line)

cookie_path.write_text("\n".join(fixed_lines) + "\n", encoding="utf-8")

jar = http.cookiejar.MozillaCookieJar(str(cookie_path))
jar.load(ignore_discard=True, ignore_expires=True)
svc = Path(r"D:\CLIP\backend\app\services.py").read_text(encoding="utf-8")

print(f"Cookies siap: {len(jar)} entri valid di {cookie_path}")
print(f"Backend aktif membaca cookies: {'cookiefile' in svc}")
