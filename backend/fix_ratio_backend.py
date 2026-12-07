import py_compile
import re
from pathlib import Path

main_path = Path(r"D:\CLIP\backend\app\main.py")
m_code = main_path.read_text(encoding="utf-8")

# 1. Sesuaikan posisi subtitle (39%), banner hook (672px), dan watermark atas (48px)
m_code = m_code.replace("sub_y: float = 44.0", "sub_y: float = 39.0")
m_code = m_code.replace('hk_y = 750 if req.layout == "split" else 340', 'hk_y = 672 if req.layout == "split" else 340')
m_code = m_code.replace("{\\pos(44,265)}", "{\\pos(44,48)}")

# 2. Ganti blok FFmpeg split-cam menjadi full 1080x1920 tanpa pad hitam (672px cam + 1248px gameplay)
old_split_pattern = re.compile(
    r'    if req\.layout == "split":.*?    else:\n        fc\.append\(f"\{v_cur\}crop=w=\'min\(iw,ih\*\(9/16\)\)\':h=\'ih\':x=\'\(iw-ow\)/2\':y=0,scale=1080:1920:flags=lanczos,setsar=1\[vl\]"\)',
    re.DOTALL,
)

new_split_block = r'''    if req.layout == "split":
        cz, cx, cy = max(0.30, min(0.80, req.cam_zoom)), max(0.0, min(1.0, req.cam_x)), max(0.0, min(1.0, req.cam_y))
        fc.append(f"{v_cur}split=2[vt][vb]")
        cam_f = f"crop=w='min(iw,ih*{cz:.3f}*(1080/672))':h='ih*{cz:.3f}':x='(iw-ow)*{cx:.3f}':y='(ih-oh)*{cy:.3f}',scale=1080:672:flags=lanczos,setsar=1"
        gam_f = "crop=w='min(iw,ih*(1080/1248))':h='ih':x='(iw-ow)/2':y='(ih-oh)/2',scale=1080:1248:flags=lanczos,setsar=1"
        fc.append(f"[vt]{gam_f if req.cam_position == 'bottom' else cam_f}[v1]")
        fc.append(f"[vb]{cam_f if req.cam_position == 'bottom' else gam_f}[v2]")
        fc.append("[v1][v2]vstack=inputs=2[vl]")
    else:
        fc.append(f"{v_cur}crop=w='min(iw,ih*(9/16))':h='ih':x='(iw-ow)/2':y=0,scale=1080:1920:flags=lanczos,setsar=1[vl]")'''

if old_split_pattern.search(m_code):
    m_code = old_split_pattern.sub(new_split_block, m_code, count=1)
    main_path.write_text(m_code, encoding="utf-8")
else:
    raise RuntimeError("Blok layout split di main.py tidak ditemukan.")

py_compile.compile(str(main_path), doraise=True)
print("[OK 1/2] Backend Split-Cam Full Layar (35% Facecam : 65% Gameplay) aktif!")
