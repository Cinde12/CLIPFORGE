import re
from pathlib import Path

p3 = r'''
        <div className="flex min-w-0 flex-1 flex-col bg-[#0a0c0f]">
          <div className="flex h-8 items-center justify-between border-b border-zinc-800/80 px-4 text-[11px] text-zinc-400">
            <span>Player - Timeline 01</span><span>9:16 Vertical (1080x1920)</span>
          </div>
          <div className="flex min-h-0 flex-1 items-center justify-center p-3">
            <div className="relative aspect-[9/16] h-full max-h-[420px] overflow-hidden rounded-xl border border-zinc-700/80 bg-black shadow-2xl">
              {videoSrc ? (
                layout === "split" ? (
                  <div className="flex h-full w-full flex-col">
                    <div className={`relative w-full overflow-hidden ${camPosition === "top" ? "h-[35%]" : "h-[65%]"}`}>
                      <video ref={topVideoRef} src={videoSrc} playsInline preload="auto" style={{ filter: activeFilterCss, transform: camPosition === "top" ? `scale(${(1 / Math.max(0.3, camZoom)).toFixed(2)})` : "scale(1.08)", transformOrigin: camPosition === "top" ? `${Math.round(camX * 100)}% ${Math.round(camY * 100)}%` : "50% 50%" }} className="h-full w-full object-cover" />
                    </div>
                    <div className={`relative w-full overflow-hidden border-t border-white/15 ${camPosition === "top" ? "h-[65%]" : "h-[35%]"}`}>
                      <video ref={botVideoRef} src={videoSrc} playsInline muted preload="auto" style={{ filter: activeFilterCss, transform: camPosition === "bottom" ? `scale(${(1 / Math.max(0.3, camZoom)).toFixed(2)})` : "scale(1.08)", transformOrigin: camPosition === "bottom" ? `${Math.round(camX * 100)}% ${Math.round(camY * 100)}%` : "50% 50%" }} className="h-full w-full object-cover" />
                    </div>
                  </div>
                ) : (
                  <video ref={singleVideoRef} src={videoSrc} playsInline preload="auto" style={{ filter: activeFilterCss }} className="h-full w-full object-cover" />
                )
              ) : (
                <div className="flex h-full items-center justify-center p-4 text-center text-xs text-zinc-500">Video sumber belum dimuat</div>
              )}

              {watermark && <div className="pointer-events-none absolute left-2.5 top-2.5 rounded bg-black/45 px-1.5 py-0.5 text-[10px] font-bold text-white/90">{watermark}</div>}
              {hookText && (
                <div style={{ top: layout === "split" ? (camPosition === "top" ? "35%" : "65%") : "16%" }} className="pointer-events-none absolute left-1/2 z-20 w-[90%] -translate-x-1/2 -translate-y-1/2 rounded-md bg-amber-400 px-2.5 py-1 text-center text-[11px] font-black uppercase text-zinc-950 shadow-lg">
                  {hookText}
                </div>
              )}
              {activeTexts.map((t) => (
                <div key={t.id} onClick={() => setSelectedItem({ kind: "text", id: t.id })} style={{ left: `${t.x}%`, top: `${t.y}%`, color: t.color, backgroundColor: t.bg }} className="absolute z-20 -translate-x-1/2 -translate-y-1/2 cursor-pointer rounded px-2 py-0.5 text-center text-xs font-extrabold shadow">
                  {t.text}
                </div>
              ))}
              {activeStickers.map((s) => (
                <div key={s.id} onClick={() => setSelectedItem({ kind: "sticker", id: s.id })} style={{ left: `${s.x}%`, top: `${s.y}%` }} className="absolute z-20 -translate-x-1/2 -translate-y-1/2 cursor-pointer rounded-full bg-zinc-950/85 px-2.5 py-1 text-xs font-black text-amber-300 ring-1 ring-amber-400/60 shadow-lg">
                  {s.label}
                </div>
              ))}
              {activeSubtitle && (
                <div style={{ top: `${subY}%` }} className="pointer-events-none absolute left-1/2 z-20 w-[88%] -translate-x-1/2 text-center">
                  <span className="inline-block rounded bg-black/70 px-2 py-0.5 text-xs font-extrabold uppercase text-amber-300">{activeSubtitle.text}</span>
                </div>
              )}
            </div>
          </div>

          <div className="flex h-10 items-center justify-between border-t border-zinc-800/80 bg-[#12151a] px-4 text-xs">
            <div className="font-mono text-[11px] text-cyan-400">{fmtTime(playhead)} <span className="text-zinc-500">/ {fmtTime(totalDuration)}</span></div>
            <div className="flex items-center gap-3">
              <button onClick={() => handleScrub(playhead - 2)} className="text-zinc-400 hover:text-white"><SkipBack className="h-4 w-4" /></button>
              <button onClick={togglePlay} className="flex h-7 w-7 items-center justify-center rounded-full bg-cyan-500 text-zinc-950 hover:bg-cyan-400">
                {isPlaying ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5 ml-0.5" />}
              </button>
              <button onClick={() => handleScrub(playhead + 2)} className="text-zinc-400 hover:text-white"><SkipForward className="h-4 w-4" /></button>
            </div>
            <div className="text-[11px] text-zinc-400">30.00fps</div>
          </div>
        </div>

        <div className="hidden w-[290px] shrink-0 flex-col border-l border-zinc-800 bg-[#14171c] lg:flex">
          <div className="flex h-8 items-center border-b border-zinc-800 px-3.5 text-xs font-semibold text-cyan-400">Details & Inspector</div>
          <div className="flex-1 space-y-3 overflow-y-auto p-3.5 text-xs">
            {selectedTextObj ? (
              <div className="space-y-3">
                <div className="font-semibold text-zinc-200">Edit Teks Terpilih</div>
                <input type="text" value={selectedTextObj.text} onChange={(e) => setTexts((p) => p.map((t) => (t.id === selectedTextObj.id ? { ...t, text: e.target.value } : t)))} className="w-full rounded border border-zinc-700 bg-zinc-900 px-2.5 py-1.5" />
                <div>
                  <label className="text-[10px] text-zinc-400">Posisi X ({selectedTextObj.x}%)</label>
                  <input type="range" min={10} max={90} value={selectedTextObj.x} onChange={(e) => setTexts((p) => p.map((t) => (t.id === selectedTextObj.id ? { ...t, x: Number(e.target.value) } : t)))} className="w-full accent-cyan-400" />
                </div>
                <div>
                  <label className="text-[10px] text-zinc-400">Posisi Y ({selectedTextObj.y}%)</label>
                  <input type="range" min={8} max={92} value={selectedTextObj.y} onChange={(e) => setTexts((p) => p.map((t) => (t.id === selectedTextObj.id ? { ...t, y: Number(e.target.value) } : t)))} className="w-full accent-cyan-400" />
                </div>
              </div>
            ) : selectedStickerObj ? (
              <div className="space-y-3">
                <div className="font-semibold text-zinc-200">Edit Sticker ({selectedStickerObj.label})</div>
                <div>
                  <label className="text-[10px] text-zinc-400">Posisi X ({selectedStickerObj.x}%)</label>
                  <input type="range" min={10} max={90} value={selectedStickerObj.x} onChange={(e) => setStickers((p) => p.map((s) => (s.id === selectedStickerObj.id ? { ...s, x: Number(e.target.value) } : s)))} className="w-full accent-cyan-400" />
                </div>
                <div>
                  <label className="text-[10px] text-zinc-400">Posisi Y ({selectedStickerObj.y}%)</label>
                  <input type="range" min={10} max={90} value={selectedStickerObj.y} onChange={(e) => setStickers((p) => p.map((s) => (s.id === selectedStickerObj.id ? { ...s, y: Number(e.target.value) } : s)))} className="w-full accent-cyan-400" />
                </div>
                <button onClick={() => { setStickers((p) => p.filter((s) => s.id !== selectedStickerObj.id)); setSelectedItem(null); }} className="w-full rounded bg-rose-600/20 py-1.5 text-rose-400">Hapus Sticker</button>
              </div>
            ) : selectedSubObj ? (
              <div className="space-y-3">
                <div className="font-semibold text-zinc-200">Edit Baris Subtitle</div>
                <textarea rows={3} value={selectedSubObj.text} onChange={(e) => setSubtitles((p) => p.map((s) => (s.id === selectedSubObj.id ? { ...s, text: e.target.value } : s)))} className="w-full rounded border border-zinc-700 bg-zinc-900 p-2" />
              </div>
            ) : (
              <div className="space-y-2.5 text-zinc-400">
                <div className="flex justify-between"><span>Nama Klip</span><span className="font-medium text-zinc-200 truncate max-w-[140px]">{activeClip?.title || `Klip #${selectedClipIndex + 1}`}</span></div>
                <div className="flex justify-between"><span>Aspect Ratio</span><span className="text-zinc-200">9:16 Vertical</span></div>
                <div className="flex justify-between"><span>Resolusi</span><span className="text-zinc-200">1080 x 1920 px</span></div>
                <div className="flex justify-between"><span>Split-Cam</span><span className="text-cyan-400">35% Cam : 65% Game</span></div>
                <div className="flex justify-between"><span>Segmen Video</span><span className="text-zinc-200">{segments.length} segmen</span></div>
                <div className="flex justify-between"><span>Durasi Total</span><span className="text-zinc-200">{totalDuration.toFixed(1)} detik</span></div>
                <div className="mt-4 rounded-lg border border-zinc-800 bg-zinc-900/70 p-2.5 text-[11px]">Klik elemen di timeline bawah untuk mengatur posisi, durasi, atau teksnya di sini.</div>
              </div>
            )}
          </div>
        </div>
      </div>

      <div className="flex h-[225px] shrink-0 flex-col border-t border-zinc-800 bg-[#12151a]">
        <div className="flex h-9 items-center justify-between border-b border-zinc-800 px-3 text-xs">
          <div className="flex items-center gap-2">
            <button onClick={handleSplitAtPlayhead} className="flex items-center gap-1.5 rounded bg-zinc-800 px-2.5 py-1 font-medium text-zinc-100 hover:bg-cyan-500 hover:text-zinc-950"><Scissors className="h-3.5 w-3.5" /> Potong (Split)</button>
            <button onClick={() => handleDeleteSegment(selectedSegId)} disabled={segments.length <= 1} className="flex items-center gap-1.5 rounded bg-zinc-800 px-2.5 py-1 text-zinc-200 hover:bg-rose-600 disabled:opacity-40"><Trash2 className="h-3.5 w-3.5" /> Hapus Potongan</button>
            <button onClick={handleAddText} className="flex items-center gap-1 rounded bg-zinc-800/80 px-2 py-1 text-zinc-300 hover:bg-zinc-700"><Type className="h-3.5 w-3.5 text-amber-400" /> + Teks</button>
            <button onClick={() => handleAddSticker("🔥 VIRAL")} className="flex items-center gap-1 rounded bg-zinc-800/80 px-2 py-1 text-zinc-300 hover:bg-zinc-700"><Smile className="h-3.5 w-3.5 text-pink-400" /> + Sticker</button>
            <button onClick={() => { setSegments([{ id: "seg-1", start: clipStart, end: clipEnd }]); setSelectedSegId("seg-1"); handleScrub(0); }} className="flex items-center gap-1 rounded bg-zinc-800/80 px-2 py-1 text-zinc-400 hover:text-white"><RotateCcw className="h-3 w-3" /> Reset</button>
          </div>
          <div className="flex items-center gap-2 text-[11px] text-zinc-400">
            <span>Zoom</span>
            <input type="range" min={8} max={36} value={zoomPx} onChange={(e) => setZoomPx(Number(e.target.value))} className="w-24 accent-cyan-400" />
          </div>
        </div>

        <div className="relative flex-1 overflow-x-auto overflow-y-hidden px-4 py-2">
          <div style={{ width: `${Math.max(760, totalDuration * zoomPx + 120)}px` }} className="relative h-full space-y-1.5">
            <div onClick={(e) => { const r = e.currentTarget.getBoundingClientRect(); handleScrub((e.clientX - r.left) / zoomPx); }} className="relative h-5 cursor-pointer border-b border-zinc-800 text-[10px] text-zinc-500">
              {Array.from({ length: Math.ceil(totalDuration) + 1 }).map((_, sec) => (
                <div key={sec} style={{ left: `${sec * zoomPx}px` }} className="absolute top-0 flex flex-col items-start">
                  <div className="h-2 w-px bg-zinc-700" />{sec % 2 === 0 && <span>{sec}s</span>}
                </div>
              ))}
            </div>

            <div className="relative h-7 rounded bg-zinc-900/70">
              <span className="pointer-events-none absolute left-1.5 top-1.5 z-10 text-[9px] font-bold text-amber-400/80">T - TEKS & STICKER</span>
              {texts.map((t) => (
                <div key={t.id} onClick={() => { handleScrub(t.start); setSelectedItem({ kind: "text", id: t.id }); }} style={{ left: `${t.start * zoomPx}px`, width: `${Math.max(24, (t.end - t.start) * zoomPx)}px` }} className="absolute top-1 h-5 cursor-pointer truncate rounded border border-amber-500/50 bg-amber-500/30 px-1.5 text-[10px] font-semibold leading-5 text-amber-200">{t.text}</div>
              ))}
              {stickers.map((s) => (
                <div key={s.id} onClick={() => { handleScrub(s.start); setSelectedItem({ kind: "sticker", id: s.id }); }} style={{ left: `${s.start * zoomPx}px`, width: `${Math.max(24, (s.end - s.start) * zoomPx)}px` }} className="absolute top-1 h-5 cursor-pointer truncate rounded border border-pink-500/60 bg-pink-500/30 px-1.5 text-[10px] font-semibold leading-5 text-pink-200">{s.label}</div>
              ))}
            </div>

            <div className="relative h-7 rounded bg-zinc-900/70">
              <span className="pointer-events-none absolute left-1.5 top-1.5 z-10 text-[9px] font-bold text-purple-400/80">CC - SUBTITLE</span>
              {showSubtitles && subtitles.map((s) => (
                <div key={s.id} onClick={() => { handleScrub(s.start + 0.05); setSelectedItem({ kind: "subtitle", id: s.id }); }} style={{ left: `${s.start * zoomPx}px`, width: `${Math.max(16, (s.end - s.start) * zoomPx)}px` }} className="absolute top-1 h-5 cursor-pointer truncate rounded border border-purple-500/40 bg-purple-500/25 px-1 text-[10px] leading-5 text-purple-200">{s.text}</div>
              ))}
            </div>

            <div className="relative flex h-10 items-center rounded bg-zinc-900/90">
              {segments.map((seg, idx) => {
                const dur = Math.max(0.2, seg.end - seg.start);
                return (
                  <div key={seg.id} onClick={() => { setSelectedSegId(seg.id); setSelectedItem({ kind: "segment", id: seg.id }); }} style={{ width: `${dur * zoomPx}px` }} className={`flex h-8 shrink-0 cursor-pointer items-center rounded border px-2 text-[11px] font-semibold ${seg.id === selectedSegId ? "border-cyan-400 bg-cyan-500/25 text-cyan-100" : "border-zinc-700 bg-zinc-800 text-zinc-300"}`}>
                    <span className="truncate">V{idx + 1} ({dur.toFixed(1)}s)</span>
                  </div>
                );
              })}
            </div>

            <div className="relative h-7 rounded bg-zinc-900/70">
              <div style={{ width: `${totalDuration * zoomPx}px` }} className="flex h-full items-center gap-1.5 rounded border border-emerald-500/40 bg-emerald-500/15 px-2 text-[10px] text-emerald-300">
                <Volume2 className="h-3 w-3 shrink-0" />
                <span className="truncate">Audio Asli ({Math.round(origVolume * 100)}%){audioName ? ` + BGM: ${audioName}` : ""}</span>
              </div>
            </div>

            <div style={{ left: `${playhead * zoomPx}px` }} className="pointer-events-none absolute bottom-0 top-0 z-30 w-0.5 bg-cyan-400 shadow-[0_0_8px_#22d3ee]">
              <div className="-ml-1.5 h-3 w-3.5 rounded-b bg-cyan-400" />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
'''

tsx_path = Path(r"D:\CLIP\app\components\NleVideoEditor.tsx")
tsx_path.write_text(tsx_path.read_text(encoding="utf-8") + p3, encoding="utf-8")

page_path = Path(r"D:\CLIP\app\page.tsx")
p_code = page_path.read_text(encoding="utf-8")
nle_tag = """<NleVideoEditor
  apiBase={API_BASE}
  videoId={typeof meta === 'string' ? meta : (meta?.video_id || meta?.id || (clips[selected] as any)?.video_id || '')}
  clips={clips}
  selectedClipIndex={selected}
  onSelectClipIndex={setSelected}
  initialSubtitles={transcript}
  onBack={() => setPage(clips.length > 0 ? 'Dashboard' : 'New project')}
  onNewProject={() => setPage('New project')}
/>"""

idx = p_code.find("Potongan, Full Facecam & Ekspor MP4")
if idx != -1:
    fn_start = p_code.rfind("const render", 0, idx)
    fn_end = p_code.find("\n  };", idx)
    if fn_start != -1 and fn_end != -1:
        p_code = p_code[:fn_start] + f"const renderEditorPane = () => (\n    {nle_tag}\n  );" + p_code[fn_end + 4:]
    page_path.write_text(p_code, encoding="utf-8")

print("[OK 4/4] Studio CapCut-Style lengkap & terhubung ke page.tsx!")
