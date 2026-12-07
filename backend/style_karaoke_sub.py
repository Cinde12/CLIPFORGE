import py_compile, re
from pathlib import Path

# 1. Pastikan gaya subtitle karaoke & banner hook di NleVideoEditor.tsx sudah terpasang
tsx_path = Path(r"D:\CLIP\app\components\NleVideoEditor.tsx")
code = tsx_path.read_text(encoding="utf-8")

code = re.sub(r"const \[subY, setSubY\] = useState<number>\(\d+\);", "const [subY, setSubY] = useState<number>(32);", code, count=1)

old_sub_set = "    setSubtitles(mapped);"
new_sub_set = """    const chunked: SubItem[] = [];
    mapped.forEach((item, idx) => {
      const words = item.text.split(/\\s+/).filter(Boolean);
      if (words.length <= 3) {
        chunked.push(item);
      } else {
        const totalDur = Math.max(0.3, item.end - item.start);
        const step = 3;
        const numChunks = Math.ceil(words.length / step);
        const chunkDur = totalDur / numChunks;
        for (let c = 0; c < numChunks; c++) {
          chunked.push({
            id: `sub-${idx}-${c}`,
            start: Number((item.start + c * chunkDur).toFixed(2)),
            end: Number((item.start + (c + 1) * chunkDur).toFixed(2)),
            text: words.slice(c * step, (c + 1) * step).join(" "),
          });
        }
      }
    });
    setSubtitles(chunked);"""
code = code.replace(old_sub_set, new_sub_set, 1)

old_overlay = re.search(r"\{activeSubtitle && \([\s\S]*?\n\s*\)\}", code)
new_overlay = """{activeSubtitle && (() => {
                const words = activeSubtitle.text.split(/\\s+/).filter(Boolean);
                const dur = Math.max(0.05, activeSubtitle.end - activeSubtitle.start);
                const progress = Math.max(0, Math.min(0.999, (playhead - activeSubtitle.start) / dur));
                const activeIdx = Math.floor(progress * words.length);
                return (
                  <div
                    style={{ top: `${subY}%` }}
                    className="pointer-events-none absolute left-1/2 z-20 w-[94%] -translate-x-1/2 -translate-y-1/2 text-center leading-tight"
                  >
                    <span
                      style={{
                        fontFamily: "'Montserrat', 'Arial Black', Impact, sans-serif",
                        WebkitTextStroke: "3.5px #000000",
                        paintOrder: "stroke fill",
                        textShadow: "0 2px 4px rgba(0,0,0,0.95), 0 0 2px #000",
                      }}
                      className="inline-flex flex-wrap items-center justify-center gap-x-1.5 text-[15px] font-black uppercase tracking-tight"
                    >
                      {words.map((w, wi) => (
                        <span key={wi} style={{ color: wi === activeIdx ? "#00E5FF" : "#FFFFFF" }}>
                          {w}
                        </span>
                      ))}
                    </span>
                  </div>
                );
              })()}"""
if old_overlay:
    code = code[:old_overlay.start()] + new_overlay + code[old_overlay.end():]

code = re.sub(
    r"\{hookText && \([\s\S]*?\n\s*\)\}",
    """{hookText && (
                <div
                  style={{ top: sourceMode === "raw_split" ? (camPosition === "top" ? "35%" : "65%") : "35%" }}
                  className="pointer-events-none absolute left-0 z-20 w-full -translate-y-1/2 bg-black/95 px-2 py-1 text-center text-[10px] font-black uppercase tracking-wide text-amber-400 shadow"
                >
                  {hookText}
                </div>
              )}""",
    code,
    count=1,
)

tsx_path.write_text(code, encoding="utf-8")

# 2. Perbarui render ASS subtitle di backend main.py agar Export MP4 memakai gaya karaoke cyan-putih yang sama
main_path = Path(r"D:\CLIP\backend\app\main.py")
m_code = main_path.read_text(encoding="utf-8")

sub_loop_match = re.search(
    r"^([ \t]*)for sub in [^\n]*subtitles[^\n]*:[\s\S]*?(?=\n[ \t]*ass_path|\n[ \t]*with open)",
    m_code,
    flags=re.MULTILINE,
)
if sub_loop_match:
    ind = sub_loop_match.group(1)
    ind2 = ind + "    "
    ind3 = ind2 + "    "
    karaoke_block = "\n".join([
        f"{ind}for sub in (req.subtitles or []):",
        f'{ind2}raw_txt = str(sub.get("text", "")).strip().upper()',
        f"{ind2}if not raw_txt:",
        f"{ind3}continue",
        f'{ind2}s_start = float(sub.get("start", 0.0))',
        f'{ind2}s_end = max(s_start + 0.15, float(sub.get("end", s_start + 1.0)))',
        f"{ind2}py = int(max(120, min(1800, float(getattr(req, 'sub_y', 32)) / 100.0 * 1920)))",
        f"{ind2}words = [w for w in raw_txt.split() if w]",
        f"{ind2}w_dur = (s_end - s_start) / max(1, len(words))",
        f"{ind2}for wi in range(len(words)):",
        f"{ind3}ws = _nle_ass_ts(s_start + wi * w_dur)",
        f"{ind3}we = _nle_ass_ts(s_start + (wi + 1) * w_dur)",
        f"{ind3}parts = []",
        f"{ind3}for idx_w, w in enumerate(words):",
        f'{ind3}    ew = w.replace("\\\\", "\\\\\\\\").replace("{{", "\\\\{{").replace("}}", "\\\\}}")',
        f'{ind3}    col = "\\\\c&H00FFE500&" if idx_w == wi else "\\\\c&H00FFFFFF&"',
        f'{ind3}    parts.append(f"{{{{{{col}}}}}}{{ew}}")',
        f'{ind3}line_txt = " ".join(parts)',
        f'{ind3}ass_lines.append(f"Dialogue: 1,{{ws}},{{we}},Default,,0,0,0,,{{{{\\\\an5\\\\pos(540,{{py}})\\\\fs60\\\\b1\\\\bord6\\\\shad2\\\\3c&H00000000&\\\\4c&H80000000&}}}}{{line_txt}}")',
    ])
    m_code = m_code[:sub_loop_match.start()] + karaoke_block + m_code[sub_loop_match.end():]
    main_path.write_text(m_code, encoding="utf-8")

py_compile.compile(str(main_path), doraise=True)
print("[OK] Subtitle karaoke putih-cyan tanpa kotak & outline hitam diterapkan ke Player + Export MP4!")
