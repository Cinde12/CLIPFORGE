import os, py_compile, re, subprocess, tempfile, uuid
from pathlib import Path

main_path = Path(r"D:\CLIP\backend\app\main.py")
m_code = main_path.read_text(encoding="utf-8")

# 1. Tambahkan field offset audio pada Pydantic model export jika belum ada
if "orig_audio_start" not in m_code:
    m_code = re.sub(
        r"(images\s*:\s*list\s*=\s*\[\])",
        r"\1\n    orig_audio_start: float = 0.0\n    orig_audio_end: float = 0.0\n    bgm_start: float = 0.0\n    bgm_end: float = 0.0",
        m_code,
        count=1,
    )

# 2. Perbarui _nle_overlay_images agar mendukung scale hingga 200% & mode Fullscreen 9:16 (full_cover)
new_overlay_fn = '''def _nle_overlay_images(video_path: str, images: list) -> None:
    if not images or not os.path.exists(video_path):
        return
    media_dir = Path(tempfile.gettempdir()) / "clipforge_nle_media"
    valid = []
    for item in images:
        iid = Path(str(item.get("image_id", ""))).stem
        matches = list(media_dir.glob(f"{iid}.*")) if iid else []
        if matches and matches[0].exists():
            valid.append((
                str(matches[0]),
                max(0.0, float(item.get("start", 0.0))),
                max(0.2, float(item.get("end", 5.0))),
                max(0.0, min(100.0, float(item.get("x", 50.0)))),
                max(0.0, min(100.0, float(item.get("y", 50.0)))),
                max(5.0, min(200.0, float(item.get("scale", 35.0)))),
                bool(item.get("full_cover", False)),
            ))
    if not valid:
        return
    cmd = ["ffmpeg", "-y", "-i", video_path]
    for img_p, _, _, _, _, _, _ in valid:
        cmd.extend(["-loop", "1", "-i", img_p])
    filters = ["[0:v]format=yuv420p[vbase]"]
    prev_v = "[vbase]"
    for idx, (_, st, en, xp, yp, sc, full_cover) in enumerate(valid):
        img_lbl = f"[ovimg_{idx}]"
        out_lbl = f"[vov_{idx}]"
        if full_cover:
            filters.append(f"[{idx + 1}:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,format=rgba{img_lbl}")
            filters.append(f"{prev_v}{img_lbl}overlay=x=0:y=0:enable='between(t,{st:.2f},{en:.2f})':shortest=1:format=auto{out_lbl}")
        else:
            target_w = max(40, int(round(1080 * (sc / 100.0))))
            if target_w % 2 != 0:
                target_w += 1
            filters.append(f"[{idx + 1}:v]scale={target_w}:-2:flags=lanczos,format=rgba{img_lbl}")
            filters.append(
                f"{prev_v}{img_lbl}overlay=x='main_w*{xp:.2f}/100-overlay_w/2':y='main_h*{yp:.2f}/100-overlay_h/2':enable='between(t,{st:.2f},{en:.2f})':shortest=1:format=auto{out_lbl}"
            )
        prev_v = out_lbl
    tmp_out = f"{video_path}.imgov.mp4"
    cmd.extend([
        "-filter_complex", ";".join(filters),
        "-map", prev_v,
        "-map", "0:a?",
        "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "copy",
        tmp_out,
    ])
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0 and os.path.exists(tmp_out):
        os.replace(tmp_out, video_path)
    elif os.path.exists(tmp_out):
        os.remove(tmp_out)'''

m_code = re.sub(
    r"def _nle_overlay_images\(video_path: str, images: list\) -> None:[\s\S]*?(?=\n@app\.post\(\"/api/nle/upload-image\"\))",
    new_overlay_fn + "\n\n",
    m_code,
    count=1,
)

# 3. Helper untuk menerapkan pergeseran timeline pada V1 (timeline_start) & A1 (orig_audio_start)
timeline_shift_fn = '''
def _nle_apply_track_offsets(video_path: str, segments: list, orig_audio_start: float = 0.0, orig_audio_end: float = 0.0) -> None:
    if not os.path.exists(video_path):
        return
    lead_gap = 0.0
    if segments:
        lead_gap = max(0.0, float(segments[0].get("timeline_start", 0.0)))
    a_start = max(0.0, float(orig_audio_start or 0.0))
    a_end = max(0.0, float(orig_audio_end or 0.0))
    if lead_gap <= 0.05 and a_start <= 0.05 and a_end <= 0.05:
        return
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", video_path],
        capture_output=True, text=True
    )
    has_audio = bool(probe.stdout.strip())
    tmp_out = f"{video_path}.shift.mp4"
    filters = []
    if lead_gap > 0.05:
        filters.append(f"color=c=black:s=1080x1920:r=30:d={lead_gap:.2f}[vgap]")
        filters.append("[0:v]setpts=PTS-STARTPTS[vmain]")
        filters.append("[vgap][vmain]concat=n=2:v=1:a=0[vout]")
        v_map = "[vout]"
    else:
        v_map = "0:v"

    if has_audio:
        a_chain = "[0:a]aresample=44100"
        if a_end > a_start + 0.1:
            a_chain += f",atrim=0:{max(0.1, a_end - a_start):.2f},asetpts=PTS-STARTPTS"
        total_delay_ms = int(round((lead_gap + a_start) * 1000))
        if total_delay_ms > 0:
            a_chain += f",adelay={total_delay_ms}|{total_delay_ms}"
        a_chain += "[aout]"
        filters.append(a_chain)
        a_map = "[aout]"
    else:
        a_map = None

    if not filters:
        return
    cmd = ["ffmpeg", "-y", "-i", video_path, "-filter_complex", ";".join(filters), "-map", v_map]
    if a_map:
        cmd.extend(["-map", a_map, "-c:a", "aac", "-b:a", "192k"])
    cmd.extend(["-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p", tmp_out])
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0 and os.path.exists(tmp_out):
        os.replace(tmp_out, video_path)
    elif os.path.exists(tmp_out):
        os.remove(tmp_out)
'''

if "_nle_apply_track_offsets" not in m_code:
    m_code += "\n" + timeline_shift_fn
    m_code = re.sub(
        r'(\n[ \t]*)(_nle_overlay_images\([^\n]+\))',
        r'\1_nle_apply_track_offsets(str(out_path), req.segments or [], getattr(req, "orig_audio_start", 0.0), getattr(req, "orig_audio_end", 0.0))\1\2',
        m_code,
        count=1,
    )

main_path.write_text(m_code, encoding="utf-8")
py_compile.compile(str(main_path), doraise=True)
print("[OK 1/2] Backend Fullscreen 100%+ & pergeseran V1/A1 aktif!")
