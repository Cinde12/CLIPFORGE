import os, py_compile, re, subprocess, tempfile, uuid
from pathlib import Path

main_path = Path(r"D:\CLIP\backend\app\main.py")
m_code = main_path.read_text(encoding="utf-8")

for imp in ["import os", "import subprocess", "import uuid", "import tempfile"]:
    if imp not in m_code:
        m_code = imp + "\n" + m_code

# Tambahkan field images pada model request export
if "images: list = []" not in m_code:
    m_code = re.sub(
        r"(tts_tracks\s*:\s*list\s*=\s*\[\])",
        r"\1\n    images: list = []",
        m_code,
        count=1,
    )

img_endpoints = '''
def _nle_overlay_images(video_path: str, images: list) -> None:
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
                max(5.0, min(100.0, float(item.get("scale", 35.0)))),
            ))
    if not valid:
        return
    cmd = ["ffmpeg", "-y", "-i", video_path]
    for img_p, _, _, _, _, _ in valid:
        cmd.extend(["-loop", "1", "-i", img_p])
    filters = ["[0:v]format=yuv420p[vbase]"]
    prev_v = "[vbase]"
    for idx, (_, st, en, xp, yp, sc) in enumerate(valid):
        target_w = max(40, int(round(1080 * (sc / 100.0))))
        if target_w % 2 != 0:
            target_w += 1
        img_lbl = f"[ovimg_{idx}]"
        out_lbl = f"[vov_{idx}]"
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
        os.remove(tmp_out)

@app.post("/api/nle/upload-image")
async def nle_upload_image(file: UploadFile = File(...)):
    media_dir = Path(tempfile.gettempdir()) / "clipforge_nle_media"
    media_dir.mkdir(parents=True, exist_ok=True)
    ext = Path(file.filename or "image.png").suffix.lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
        ext = ".png"
    img_id = f"img_{uuid.uuid4().hex[:12]}"
    out_path = media_dir / f"{img_id}{ext}"
    content = await file.read()
    out_path.write_bytes(content)
    return {
        "image_id": img_id,
        "image_url": f"/api/nle/media-image/{img_id}",
        "filename": file.filename or out_path.name,
    }

@app.get("/api/nle/media-image/{image_id}")
def nle_get_media_image(image_id: str):
    safe_id = Path(image_id).stem
    media_dir = Path(tempfile.gettempdir()) / "clipforge_nle_media"
    matches = list(media_dir.glob(f"{safe_id}.*"))
    if not matches or not matches[0].exists():
        raise HTTPException(status_code=404, detail="Gambar tidak ditemukan.")
    return FileResponse(str(matches[0]))
'''

if "/api/nle/upload-image" not in m_code:
    m_code += "\n" + img_endpoints

if "_nle_overlay_images(" not in m_code:
    m_code = re.sub(
        r'(\n[ \t]*)(_nle_mix_tts_tracks\([^\n]+\))',
        r'\1_nle_overlay_images(str(out_path), getattr(req, "images", []) or [])\1\2',
        m_code,
        count=1,
    )

main_path.write_text(m_code, encoding="utf-8")
py_compile.compile(str(main_path), doraise=True)
print("[OK 1/2] Endpoint upload gambar & overlay MP4 siap!")
