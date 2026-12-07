import re
from pathlib import Path

page_path = Path(r"D:\CLIP\app\page.tsx")
bak_path = Path(r"D:\CLIP\app\page.tsx.bak")

src_text = bak_path.read_text(encoding="utf-8") if bak_path.exists() else page_path.read_text(encoding="utf-8")
cur_text = page_path.read_text(encoding="utf-8")

home_match = re.search(r"export\s+default\s+function\s+Home\s*\([^)]*\)\s*\{", src_text)
home_body = src_text[home_match.start():] if home_match else src_text

states = []
for m in re.finditer(r"const\s+\[(\w+),\s*(set\w+)\]\s*=\s*useState(?:<([^>]+)>)?\(([^)]*)\)", home_body):
    states.append({
        "var": m.group(1),
        "setter": m.group(2),
        "type": m.group(3) or "",
        "init": m.group(4) or "",
    })

ed_idx = src_text.find("Editor Klip")
ed_snippet = src_text[max(0, ed_idx - 600):min(len(src_text), ed_idx + 2500)] if ed_idx != -1 else ""

api_expr = "API_BASE" if re.search(r"\bAPI_BASE\b", src_text) else '"http://localhost:8000"'

vid_candidates = [s["var"] for s in states if re.search(r"(video|media|file|job).*id|^videoId$", s["var"], re.I)]
for s in states:
    if re.search(rf"\b{s['var']}\b", ed_snippet) and re.search(r"video|id", s["var"], re.I):
        vid_candidates.insert(0, s["var"])
vid_expr = vid_candidates[0] if vid_candidates else '""'

clip_candidates = [
    s["var"] for s in states
    if re.search(r"^(clips|clipCandidates|candidates|viralClips|generatedClips)$", s["var"], re.I)
]
for s in states:
    if (
        re.search(rf"\b{s['var']}\b", ed_snippet)
        and re.search(r"clip", s["var"], re.I)
        and "index" not in s["var"].lower()
        and "select" not in s["var"].lower()
    ):
        clip_candidates.insert(0, s["var"])
clips_expr = clip_candidates[0] if clip_candidates else "[]"

idx_candidates = [s for s in states if re.search(r"(selected|active|current).*(clip|index|idx)|^clipIndex$", s["var"], re.I)]
obj_clip_candidates = [s for s in states if re.search(r"^(selectedClip|activeClip|currentClip)$", s["var"], re.I)]

if idx_candidates:
    sel_expr = idx_candidates[0]["var"]
    set_sel_expr = idx_candidates[0]["setter"]
elif obj_clip_candidates and clips_expr != "[]":
    sc = obj_clip_candidates[0]
    sel_expr = f"Math.max(0, {clips_expr}.findIndex((c: any) => c === {sc['var']}))"
    set_sel_expr = f"(idx: number) => {sc['setter']}({clips_expr}[idx] || null)"
else:
    sel_expr = "0"
    set_sel_expr = "(() => {})"

sub_candidates = [
    s["var"] for s in states
    if re.search(r"^(subtitles|transcript|captions|segments|whisperSegments|transcriptSegments)$", s["var"], re.I)
]
sub_expr = sub_candidates[0] if sub_candidates else "[]"

nav_candidates = [
    s for s in states
    if re.search(r"(tab|pane|view|step|stage|screen|mode)", s["var"], re.I)
    and re.search(r"(editor|clip|game|upload|new|result)", s["type"] + " " + s["init"], re.I)
]
if nav_candidates:
    nav = nav_candidates[0]
    vals = re.findall(r"""['"]([a-zA-Z0-9_-]+)['"]""", nav["type"] + " " + nav["init"])
    back_target = next((v for v in vals if v in ("clips", "results", "list", "preview")), vals[0] if vals else "clips")
    new_target = next((v for v in vals if v in ("new", "upload", "input", "home", "start")), vals[0] if vals else "new")
    if clips_expr != "[]":
        on_back_expr = f'() => {nav["setter"]}({clips_expr}.length > 0 ? "{back_target}" : "{new_target}")'
    else:
        on_back_expr = f'() => {nav["setter"]}("{back_target}")'
    on_new_expr = f'() => {nav["setter"]}("{new_target}")'
else:
    on_back_expr = "() => window.history.back()"
    on_new_expr = "() => window.location.reload()"

new_jsx = (
    "<NleVideoEditor\n"
    f"  apiBase={{{api_expr}}}\n"
    f"  videoId={{{vid_expr}}}\n"
    f"  clips={{{clips_expr}}}\n"
    f"  selectedClipIndex={{{sel_expr}}}\n"
    f"  onSelectClipIndex={{{set_sel_expr}}}\n"
    f"  initialSubtitles={{{sub_expr}}}\n"
    f"  onBack={{{on_back_expr}}}\n"
    f"  onNewProject={{{on_new_expr}}}\n"
    "/>"
)

if re.search(r"<NleVideoEditor[\s\S]*?/>", cur_text):
    cur_text = re.sub(r"<NleVideoEditor[\s\S]*?/>", new_jsx, cur_text, count=1)
    page_path.write_text(cur_text, encoding="utf-8")
    print("[OK] Properti NleVideoEditor di page.tsx berhasil diperbaiki:")
    print(new_jsx)
else:
    print("[WARN] Tag <NleVideoEditor /> tidak ditemukan di page.tsx.")
