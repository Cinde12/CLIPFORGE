import os, re, tempfile, py_compile
from pathlib import Path

main_path = Path(r"D:\CLIP\backend\app\main.py")
code = main_path.read_text(encoding="utf-8")

if "from typing import" in code and "Optional" not in code.split("from typing import")[1].split("\n")[0]:
    code = code.replace("from typing import ", "from typing import Optional, ", 1)
elif "from typing import" not in code:
    code = "from typing import Optional\n" + code

code = code.replace("fallback_url: str | None = None", "fallback_url: Optional[str] = None")

for mod in ["os", "tempfile"]:
    if not re.search(rf'^\s*import\s+.*\b{mod}\b', code, re.MULTILINE):
        code = f"import {mod}\n" + code

main_path.write_text(code, encoding="utf-8")
py_compile.compile(str(main_path), doraise=True)
print("[OK] Syntax & kompatibilitas main.py valid!")
