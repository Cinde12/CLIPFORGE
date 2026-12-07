import re
from pathlib import Path

# 1. Perbarui detect_facecam_box dan preset sudut di D:\CLIP\backend\app\services.py
services_path = Path(r"D:\CLIP\backend\app\services.py")
s_code = services_path.read_text(encoding="utf-8")

new_detect_fn = '''def detect_facecam_box(source: Path, start: float = 0.0, end: Optional[float] = None) -> dict:
    """Detect streamer webcam coordinates (including capped/angled faces) and snap cleanly to webcam borders."""
    fallback = {"x": 0.99, "y": 0.99, "zoom": 0.35, "detected": False}
    try:
        import cv2
        info = probe_video(source)
        src_w = int(info.get("width") or 0)
        src_h = int(info.get("height") or 0)
        dur = float(info.get("duration") or 0)
        if src_w <= 0 or src_h <= 0:
            return fallback

        cascade_dir = Path(cv2.data.haarcascades)
        cascades = []
        for cname in ("haarcascade_frontalface_default.xml", "haarcascade_frontalface_alt2.xml", "haarcascade_profileface.xml"):
            cpath = cascade_dir / cname
            if cpath.exists():
                clf = cv2.CascadeClassifier(str(cpath))
                if not clf.empty():
                    cascades.append((cname, clf))

        t0 = max(0.0, start)
        t1 = min(dur, end) if (end and dur > 0) else (end or min(dur, t0 + 30.0))
        if t1 <= t0:
            t1 = min(dur, t0 + 5.0) if dur > 0 else t0 + 5.0

        sample_times = [t0 + (t1 - t0) * r for r in (0.12, 0.30, 0.50, 0.70, 0.88)]
        hits = []
        for idx, ts in enumerate(sample_times):
            tmp_jpg = source.parent / f"face-{uuid.uuid4().hex}-{idx}.jpg"
            try:
                cmd = [FFMPEG, "-y", "-ss", f"{ts:.2f}", "-i", str(source), "-frames:v", "1", "-q:v", "4", str(tmp_jpg)]
                subprocess.run(cmd, capture_output=True, text=True, check=True)
                img = cv2.imread(str(tmp_jpg))
                if img is None:
                    continue
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                gray = cv2.equalizeHist(gray)
                min_sz = (max(32, src_w // 32), max(32, src_h // 32))

                for cname, clf in cascades:
                    faces = clf.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=4, minSize=min_sz)
                    for (fx, fy, fw, fh) in faces:
                        cx_norm = (fx + fw * 0.5) / src_w
                        cy_norm = (fy + fh * 0.5) / src_h
                        is_corner = (cx_norm < 0.35 or cx_norm > 0.65) and (cy_norm < 0.38 or cy_norm > 0.62)
                        weight = (fw * fh) * (2.2 if is_corner else 0.5)
                        hits.append((weight, cx_norm, cy_norm, fh / src_h))

                    if "profileface" in cname:
                        flipped = cv2.flip(gray, 1)
                        pfaces = clf.detectMultiScale(flipped, scaleFactor=1.1, minNeighbors=4, minSize=min_sz)
                        for (fx, fy, fw, fh) in pfaces:
                            orig_fx = src_w - (fx + fw)
                            cx_norm = (orig_fx + fw * 0.5) / src_w
                            cy_norm = (fy + fh * 0.5) / src_h
                            is_corner = (cx_norm < 0.35 or cx_norm > 0.65) and (cy_norm < 0.38 or cy_norm > 0.62)
                            weight = (fw * fh) * (2.2 if is_corner else 0.5)
                            hits.append((weight, cx_norm, cy_norm, fh / src_h))
            except Exception:
                pass
            finally:
                tmp_jpg.unlink(missing_ok=True)

        if not hits:
            return fallback

        hits.sort(key=lambda item: item[0], reverse=True)
        top_hits = hits[:3]
        avg_fx = sum(h[1] for h in top_hits) / len(top_hits)
        avg_fy = sum(h[2] for h in top_hits) / len(top_hits)
        avg_fh = sum(h[3] for h in top_hits) / len(top_hits)

        cz = max(0.32, min(0.46, round(max(0.35, avg_fh * 2.3), 2)))
        crop_h = src_h * cz
        crop_w = min(src_w, crop_h * (1080.0 / 960.0))

        desired_left = avg_fx * src_w - crop_w * 0.5
        desired_top = avg_fy * src_h - crop_h * 0.45

        cx = max(0.0, min(1.0, desired_left / max(1.0, src_w - crop_w)))
        cy = max(0.0, min(1.0, desired_top / max(1.0, src_h - crop_h)))

        # Snap flush to screen border when webcam sits in a corner
        if avg_fy > 0.65:
            cy = max(0.96, cy)
        elif avg_fy < 0.35:
            cy = min(0.04, cy)
        if avg_fx > 0.68:
            cx = max(0.96, cx)
        elif avg_fx < 0.32:
            cx = min(0.04, cx)

        return {"x": round(cx, 3), "y": round(cy, 3), "zoom": round(cz, 2), "detected": True}
    except Exception:
        return fallback'''

s_code, count_fn = re.subn(
    r"def detect_facecam_box\(.*?\n        return fallback",
    new_detect_fn,
    s_code,
    count=1,
    flags=re.DOTALL,
)
assert count_fn == 1, "Fungsi detect_facecam_box tidak ditemukan"

old_render_presets = '''                presets = {
                    "bottom_right": (0.96, 0.64),
                    "bottom_left": (0.04, 0.64),
                    "top_right": (0.96, 0.06),
                    "top_left": (0.04, 0.06),
                }
                px, py = presets.get(cam_position, (0.96, 0.64))'''

new_render_presets = '''                presets = {
                    "bottom_right": (0.99, 0.99),
                    "bottom_left": (0.01, 0.99),
                    "top_right": (0.99, 0.01),
                    "top_left": (0.01, 0.01),
                }
                px, py = presets.get(cam_position, (0.99, 0.99))'''

assert old_render_presets in s_code, "Presets render_clip tidak ditemukan"
s_code = s_code.replace(old_render_presets, new_render_presets, 1)
services_path.write_text(s_code, encoding="utf-8")

# 2. Perbarui nilai default koordinat sudut di D:\CLIP\app\page.tsx
page_path = Path(r"D:\CLIP\app\page.tsx")
p_code = page_path.read_text(encoding="utf-8")

p_code = p_code.replace("x: 0.96, y: 0.64", "x: 0.99, y: 0.99")
p_code = p_code.replace("x: 0.04, y: 0.64", "x: 0.01, y: 0.99")
p_code = p_code.replace("x: 0.96, y: 0.06", "x: 0.99, y: 0.01")
p_code = p_code.replace("x: 0.04, y: 0.06", "x: 0.01, y: 0.01")
p_code = p_code.replace("useState(0.96)", "useState(0.99)")
p_code = p_code.replace("useState(0.64)", "useState(0.99)")
p_code = p_code.replace("useState(0.44)", "useState(0.35)")
p_code = p_code.replace("detected_cam.x ?? 0.96", "detected_cam.x ?? 0.99")
p_code = p_code.replace("detected_cam.y ?? 0.64", "detected_cam.y ?? 0.99")
p_code = p_code.replace("detected_cam.zoom ?? 0.44", "detected_cam.zoom ?? 0.35")

page_path.write_text(p_code, encoding="utf-8")
print("Titik potong Facecam & deteksi wajah bertopi berhasil diperbarui!")
