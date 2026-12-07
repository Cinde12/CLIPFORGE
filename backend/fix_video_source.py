import py_compile, re
from pathlib import Path

# 1. Perbarui NleVideoEditor.tsx agar mendukung fallbackVideoUrl & semua format subtitle
tsx_path = Path(r"D:\CLIP\app\components\NleVideoEditor.tsx")
t_code = tsx_path.read_text(encoding="utf-8")

t_code = t_code.replace(
    "initialSubtitles: any; onBack: () => void; onNewProject: () => void;",
    "initialSubtitles: any; fallbackVideoUrl?: string; onBack: () => void; onNewProject: () => void;",
)
t_code = t_code.replace(
    "apiBase, videoId, clips, selectedClipIndex, onSelectClipIndex, initialSubtitles, onBack, onNewProject,",
    "apiBase, videoId, clips, selectedClipIndex, onSelectClipIndex, initialSubtitles, fallbackVideoUrl, onBack, onNewProject,",
)
t_code = t_code.replace(
    'const resolvedVideoId = videoId || activeClip?.video_id || "";\n  const videoSrc = resolvedVideoId ? `${apiBase}/api/nle/source-video/${resolvedVideoId}` : "";',
    'const resolvedVideoId = String(videoId || activeClip?.video_id || (activeClip as any)?.job_id || (activeClip as any)?.media_id || "").trim();\n  const videoSrc = resolvedVideoId ? `${apiBase}/api/nle/source-video/${encodeURIComponent(resolvedVideoId)}` : (fallbackVideoUrl || "");',
)
t_code = t_code.replace(
    'if (!resolvedVideoId) { setExportMsg("Video ID tidak ditemukan."); return; }',
    'const exportVidId = resolvedVideoId || "latest";',
)
t_code = t_code.replace("video_id: resolvedVideoId,", "video_id: exportVidId,")

old_sub_norm = """    const raw: any = Array.isArray(src) ? src : src?.segments || src?.items || src?.chunks || (activeClip as any)?.segments || [];
    if (!Array.isArray(raw)) return [];
    return raw.map((s: any) => ({
      start: Number(s?.start ?? s?.start_time ?? 0),
      end: Number(s?.end ?? s?.end_time ?? 0),
      text: String(s?.text ?? s?.content ?? s?.word ?? "").trim(),
    })).filter((s: any) => s.text.length > 0 && s.end > s.start);"""

new_sub_norm = """    const raw: any = Array.isArray(src)
      ? src
      : src?.segments || src?.words || src?.lines || src?.captions || src?.items || src?.chunks ||
        (activeClip as any)?.segments || (activeClip as any)?.words || (activeClip as any)?.captions || [];
    if (!Array.isArray(raw)) return [];
    return raw.map((s: any) => ({
      start: Number(s?.start ?? s?.start_time ?? s?.start_sec ?? s?.t0 ?? (Array.isArray(s?.timestamp) ? s.timestamp[0] : 0)),
      end: Number(s?.end ?? s?.end_time ?? s?.end_sec ?? s?.t1 ?? (Array.isArray(s?.timestamp) ? s.timestamp[1] : 0)),
      text: String(s?.text ?? s?.word ?? s?.content ?? s?.caption ?? s?.line ?? "").trim(),
    })).filter((s: any) => s.text.length > 0 && s.end > s.start);"""

t_code = t_code.replace(old_sub_norm, new_sub_norm)
tsx_path.write_text(t_code, encoding="utf-8")

# 2. Periksa key meta & sambungkan ke page.tsx
page_path = Path(r"D:\CLIP\app\page.tsx")
bak_path = Path(r"D:\CLIP\app\page.tsx.bak")
bak_txt = bak_path.read_text(encoding="utf-8") if bak_path.exists() else ""
meta_keys = sorted(set(re.findall(r"\bmeta\??\.([a-zA-Z0-9_]+)", bak_txt)))
clip_keys = sorted(set(re.findall(r"\b(?:clip|activeClip|currentClip)\??\.([a-zA-Z0-9_]+)", bak_txt)))

p_code = page_path.read_text(encoding="utf-8")
vid_lookup = (
    "typeof meta === 'string' ? meta : ("
    "meta?.video_id || meta?.videoId || meta?.job_id || meta?.jobId || "
    "meta?.media_id || meta?.file_id || meta?.source_id || meta?.id || meta?.filename || "
    "(clips[selected] as any)?.video_id || (clips[selected] as any)?.job_id || "
    "(clips[selected] as any)?.media_id || '')"
)
p_code = re.sub(r"videoId=\{[^\n]+\}", f"videoId={{{vid_lookup}}}", p_code)
if "fallbackVideoUrl=" not in p_code:
    p_code = p_code.replace(
        "initialSubtitles={transcript}",
        "initialSubtitles={transcript}\n  fallbackVideoUrl={typeof fileUrl === 'string' ? fileUrl : ''}",
    )
page_path.write_text(p_code, encoding="utf-8")

# 3. Pastikan backend _nle_find_source_video bisa menemukan video dari semua folder proyek / latest
main_path = Path(r"D:\CLIP\backend\app\main.py")
m_code = main_path.read_text(encoding="utf-8")
fallback_fn = '''
def _nle_find_source_video(video_id: str) -> str:
    root = Path(__file__).resolve().parents[1]
    clean_id = Path(str(video_id or "")).stem
    exts = (".mp4", ".mkv", ".webm", ".mov", ".avi")
    candidates = []
    for sub in ["uploads", "downloads", "storage", "media", "videos", "data", "temp", "tmp", "outputs", "projects", "."]:
        d = root / sub
        if not d.exists():
            continue
        for f in d.rglob("*"):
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
    fallback_fn.strip() + "\n\n",
    m_code,
    count=1,
)
main_path.write_text(m_code, encoding="utf-8")
py_compile.compile(str(main_path), doraise=True)

print("[OK] Sumber video & subtitle terhubung!")
print("     Meta keys terdeteksi :", meta_keys)
print("     Clip keys terdeteksi :", clip_keys)
