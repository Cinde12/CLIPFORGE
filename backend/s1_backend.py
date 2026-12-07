import py_compile, re
from pathlib import Path

main_path = Path(r"D:\CLIP\backend\app\main.py")
code = main_path.read_text(encoding="utf-8")

code = re.sub(
    r'[ \t]*for tx in getattr\(req, "texts", \[\]\) or \[\]:[\s\S]*?(?=[ \t]*for sub in req\.subtitles:)',
    "",
    code,
)

if "texts: List[Dict[str, Any]]" not in code:
    code = code.replace(
        "subtitles: List[Dict[str, Any]] = []",
        "subtitles: List[Dict[str, Any]] = []\n    texts: List[Dict[str, Any]] = []\n    stickers: List[Dict[str, Any]] = []",
        1,
    )

m = re.search(r"^([ \t]*)for sub in req\.subtitles:", code, flags=re.MULTILINE)
if not m:
    raise RuntimeError("Baris 'for sub in req.subtitles:' tidak ditemukan.")

ind = m.group(1)
before_lines = [ln for ln in code[:m.start()].splitlines() if ln.strip()]
prev_line = before_lines[-1] if before_lines else ""
if prev_line.rstrip().endswith(":"):
    p_ind = re.match(r"^([ \t]*)", prev_line).group(1)
    if len(ind) <= len(p_ind):
        ind = p_ind + "    "
ind2 = ind + "    "

lines = [
    f'{ind}for tx in getattr(req, "texts", []) or []:',
    f'{ind2}t_txt = str(tx.get("text", "")).strip()',
    f'{ind2}if not t_txt: continue',
    f'{ind2}ts, te = _nle_ass_ts(float(tx.get("start", 0))), _nle_ass_ts(float(tx.get("end", 5)))',
    f'{ind2}px = int(max(60, min(1020, float(tx.get("x", 50)) / 100.0 * 1080)))',
    f'{ind2}py = int(max(80, min(1840, float(tx.get("y", 25)) / 100.0 * 1920)))',
    f'{ind2}fs = int(tx.get("fontSize", 46))',
    f'{ind2}esc = t_txt.replace("\\\\", "\\\\\\\\").replace("{{", "\\\\{{").replace("}}", "\\\\}}")',
    f'{ind2}ass_lines.append(f"Dialogue: 2,{{ts}},{{te}},Default,,0,0,0,,{{{{\\\\an5\\\\pos({{px}},{{py}})\\\\fs{{fs}}\\\\b1\\\\c&H00FFFFFF&\\\\3c&H00000000&\\\\bord4}}}}{{esc}}")',
    f'{ind}for st in getattr(req, "stickers", []) or []:',
    f'{ind2}s_txt = str(st.get("label", "")).strip()',
    f'{ind2}if not s_txt: continue',
    f'{ind2}ts, te = _nle_ass_ts(float(st.get("start", 0))), _nle_ass_ts(float(st.get("end", 4)))',
    f'{ind2}px = int(max(80, min(1000, float(st.get("x", 50)) / 100.0 * 1080)))',
    f'{ind2}py = int(max(100, min(1820, float(st.get("y", 55)) / 100.0 * 1920)))',
    f'{ind2}esc = s_txt.replace("\\\\", "\\\\\\\\").replace("{{", "\\\\{{").replace("}}", "\\\\}}")',
    f'{ind2}ass_lines.append(f"Dialogue: 3,{{ts}},{{te}},Default,,0,0,0,,{{{{\\\\an5\\\\pos({{px}},{{py}})\\\\fs52\\\\b1\\\\c&H0000E5FF&\\\\3c&H00111111&\\\\bord5}}}}{{esc}}")',
    f'{ind}for sub in req.subtitles:',
]

code = code[:m.start()] + "\n".join(lines) + code[m.end():]
main_path.write_text(code, encoding="utf-8")
py_compile.compile(str(main_path), doraise=True)
print("[OK 1/4] Backend berhasil dikompilasi!")
