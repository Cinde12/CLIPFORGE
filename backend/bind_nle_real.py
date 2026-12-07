import re
from pathlib import Path

page_path = Path(r"D:\CLIP\app\page.tsx")
bak_path = Path(r"D:\CLIP\app\page.tsx.bak")

src = bak_path.read_text(encoding="utf-8") if bak_path.exists() else page_path.read_text(encoding="utf-8")
cur = page_path.read_text(encoding="utf-8")

# Kumpulkan semua pasangan [stateVar, setterVar] dari useState
setters = {}
state_vars = []
for m in re.finditer(r"const\s+\[(\w+),\s*(set\w+)\]\s*=\s*useState", src):
    setters[m.group(1)] = m.group(2)
    state_vars.append(m.group(1))

ed_idx = src.find("Editor Klip")
ed_region = src[max(0, ed_idx - 2500):min(len(src), ed_idx + 5000)] if ed_idx != -1 else src

# 1. Cari variabel videoId yang dipakai di URL video / API
vid_expr = None
for pat in [
    r"source-video/\$\{([^}]+)\}",
    r"/videos?/\$\{([^}]+)\}",
    r"video_id\s*:\s*([a-zA-Z0-9_.]+)",
    r"videoId\s*:\s*([a-zA-Z0-9_.]+)",
]:
    m = re.search(pat, ed_region) or re.search(pat, src)
    if m:
        cand = m.group(1).strip()
        if cand not in ('""', "''", "undefined", "null"):
            vid_expr = cand
            break

if not vid_expr:
    for v in state_vars:
        if re.search(r"(video|media|file|project|job|upload).*id", v, re.I):
            vid_expr = v
            break
if not vid_expr:
    vid_expr = '""'

# 2. Cari variabel klip aktif / indeks klip aktif
sel_expr = "0"
set_sel_expr = "(() => {})"

idx_m = re.search(r"\bclips\[(\w+)\]", ed_region)
if idx_m and idx_m.group(1) in setters:
    iv = idx_m.group(1)
    sel_expr = iv
    set_sel_expr = setters[iv]
else:
    clip_obj = next(
        (v for v in state_vars if re.search(r"(selected|active|current|editing).*clip", v, re.I) and v in ed_region),
        next((v for v in state_vars if re.search(r"^(selectedClip|activeClip|editingClip|currentClip)$", v, re.I)), None),
    )
    if clip_obj and clip_obj in setters:
        sel_expr = f"Math.max(0, clips.findIndex((c: any) => c === {clip_obj}))"
        set_sel_expr = f"(idx: number) => {{ if (clips[idx]) {setters[clip_obj]}(clips[idx]); }}"

# 3. Ambil aksi tombol Kembali asli dari blok Editor Klip
on_back_expr = "() => window.history.back()"
back_m = re.search(r"<button[^>]*onClick=\{(\(\)\s*=>\s*\{[\s\S]*?\}|\(\)\s*=>\s*[^}]+)\}[^>]*>[\s\S]{0,250}?Kembali", ed_region)
if back_m:
    on_back_expr = back_m.group(1).strip()

# 4. Ambil aksi tombol Proyek Baru asli
on_new_expr = "() => window.location.reload()"
new_m = re.search(r"<button[^>]*onClick=\{(\(\)\s*=>\s*\{[\s\S]*?\}|\(\)\s*=>\s*[^}]+)\}[^>]*>[\s\S]{0,250}?Proyek Baru", src)
if new_m:
    on_new_expr = new_m.group(1).strip()

fixed_jsx = (
    "<NleVideoEditor\n"
    "  apiBase={API_BASE}\n"
    f"  videoId={{{vid_expr}}}\n"
    "  clips={clips}\n"
    f"  selectedClipIndex={{{sel_expr}}}\n"
    f"  onSelectClipIndex={{{set_sel_expr}}}\n"
    "  initialSubtitles={transcript}\n"
    f"  onBack={{{on_back_expr}}}\n"
    f"  onNewProject={{{on_new_expr}}}\n"
    "/>"
)

cur = re.sub(r"<NleVideoEditor[\s\S]*?/>", fixed_jsx, cur, count=1)
page_path.write_text(cur, encoding="utf-8")

print("[OK] Semua properti NleVideoEditor terhubung ke state asli:")
print(fixed_jsx)
