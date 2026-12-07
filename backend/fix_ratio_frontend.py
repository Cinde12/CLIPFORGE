import re
from pathlib import Path

tsx_path = Path(r"D:\CLIP\app\components\NleVideoEditor.tsx")
t_code = tsx_path.read_text(encoding="utf-8")

# 1. Sesuaikan posisi default subtitle (39%)
t_code = t_code.replace("useState<number>(44)", "useState<number>(39)")

# 2. Ganti blok preview split-cam menjadi full layar 35% : 65% tanpa ruang hitam
preview_pattern = re.compile(
    r'            \{layout === "split" \? \(.*?            \) : \(',
    re.DOTALL,
)

new_preview = '''            {layout === "split" ? (
              <div className="flex h-full w-full flex-col">
                <div className={`relative w-full overflow-hidden ${camPosition === "top" ? "h-[35%]" : "h-[65%]"}`}>
                  <video ref={topVideoRef} src={videoSrc} playsInline preload="auto" style={{ filter: activeEffectCss, transform: camPosition === "top" ? `scale(${(1 / Math.max(0.30, camZoom)).toFixed(2)})` : "scale(1.08)", transformOrigin: camPosition === "top" ? `${Math.round(camX * 100)}% ${Math.round(camY * 100)}%` : "50% 50%" }} className="h-full w-full object-cover" />
                </div>
                <div className={`relative w-full overflow-hidden border-t border-white/15 ${camPosition === "top" ? "h-[65%]" : "h-[35%]"}`}>
                  <video ref={botVideoRef} src={videoSrc} playsInline muted preload="auto" style={{ filter: activeEffectCss, transform: camPosition === "bottom" ? `scale(${(1 / Math.max(0.30, camZoom)).toFixed(2)})` : "scale(1.08)", transformOrigin: camPosition === "bottom" ? `${Math.round(camX * 100)}% ${Math.round(camY * 100)}%` : "50% 50%" }} className="h-full w-full object-cover" />
                </div>
              </div>
            ) : ('''

if preview_pattern.search(t_code):
    t_code = preview_pattern.sub(new_preview, t_code, count=1)
else:
    raise RuntimeError("Blok preview split di NleVideoEditor.tsx tidak ditemukan.")

t_code = t_code.replace('style={{ top: layout === "split" ? "39.1%" : "16%" }}', 'style={{ top: layout === "split" ? (camPosition === "top" ? "35%" : "65%") : "16%" }}')
t_code = t_code.replace("top-[13.8%]", "top-2.5")

tsx_path.write_text(t_code, encoding="utf-8")
print("[OK 2/2] Pratinjau Studio Editor diperbarui ke Split-Cam 35% : 65% tanpa ruang hitam!")
