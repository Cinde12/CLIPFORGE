import py_compile, re, tempfile
from pathlib import Path

# 1. Perbarui backend main.py agar melayani hasil klip AI & mendukung edit lanjutan
main_path = Path(r"D:\CLIP\backend\app\main.py")
m_code = main_path.read_text(encoding="utf-8")

if "import tempfile" not in m_code:
    m_code = "import tempfile\n" + m_code

finder_fn = '''def _nle_find_source_video(video_id: str) -> str:
    roots = [
        Path(__file__).resolve().parents[1],
        Path(__file__).resolve().parents[2],
        Path(tempfile.gettempdir()),
    ]
    skip_dirs = {"node_modules", ".next", ".venv", "venv", ".git", "__pycache__"}
    clean_id = Path(str(video_id or "")).stem
    exts = (".mp4", ".mkv", ".webm", ".mov", ".avi")
    raw_cands, export_cands = [], []
    for r in roots:
        if not r.exists():
            continue
        for f in r.rglob("*"):
            if any(part.lower() in skip_dirs for part in f.parts):
                continue
            if not f.is_file() or f.suffix.lower() not in exts or f.name.startswith("nle_export_"):
                continue
            is_exp = ("exports" in [p.lower() for p in f.parts]) or f.name.startswith("clipforge-")
            if clean_id and clean_id not in ("latest", "latest_clip", "latest_raw") and (clean_id in f.stem or f.stem in clean_id):
                return str(f)
            (export_cands if is_exp else raw_cands).append(f)
    export_cands.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    raw_cands.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    if clean_id == "latest_clip" and export_cands:
        return str(export_cands[0])
    if clean_id == "latest_raw" and raw_cands:
        return str(raw_cands[0])
    if export_cands:
        return str(export_cands[0])
    if raw_cands:
        return str(raw_cands[0])
    raise FileNotFoundError(f"Video tidak ditemukan: {video_id}")
'''

m_code = re.sub(
    r"def _nle_find_source_video\(video_id: str\) -> str:[\s\S]*?(?=\ndef |\n@app\.)",
    finder_fn + "\n\n",
    m_code,
    count=1,
)

if "/api/nle/latest-clip" not in m_code:
    m_code += '''
@app.get("/api/nle/latest-clip")
def nle_latest_clip():
    try:
        p = Path(_nle_find_source_video("latest_clip"))
        return {"url": f"/api/nle/source-video/{p.stem}", "filename": p.name, "is_clip": True}
    except Exception:
        return {"url": "", "filename": "", "is_clip": False}
'''

main_path.write_text(m_code, encoding="utf-8")
py_compile.compile(str(main_path), doraise=True)

# 2. Periksa struktur exportState di page.tsx.bak & sambungkan ke NleVideoEditor di page.tsx
bak_path = Path(r"D:\CLIP\app\page.tsx.bak")
bak_txt = bak_path.read_text(encoding="utf-8") if bak_path.exists() else ""
exp_keys = sorted(set(re.findall(r"\bexportState\??\.([a-zA-Z0-9_]+)", bak_txt)))

page_path = Path(r"D:\CLIP\app\page.tsx")
p_code = page_path.read_text(encoding="utf-8")

ai_clip_expr = (
    "((exportState as any)?.url || (exportState as any)?.videoUrl || "
    "(exportState as any)?.downloadUrl || (exportState as any)?.download_url || "
    "(clips[selected] as any)?.videoUrl || (clips[selected] as any)?.url || "
    "(clips[selected] as any)?.download_url || '')"
)
raw_vid_expr = (
    "((typeof backendVideoUrl === 'string' && backendVideoUrl) ? backendVideoUrl : "
    "(typeof fileUrl === 'string' ? fileUrl : ''))"
)

nle_tag = f"""<NleVideoEditor
  apiBase={{API_BASE}}
  videoId={{typeof meta === 'string' ? meta : ((meta as any)?.video_id || (meta as any)?.id || (clips[selected] as any)?.video_id || 'latest_clip')}}
  aiClipUrl={{{ai_clip_expr}}}
  fallbackVideoUrl={{{raw_vid_expr}}}
  clips={{clips}}
  selectedClipIndex={{selected}}
  onSelectClipIndex={{setSelected}}
  initialSubtitles={{(Array.isArray(segmentsData) && segmentsData.length > 0) ? segmentsData : transcript}}
  onBack={{() => setPage(clips.length > 0 ? 'Dashboard' : 'New project')}}
  onNewProject={{() => setPage('New project')}}
/>"""

p_code = re.sub(r"<NleVideoEditor[\s\S]*?/>", nle_tag, p_code, count=1)
page_path.write_text(p_code, encoding="utf-8")

print("[OK 1/3] Backend & page.tsx terhubung ke hasil klip AI!")
print("         exportState keys terdeteksi:", exp_keys)
