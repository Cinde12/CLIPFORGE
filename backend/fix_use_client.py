import re
from pathlib import Path

page_path = Path(r"D:\CLIP\app\page.tsx")
p_code = page_path.read_text(encoding="utf-8")
p_code = re.sub(r"""^\s*['"]use client['"];?\s*\r?\n?""", "", p_code, flags=re.MULTILINE)
p_code = "'use client';\n" + p_code
page_path.write_text(p_code, encoding="utf-8")

tsx_path = Path(r"D:\CLIP\app\components\NleVideoEditor.tsx")
if tsx_path.exists():
    t_code = tsx_path.read_text(encoding="utf-8")
    for old, new in [
        ("?? Potong (Split)", "Potong (Split)"),
        ("??? Hapus Potongan", "Hapus Potongan"),
        ("? Reset", "Reset"),
        ("?? {audioName}", "Musik: {audioName}"),
    ]:
        t_code = t_code.replace(old, new)
    tsx_path.write_text(t_code, encoding="utf-8")

print("[OK] 'use client' berhasil dipindahkan ke baris 1 page.tsx!")
for i, line in enumerate(p_code.splitlines()[:6], 1):
    print(f"  Baris {i}: {line}")
