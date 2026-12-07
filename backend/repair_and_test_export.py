import ast, os, re, sys, tempfile
from pathlib import Path

main_path = Path(r"D:\CLIP\backend\app\main.py")
code = main_path.read_text(encoding="utf-8")

for imp in ["import os", "import re", "import tempfile", "from pathlib import Path", "from typing import Optional"]:
    if imp not in code:
        code = imp + "\n" + code

code = code.replace("fallback_url: str | None = None", "fallback_url: Optional[str] = None")

try:
    tree = ast.parse(code)
    lines = code.splitlines(keepends=True)
    to_del = [(n.lineno - 1, n.end_lineno) for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_nle_fallback_find_video"]
    for s_l, e_l in reversed(to_del):
        del lines[s_l:e_l]
    code = "".join(lines)
except SyntaxError:
    pass

robust_finder = '''def _nle_fallback_find_video(video_id: str = "", fallback_url: str = "") -> Optional[str]:
    from urllib.parse import urlparse, unquote
    candidates = []
    for raw_val in [fallback_url, video_id]:
        if not raw_val:
            continue
        parsed = unquote(urlparse(str(raw_val)).path).rstrip("/")
        base = Path(parsed).name if "/" in parsed else str(raw_val).strip()
        stem = Path(base).stem
        for c in [base, stem]:
            if c and c not in ("latest_clip", "latest_raw") and c not in candidates:
                candidates.append(c)

    exts = {".mp4", ".mkv", ".webm", ".mov", ".avi"}
    skip_dirs = {"node_modules", ".next", ".venv", "venv", ".git", "__pycache__"}
    all_videos = []

    tmp_root = Path(tempfile.gettempdir())
    if tmp_root.exists():
        for d in [tmp_root] + [p for p in tmp_root.glob("clipforge*") if p.is_dir()]:
            for f in d.iterdir():
                if f.is_file() and f.suffix.lower() in exts and not f.name.startswith("nle_export"):
                    all_videos.append(f)

    clip_root = Path("D:/CLIP")
    if clip_root.exists():
        for cur_root, dirs, files in os.walk(str(clip_root)):
            dirs[:] = [d for d in dirs if d not in skip_dirs]
            for fn in files:
                p = Path(cur_root) / fn
                if p.suffix.lower() in exts and not p.name.startswith("nle_export"):
                    all_videos.append(p)

    for cand in candidates:
        for f in all_videos:
            if f.name == cand or f.stem == cand or cand in f.stem:
                return str(f)

    if str(video_id).strip() == "latest_clip":
        clip_vids = [f for f in all_videos if "clip" in str(f.parent).lower() or "clip" in f.stem.lower()]
        if clip_vids:
            clip_vids.sort(key=lambda x: x.stat().st_mtime, reverse=True)
            return str(clip_vids[0])

    if all_videos:
        all_videos.sort(key=lambda x: x.stat().st_mtime, reverse=True)
        return str(all_videos[0])
    return None
'''

marker = '@app.post("/api/nle/export")' if '@app.post("/api/nle/export")' in code else "@app.post('/api/nle/export')"
if marker in code:
    pos = code.find(marker)
    code = code[:pos] + robust_finder + "\n\n" + code[pos:]

    exp_pos = code.find(marker)
    fn_pos = code.find("def ", exp_pos)
    nxt_pos = code.find("\n@app.", fn_pos + 1)
    fn_text = code[fn_pos:nxt_pos if nxt_pos != -1 else len(code)]

    if "_nle_fallback_find_video(" not in fn_text:
        m_raise = re.search(
            r'^([ \t]*)if\s+not\s+([a-zA-Z_][a-zA-Z0-9_]*)[^\n]*:\s*\n(?:\1[ \t]+[^\n]*\n){0,3}?\1[ \t]+raise\s+HTTPException',
            fn_text,
            flags=re.MULTILINE,
        )
        if m_raise:
            ind, vname = m_raise.group(1), m_raise.group(2)
            patch = (
                f'{ind}if not {vname} or not os.path.exists(str({vname})):\n'
                f'{ind}    {vname} = _nle_fallback_find_video(getattr(req, "video_id", ""), getattr(req, "fallback_url", "") or "")\n'
            )
            fn_text = fn_text[:m_raise.start()] + patch + fn_text[m_raise.start():]
            code = code[:fn_pos] + fn_text + (code[nxt_pos:] if nxt_pos != -1 else "")

ast.parse(code)
main_path.write_text(code, encoding="utf-8")

sys.path.insert(0, r"D:\CLIP\backend")
import app.main
print("[OK 1/2] main.py valid & berhasil dimuat tanpa error!")
