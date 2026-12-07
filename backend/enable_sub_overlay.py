from pathlib import Path

tsx_path = Path(r"D:\CLIP\app\components\NleVideoEditor.tsx")
code = tsx_path.read_text(encoding="utf-8")

# 1. Aktifkan showSubtitles secara default & posisikan di bawah garis facecam (42%)
code = code.replace("const [showSubtitles, setShowSubtitles] = useState<boolean>(false);", "const [showSubtitles, setShowSubtitles] = useState<boolean>(true);")
code = code.replace("const [subY, setSubY] = useState<number>(74);", "const [subY, setSubY] = useState<number>(42);")

# 2. Sinkronkan visibilitas track timeline dengan tombol Tampilkan/Sembunyikan
code = code.replace("{subtitles.map((s) => (", "{showSubtitles && subtitles.map((s) => (")

# 3. Tambahkan slider posisi vertikal subtitle langsung di tab Captions & rapikan tombol header
code = code.replace(
    '<span className="font-semibold text-zinc-200">Subtitle Tambahan ({subtitles.length})</span>',
    '<span className="font-semibold text-zinc-200">Subtitle Klip ({subtitles.length})</span>',
)
code = code.replace(
    '<div className="space-y-2 max-h-[300px] overflow-y-auto pr-1">',
    '<div className="rounded-lg border border-zinc-800 bg-zinc-900/70 p-2">\n                  <div className="mb-1 flex justify-between text-[11px] text-zinc-400"><span>Posisi Vertikal Subtitle</span><span>{subY}%</span></div>\n                  <input type="range" min={15} max={85} step={1} value={subY} onChange={(e) => setSubY(Number(e.target.value))} className="w-full accent-cyan-400" />\n                </div>\n                <div className="space-y-2 max-h-[260px] overflow-y-auto pr-1">',
)
code = code.replace(
    'className="rounded-lg border border-zinc-700 px-2.5 py-1.5 text-xs text-zinc-300 hover:bg-zinc-800">+ Proyek Baru</button>',
    'className="whitespace-nowrap rounded-lg border border-zinc-700 px-2.5 py-1.5 text-xs text-zinc-300 hover:bg-zinc-800">+ Proyek Baru</button>',
)

tsx_path.write_text(code, encoding="utf-8")
print("[OK] Subtitle di layar video & export MP4 sudah diaktifkan!")
