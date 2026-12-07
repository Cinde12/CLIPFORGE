import py_compile
import re
from pathlib import Path

# 1. Tambahkan endpoint pemutar video sumber di backend (/api/nle/source-video/{video_id})
main_path = Path(r"D:\CLIP\backend\app\main.py")
m_code = main_path.read_text(encoding="utf-8")
if "/api/nle/source-video/{video_id}" not in m_code and "def _nle_find_source_video" in m_code:
    route_code = r'''
@app.get("/api/nle/source-video/{video_id}")
async def nle_source_video(video_id: str):
    src = _nle_find_source_video(video_id)
    return _NleFileResponse(src, media_type="video/mp4")
'''
    m_code = m_code.replace('@app.post("/api/nle/upload-audio")', route_code + '\n@app.post("/api/nle/upload-audio")', 1)
    main_path.write_text(m_code, encoding="utf-8")
    py_compile.compile(str(main_path), doraise=True)

# 2. Arahkan videoSrc di NleVideoEditor.tsx ke /api/nle/source-video/${videoId}
tsx_path = Path(r"D:\CLIP\app\components\NleVideoEditor.tsx")
t_code = tsx_path.read_text(encoding="utf-8")
t_code = t_code.replace("`${apiBase}/source-video/${videoId}`", "`${apiBase}/api/nle/source-video/${videoId}`")
tsx_path.write_text(t_code, encoding="utf-8")

# 3. Ambil ekspresi videoId dan halaman kembali dari page.tsx.bak
page_path = Path(r"D:\CLIP\app\page.tsx")
bak_path = Path(r"D:\CLIP\app\page.tsx.bak")
src = bak_path.read_text(encoding="utf-8") if bak_path.exists() else page_path.read_text(encoding="utf-8")
cur = page_path.read_text(encoding="utf-8")

api_calls = re.findall(r"`\$\{API_BASE\}/[^`]+`", src)
body_ids = re.findall(r"(?:video_id|videoId|source_id|file_id|job_id|media_id)\s*:\s*([a-zA-Z0-9_?.[\]]+)", src)
state_list = re.findall(r"const\s+\[(\w+),\s*set\w+\]\s*=\s*useState", src)
page_vals = list(dict.fromkeys(re.findall(r"setPage\(\s*['\"]([^'\"]+)['\"]\s*\)", src)))

vid_expr = None
for expr in body_ids:
    if expr not in ('""', "''", "null", "undefined"):
        vid_expr = expr
        break

if not vid_expr:
    for call in api_calls:
        m = re.search(r"\$\{([a-zA-Z0-9_?.[\]]+)\}", call.replace("${API_BASE}", ""))
        if m and m.group(1) not in ("selected", "idx", "i"):
            vid_expr = m.group(1)
            break

if not vid_expr:
    for v in state_list:
        if v not in ("clips", "selected", "transcript", "page") and re.search(r"id|video|source|file|job|project|meta", v, re.I):
            vid_expr = f"typeof {v} === 'string' ? {v} : ({v}?.video_id || {v}?.id || '')"
            break

if not vid_expr:
    vid_expr = '(clips[selected] as any)?.video_id || ""'

clips_page = next((p for p in page_vals if p != "New project" and re.search(r"clip|result|project|list|studio", p, re.I)), None)
on_back_expr = f"() => setPage(clips.length > 0 ? '{clips_page}' : 'New project')" if clips_page else "() => setPage('New project')"

cur = re.sub(r"videoId=\{[^}]*\}", f"videoId={{{vid_expr}}}", cur, count=1)
cur = re.sub(r"onBack=\{[^\n]+\}", f"onBack={{{on_back_expr}}}", cur, count=1)
page_path.write_text(cur, encoding="utf-8")

print("[OK] videoId terpasang:", vid_expr)
print("[OK] onBack terpasang:", on_back_expr)
print("     States di page.tsx:", state_list)
print("     Halaman setPage:", page_vals)
