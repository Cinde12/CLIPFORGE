import re
from pathlib import Path

page_path = Path(r"D:\CLIP\app\page.tsx")
cur = page_path.read_text(encoding="utf-8")

cur = re.sub(
    r"videoId=\{[^}]*\}",
    "videoId={typeof meta === 'string' ? meta : (meta?.video_id || meta?.id || (clips[selected] as any)?.video_id || '')}",
    cur,
    count=1,
)
cur = re.sub(
    r"onBack=\{[^\n]+\}",
    "onBack={() => setPage(clips.length > 0 ? 'Dashboard' : 'New project')}",
    cur,
    count=1,
)

page_path.write_text(cur, encoding="utf-8")
print("[OK] onBack diarahkan ke 'Dashboard' & videoId diperkuat!")
