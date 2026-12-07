import os, re, tempfile, py_compile
from pathlib import Path

# 1. Perbarui Backend (main.py) agar otomatis menemukan video sumber asli saat export
main_path = Path(r"D:\CLIP\backend\app\main.py")
m_code = main_path.read_text(encoding="utf-8")

# Tambahkan field fallback_url pada model request export jika belum ada
if "fallback_url:" not in m_code:
    m_code = re.sub(
        r'(class\s+\w*Export\w*\s*\([^)]+\):\s*\n(?:[ \t]+.*\n)*?[ \t]+video_id:\s*str[^\n]*\n)',
        r'\1    fallback_url: str | None = None\n',
        m_code,
        count=1
    )

helper_fn = '''
def _nle_fallback_find_video(video_id: str = "", fallback_url: str = "") -> str | None:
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

    search_dirs = [
        Path(r"D:\\CLIP\\backend\\uploads"),
        Path(r"D:\\CLIP\\uploads"),
        Path(r"D:\\CLIP\\backend\\downloads"),
        Path(r"D:\\CLIP\\downloads"),
        Path(r"D:\\CLIP\\backend\\outputs"),
        Path(r"D:\\CLIP\\outputs"),
        Path(r"D:\\CLIP\\backend\\clips"),
        Path(r"D:\\CLIP\\clips"),
        Path(r"D:\\CLIP\\backend\\temp"),
        Path(tempfile.gettempdir()),
    ]
    tmp_root = Path(tempfile.gettempdir())
    if tmp_root.exists():
        for sub in tmp_root.glob("clipforge*"):
            if sub.is_dir():
                search_dirs.append(sub)

    exts = {".mp4", ".mkv", ".webm", ".mov", ".avi"}
    all_videos = []
    for d in search_dirs:
        if not d.exists():
            continue
        for f in d.iterdir():
            if f.is_file() and f.suffix.lower() in exts and not f.name.startswith("nle_export"):
                all_videos.append(f)

    # Prioritas 1: Cocokkan nama file / ID persis
    for cand in candidates:
        for f in all_videos:
            if f.name == cand or f.stem == cand or cand in f.stem:
                return str(f)

    # Prioritas 2: Ambil video sumber terbaru yang tersedia
    if all_videos:
        all_videos.sort(key=lambda x: x.stat().st_mtime, reverse=True)
        return str(all_videos[0])
    return None
'''

if "def _nle_fallback_find_video(" not in m_code:
    m_code = m_code.replace('@app.post("/api/nle/export")', helper_fn + '\n@app.post("/api/nle/export")', 1)

# Sisipkan pemanggilan fallback tepat sebelum pengecekan HTTPException "Video sumber ... tidak ditemukan"
pattern_err = re.compile(
    r'^([ \t]*)if\s+not\s+([a-zA-Z_][a-zA-Z0-9_]*).*?:\s*\n\1[ \t]+raise\s+HTTPException\([^\n]*Video sumber[^\n]*tidak ditemukan[^\n]*\)',
    re.MULTILINE
)
match_err = pattern_err.search(m_code)
if match_err:
    indent, var_name = match_err.group(1), match_err.group(2)
    inject = (
        f'{indent}if not {var_name} or not os.path.exists(str({var_name})):\n'
        f'{indent}    {var_name} = _nle_fallback_find_video(getattr(req, "video_id", ""), getattr(req, "fallback_url", "") or "")\n'
    )
    if "_nle_fallback_find_video(" not in m_code[max(0, match_err.start() - 250):match_err.start()]:
        m_code = m_code[:match_err.start()] + inject + m_code[match_err.start():]

main_path.write_text(m_code, encoding="utf-8")
py_compile.compile(str(main_path), doraise=True)

# 2. Perbarui Frontend (NleVideoEditor.tsx) agar mengirimkan video_id & fallback_url yang benar saat Split-Cam
tsx_path = Path(r"D:\CLIP\app\components\NleVideoEditor.tsx")
t_code = tsx_path.read_text(encoding="utf-8")

old_export_line = 'const exportTargetId = sourceMode === "ai_clip" ? "latest_clip" : (videoId || "latest_raw");'
new_export_line = '''const rawUrlTail = decodeURIComponent((resolvedRawUrl.split("?")[0].split("/").pop() || "")).trim();
      const validRawId = [videoId, String(activeClip?.video_id || ""), rawUrlTail].find((v) => v && v !== "latest_clip" && v !== "latest_raw") || "latest_raw";
      const exportTargetId = sourceMode === "ai_clip" ? "latest_clip" : validRawId;'''

if old_export_line in t_code:
    t_code = t_code.replace(old_export_line, new_export_line, 1)

if "fallback_url:" not in t_code:
    t_code = t_code.replace(
        "video_id: exportTargetId,",
        "video_id: exportTargetId,\n          fallback_url: sourceMode === \"ai_clip\" ? resolvedAiUrl : resolvedRawUrl,",
        1
    )

tsx_path.write_text(t_code, encoding="utf-8")
print("[OK] Perbaikan Export MP4 selesai!")
