import py_compile
import re
from pathlib import Path

svc_path = Path(r"D:\CLIP\backend\app\services.py")
code = svc_path.read_text(encoding="utf-8")

# 1. Turunkan ambang VAD & no_speech_threshold agar ucapan di atas SFX game (awal & akhir klip) tetap tertangkap
if "vad_parameters=" in code:
    code = re.sub(
        r"vad_parameters\s*=\s*\{[^}]*\}",
        'vad_parameters={"threshold": 0.20, "min_speech_duration_ms": 80, "min_silence_duration_ms": 350, "speech_pad_ms": 350}',
        code,
    )
elif "vad_filter=True" in code:
    code = code.replace(
        "vad_filter=True",
        'vad_filter=True, vad_parameters={"threshold": 0.20, "min_speech_duration_ms": 80, "min_silence_duration_ms": 350, "speech_pad_ms": 350}',
    )

if "no_speech_threshold=" in code:
    code = re.sub(r"no_speech_threshold\s*=\s*[0-9.]+", "no_speech_threshold=0.92", code)
elif "word_timestamps=True" in code:
    code = code.replace(
        "word_timestamps=True",
        "word_timestamps=True, no_speech_threshold=0.92, log_prob_threshold=-1.5, compression_ratio_threshold=2.8",
    )

# 2. Tambahkan filter penguat vokal (highpass + lowpass + dynaudnorm) saat ekstraksi WAV untuk Whisper
if '"-ar", "16000"' in code and "dynaudnorm" not in code:
    code = code.replace(
        '"-ar", "16000"',
        '"-ar", "16000", "-af", "highpass=f=85,lowpass=f=7800,dynaudnorm=f=150:g=15"',
    )

# 3. Longgarkan filter batas waktu kata agar kalimat di detik 00:00 dan detik akhir tidak terbuang
code = re.sub(
    r"w\[(['\"])start\1\]\s*>=\s*start\s+and\s+w\[(['\"])end\2\]\s*<=\s*end",
    r"w[\1end\1] > start + 0.02 and w[\1start\1] < end - 0.02",
    code,
)
code = re.sub(
    r"w\.get\(\s*(['\"])start\1[^)]*\)\s*>=\s*start\s+and\s+w\.get\(\s*(['\"])end\2[^)]*\)\s*<=\s*end",
    r"float(w.get(\1end\1, 0)) > start + 0.02 and float(w.get(\1start\1, 0)) < end - 0.02",
    code,
)

svc_path.write_text(code, encoding="utf-8")

# 4. Longgarkan juga filter irisan kata di frontend page.tsx jika ada
page_path = Path(r"D:\CLIP\app\page.tsx")
if page_path.exists():
    p_code = page_path.read_text(encoding="utf-8")
    p_code = re.sub(
        r"w\.start\s*>=\s*([a-zA-Z0-9_.]+)\s*&&\s*w\.end\s*<=\s*([a-zA-Z0-9_.]+)",
        r"w.end > \1 + 0.02 && w.start < \2 - 0.02",
        p_code,
    )
    page_path.write_text(p_code, encoding="utf-8")

# 5. Verifikasi sintaks backend & tampilkan ringkasan konfigurasi transkrip aktif
py_compile.compile(str(svc_path), doraise=True)
print("[OK] Sintaks services.py bersih & sensitivitas subtitle penuh (00:00 sampai akhir) aktif!")
for idx, line in enumerate(code.splitlines(), 1):
    if any(k in line for k in ("transcribe(", "vad_", "no_speech_threshold", "dynaudnorm")):
        print(f"  Baris {idx}: {line.strip()}")
