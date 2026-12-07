import ast
from pathlib import Path

main_path = Path("D:/CLIP/backend/app/main.py")
code = main_path.read_text(encoding="utf-8")

new_serve_source_video = '''@app.get("/source-video/{video_id}")
def serve_source_video(video_id: str):
    safe_name = Path(video_id).name
    target = UPLOAD_DIR / safe_name
    if not target.exists() or not target.is_file():
        fb = _nle_fallback_find_video(video_id, "")
        if fb and os.path.exists(str(fb)):
            target = Path(fb)
    if not target.exists() or not target.is_file():
        raise HTTPException(404, "Video sumber tidak ditemukan.")
    return FileResponse(target, media_type="video/mp4")'''

new_find_source_video = '''def _nle_find_source_video(video_id: str, fallback_url: str = "") -> Path:
    exts = (".mp4", ".mkv", ".webm", ".mov")
    candidates = [p for p in _NLE_BASE_DIR.rglob(f"*{video_id}*") if p.is_file() and p.suffix.lower() in exts and "nle_exports" not in str(p)]
    if not candidates:
        fb = _nle_fallback_find_video(video_id, fallback_url)
        if fb and os.path.exists(str(fb)):
            candidates = [Path(fb)]
    if not candidates:
        raise _NleHTTPException(status_code=404, detail=f"Video sumber '{video_id}' tidak ditemukan.")
    candidates.sort(key=lambda x: (0 if "clip" not in x.name.lower() else 1, -x.stat().st_size))
    return candidates[0]'''

tree = ast.parse(code)
lines = code.splitlines(keepends=True)
replacements = []
for node in tree.body:
    if isinstance(node, ast.FunctionDef) and node.name == "serve_source_video":
        s = node.decorator_list[0].lineno - 1 if node.decorator_list else node.lineno - 1
        replacements.append((s, node.end_lineno, new_serve_source_video))
    elif isinstance(node, ast.FunctionDef) and node.name == "_nle_find_source_video":
        s = node.decorator_list[0].lineno - 1 if node.decorator_list else node.lineno - 1
        replacements.append((s, node.end_lineno, new_find_source_video))

for s, e, rep in sorted(replacements, key=lambda x: x[0], reverse=True):
    lines[s:e] = [rep + "\n"]

code = "".join(lines)
code = code.replace(
    "_nle_find_source_video(req.video_id)",
    '_nle_find_source_video(req.video_id, getattr(req, "fallback_url", "") or "")'
)
ast.parse(code)
main_path.write_text(code, encoding="utf-8")
print(f"[OK] {len(replacements)} fungsi di main.py berhasil diperbaiki!")
