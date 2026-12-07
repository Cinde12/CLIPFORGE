import re
from pathlib import Path

tsx_path = Path(r"D:\CLIP\app\components\NleVideoEditor.tsx")
code = tsx_path.read_text(encoding="utf-8")

fn_match = re.search(r"export\s+default\s+function\s+NleVideoEditor\s*\([\s\S]*?\)\s*\{", code)
if not fn_match:
    raise RuntimeError("Deklarasi NleVideoEditor tidak ditemukan.")

insert_pos = fn_match.end()
head = code[:insert_pos]
body = code[insert_pos:]

normalizer = '''
  const normalizedInitialSubs = (() => {
    let src: any = initialSubtitles;
    if (typeof src === "string") {
      try { src = JSON.parse(src); } catch { src = []; }
    }
    const raw: any = Array.isArray(src)
      ? src
      : src?.segments ||
        src?.items ||
        src?.chunks ||
        src?.words ||
        (clips?.[selectedClipIndex] as any)?.segments ||
        (clips?.[selectedClipIndex] as any)?.subtitles ||
        [];
    if (!Array.isArray(raw)) return [];
    return raw
      .map((s: any) => ({
        start: Number(s?.start ?? s?.start_time ?? s?.from ?? 0),
        end: Number(s?.end ?? s?.end_time ?? s?.to ?? 0),
        text: String(s?.text ?? s?.content ?? s?.word ?? s?.caption ?? "").trim(),
      }))
      .filter((s: any) => s.text.length > 0 && s.end > s.start);
  })();
'''

body = re.sub(r"\binitialSubtitles\b", "normalizedInitialSubs", body)
tsx_path.write_text(head + normalizer + body, encoding="utf-8")
print("[OK] Normalisasi initialSubtitles berhasil diterapkan di NleVideoEditor.tsx!")
