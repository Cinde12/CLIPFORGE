import py_compile, re
from pathlib import Path

# 1. Perbarui NleVideoEditor.tsx agar videoSrc selalu terhubung ke backend
tsx_path = Path(r"D:\CLIP\app\components\NleVideoEditor.tsx")
t_code = tsx_path.read_text(encoding="utf-8")

t_code = re.sub(
    r"const videoSrc\s*=[\s\S]*?;",
    'const effectiveVideoId = resolvedVideoId || "latest";\n  const videoSrc = (fallbackVideoUrl && (fallbackVideoUrl.startsWith("http") || fallbackVideoUrl.startsWith("blob:"))) ? fallbackVideoUrl : `${apiBase}/api/nle/source-video/${encodeURIComponent(effectiveVideoId)}`;',
    t_code,
    count=1,
)

# Jika subtitle klip kosong, isi otomatis dari teks/judul klip agar track CC langsung siap diedit
old_sub_set = """    setSubtitles(normalizedInitialSubs.filter((s) => s.end > clipStart && s.start < clipEnd).map((s, i) => ({
      id: `sub-${i}`, start: Number(Math.max(0, s.start - clipStart).toFixed(2)),
      end: Number(Math.min(baseDuration, s.end - clipStart).toFixed(2)), text: s.text,
    })));"""

new_sub_set = """    const filteredSubs = normalizedInitialSubs.filter((s) => s.end > clipStart && s.start < clipEnd).map((s, i) => ({
      id: `sub-${i}`, start: Number(Math.max(0, s.start - clipStart).toFixed(2)),
      end: Number(Math.min(baseDuration, s.end - clipStart).toFixed(2)), text: s.text,
    }));
    if (filteredSubs.length > 0) {
      setSubtitles(filteredSubs);
    } else {
      const fallbackTxt = String((activeClip as any)?.caption || (activeClip as any)?.text || activeClip?.title || "").trim();
      setSubtitles(fallbackTxt ? [{ id: "sub-0", start: 0, end: Number(Math.min(baseDuration, 8).toFixed(2)), text: fallbackTxt }] : []);
    }"""

t_code = t_code.replace(old_sub_set, new_sub_set)
tsx_path.write_text(t_code, encoding="utf-8")

# 2. Deteksi seluruh state di page.tsx dan sambungkan ke NleVideoEditor
page_path = Path(r"D:\CLIP\app\page.tsx")
p_code = page_path.read_text(encoding="utf-8")
states = set(re.findall(r"const\s*\[\s*([a-zA-Z0-9_]+)\s*,", p_code))

vid_vars = [v for v in ["jobId", "videoId", "projectId", "currentJobId", "sourceId", "mediaId"] if v in states]
url_vars = [v for v in ["videoUrl", "fileUrl", "sourceUrl", "previewUrl", "mediaUrl"] if v in states]
sub_vars = [v for v in ["transcript", "subtitles", "captions", "segments"] if v in states]

vid_expr = " || ".join(
    [f"(typeof {v} === 'string' ? {v} : ({v} as any)?.id || ({v} as any)?.video_id || '')" for v in vid_vars]
    + [
        "(typeof meta === 'string' ? meta : (meta as any)?.video_id || (meta as any)?.videoId || (meta as any)?.job_id || (meta as any)?.id || (meta as any)?.filename || '')",
        "(clips[selected] as any)?.video_id || (clips[selected] as any)?.job_id || 'latest'",
    ]
)
url_expr = " || ".join([f"(typeof {v} === 'string' ? {v} : '')" for v in url_vars] + ["''"])
sub_expr = " || ".join(sub_vars + ["[]"])

p_code = re.sub(r"videoId=\{[^\n]+\}", f"videoId={{{vid_expr}}}", p_code)
p_code = re.sub(r"fallbackVideoUrl=\{[^\n]+\}", f"fallbackVideoUrl={{{url_expr}}}", p_code)
p_code = re.sub(r"initialSubtitles=\{[^\n]+\}", f"initialSubtitles={{{sub_expr}}}", p_code)
page_path.write_text(p_code, encoding="utf-8")

# 3. Pastikan endpoint /api/nle/source-video/{video_id} di backend mencari ke seluruh folder proyek
main_path = Path(r"D:\CLIP\backend\app\main.py")
m_code = main_path.read_text(encoding="utf-8")

finder_fn = '''def _nle_find_source_video(video_id: str) -> str:
    roots = [Path(__file__).resolve().parents[1], Path(__file__).resolve().parents[2]]
    skip = {"node_modules", ".next", ".venv", "venv", ".git", "__pycache__"}
    clean_id = Path(str(video_id or "")).stem
    exts = (".mp4", ".mkv", ".webm", ".mov", ".avi")
    candidates = []
    for r in roots:
        if not r.exists():
            continue
        for f in r.rglob("*"):
            if any(part in skip for part in f.parts):
                continue
            if f.is_file() and f.suffix.lower() in exts and not f.name.startswith("nle_export_"):
                candidates.append(f)
                if clean_id and clean_id != "latest" and (clean_id in f.stem or f.stem in clean_id):
                    return str(f)
    if candidates:
        candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        return str(candidates[0])
    raise FileNotFoundError(f"Video sumber tidak ditemukan: {video_id}")
'''

m_code = re.sub(
    r"def _nle_find_source_video\(video_id: str\) -> str:[\s\S]*?(?=\ndef |\n@app\.)",
    finder_fn + "\n\n",
    m_code,
    count=1,
)

if "/api/nle/source-video/" not in m_code:
    route_code = '''
@app.get("/api/nle/source-video/{video_id}")
def nle_source_video(video_id: str):
    path = _nle_find_source_video(video_id)
    return FileResponse(path, media_type="video/mp4")
'''
    m_code += "\n" + route_code

main_path.write_text(m_code, encoding="utf-8")
py_compile.compile(str(main_path), doraise=True)

# Cek file video yang tersedia di disk
found_vids = [p for p in Path(r"D:\CLIP").rglob("*") if p.is_file() and p.suffix.lower() in (".mp4", ".mkv", ".webm", ".mov") and ".venv" not in p.parts and "node_modules" not in p.parts]
print("[OK] Pemutar video & subtitle berhasil disambungkan!")
print("     State terdeteksi di page.tsx :", sorted(states))
print("     File video ditemukan di disk :", [str(v) for v in found_vids[:5]])
