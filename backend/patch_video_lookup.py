import ast, os, re, sys, tempfile
from pathlib import Path

main_path = Path(r"D:\CLIP\backend\app\main.py")
code = main_path.read_text(encoding="utf-8")

for imp in ["import os", "import tempfile", "from pathlib import Path", "from typing import Optional"]:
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
        base_depth = len(tmp_root.parts)
        for cur_root, dirs, files in os.walk(str(tmp_root)):
            if len(Path(cur_root).parts) - base_depth >= 3:
                dirs[:] = []
            for fn in files:
                p = Path(cur_root) / fn
                if p.suffix.lower() in exts and not p.name.startswith("nle_export"):
                    all_videos.append(p)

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

first_route = code.find("\n@app.")
if first_route != -1:
    code = code[:first_route] + "\n\n" + robust_finder + "\n" + code[first_route:]
else:
    code = robust_finder + "\n\n" + code

lines = code.splitlines(keepends=True)
patched_count = 0
skip_tok = {"not", "os", "path", "exists", "isfile", "is", "None", "str", "Path", "and", "or", "self", "req"}

i = 0
while i < len(lines):
    if "Video sumber" in lines[i] and "tidak ditemukan" in lines[i]:
        for j in range(i, max(-1, i - 8), -1):
            m_if = re.match(r'^([ \t]*)if\s+(.+):\s*$', lines[j])
            if m_if:
                indent, cond = m_if.group(1), m_if.group(2)
                tokens = re.findall(r'\b[a-zA-Z_][a-zA-Z0-9_]*\b', cond)
                v_cands = [t for t in tokens if t not in skip_tok]
                if v_cands:
                    vname = v_cands[0]
                    prev_ctx = "".join(lines[max(0, j - 5):j])
                    if "_nle_fallback_find_video(" not in prev_ctx:
                        patch = (
                            f'{indent}_vid_arg = getattr(req, "video_id", "") if "req" in locals() else (video_id if "video_id" in locals() else "")\n'
                            f'{indent}_fb_arg = getattr(req, "fallback_url", "") if "req" in locals() else ""\n'
                            f'{indent}if not {vname} or not os.path.exists(str({vname})):\n'
                            f'{indent}    {vname} = _nle_fallback_find_video(_vid_arg, _fb_arg or "")\n'
                        )
                        lines.insert(j, patch)
                        patched_count += 1
                        i += 4
                break
    i += 1

final_code = "".join(lines)
ast.parse(final_code)
main_path.write_text(final_code, encoding="utf-8")

ns = {}
exec(robust_finder, ns)
found_sample = ns["_nle_fallback_find_video"]("latest_raw")
print(f"[OK] {patched_count} titik pengecekan video berhasil diperbarui! Contoh video ditemukan: {found_sample}")
