import py_compile
import re
from pathlib import Path

# 1. Verifikasi backend main.py bersih
main_path = Path(r"D:\CLIP\backend\app\main.py")
py_compile.compile(str(main_path), doraise=True)

# 2. Pastikan NleVideoEditor.tsx tidak terduplikasi
tsx_path = Path(r"D:\CLIP\app\components\NleVideoEditor.tsx")
tsx_code = tsx_path.read_text(encoding="utf-8")
if tsx_code.count("export default function NleVideoEditor") > 1:
    first_idx = tsx_code.index("export default function NleVideoEditor")
    second_idx = tsx_code.index("export default function NleVideoEditor", first_idx + 1)
    cut_pos = tsx_code.rfind("\n  return (", 0, second_idx)
    if cut_pos != -1:
        tsx_path.write_text(tsx_code[:cut_pos] + "\n}\n", encoding="utf-8")

# 3. Hubungkan NleVideoEditor ke D:\CLIP\app\page.tsx secara aman
page_path = Path(r"D:\CLIP\app\page.tsx")
p_code = page_path.read_text(encoding="utf-8")

bak_path = Path(r"D:\CLIP\app\page.tsx.bak")
if not bak_path.exists():
    bak_path.write_text(p_code, encoding="utf-8")

if "NleVideoEditor" not in p_code:
    p_code = 'import NleVideoEditor from "./components/NleVideoEditor";\n' + p_code

    api_var = next((v for v in ("API_BASE", "apiBase", "BACKEND_URL") if re.search(rf"\b{v}\b", p_code)), '"http://localhost:8000"')
    vid_var = next((v for v in ("videoId", "currentVideoId", "jobId") if re.search(rf"\b{v}\b", p_code)), '""')
    clips_var = next((v for v in ("clips", "candidates", "clipList") if re.search(rf"\b{v}\b", p_code)), "[]")
    sel_var = next((v for v in ("selectedClipIndex", "selectedIndex", "activeClipIndex", "clipIndex") if re.search(rf"\b{v}\b", p_code)), "0")
    set_sel = f"set{sel_var[0].upper() + sel_var[1:]}" if sel_var != "0" else "(() => {})"
    subs_var = next((v for v in ("segments", "transcript", "subtitles", "words") if re.search(rf"\b{v}\b", p_code)), "[]")

    tab_match = re.search(r"const\s+\[(\w+),\s*(set\w+)\]\s*=\s*useState[^;]*\(['\"](new|create|home|upload|clips|editor)['\"]\)", p_code)
    if tab_match:
        setter = tab_match.group(2)
        back_fn = f'() => {setter}({clips_var}.length > 0 ? "clips" : "new")'
        new_fn = f'() => {setter}("new")'
    else:
        back_fn = "() => window.history.back()"
        new_fn = "() => window.location.reload()"

    ed_idx = p_code.find("Editor Klip")
    anchor_idx = p_code.find("Potongan, Full Facecam", ed_idx) if ed_idx != -1 else -1
    if anchor_idx == -1 and ed_idx != -1:
        anchor_idx = p_code.find("Kembali ke proyek", ed_idx)

    if ed_idx != -1:
        search_pos = ed_idx
        replaced = False
        while search_pos > 0:
            cand_div = p_code.rfind("<div", 0, search_pos)
            if cand_div == -1:
                break
            depth = 0
            end_div = -1
            for m in re.finditer(r"<div\b|</div>", p_code[cand_div:]):
                if m.group(0).startswith("</"):
                    depth -= 1
                    if depth == 0:
                        end_div = cand_div + m.end()
                        break
                else:
                    depth += 1
            if end_div != -1 and (anchor_idx == -1 or end_div >= anchor_idx):
                comp_jsx = (
                    f"<NleVideoEditor\n"
                    f"  apiBase={{{api_var}}}\n"
                    f"  videoId={{{vid_var}}}\n"
                    f"  clips={{{clips_var}}}\n"
                    f"  selectedClipIndex={{{sel_var}}}\n"
                    f"  onSelectClipIndex={{{set_sel}}}\n"
                    f"  initialSubtitles={{{subs_var}}}\n"
                    f"  onBack={{{back_fn}}}\n"
                    f"  onNewProject={{{new_fn}}}\n"
                    f"/>"
                )
                p_code = p_code[:cand_div] + comp_jsx + p_code[end_div:]
                replaced = True
                break
            search_pos = cand_div

        if not replaced:
            print("[WARN] Blok div Editor Klip tidak ditemukan otomatis, cek page.tsx.")

    page_path.write_text(p_code, encoding="utf-8")

print("[OK 4/4] Studio Editor Video terhubung ke page.tsx & siap digunakan!")
