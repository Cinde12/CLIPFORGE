from pathlib import Path

out_tsx = Path(r"D:\CLIP\app\components\NleVideoEditor.tsx")
part2 = r'''
  return (
    <div className="flex flex-col gap-3 select-none">
      {audioPreviewUrl && <audio ref={musicAudioRef} src={audioPreviewUrl} loop preload="auto" />}

      {/* TOP STUDIO TOOLBAR + TOMBOL KEMBALI */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-zinc-200 bg-white px-4 py-2.5 shadow-sm">
        <div className="flex items-center gap-3">
          <button type="button" onClick={onBack} className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-300 bg-zinc-50 px-3 py-1.5 text-xs font-semibold text-zinc-800 hover:bg-zinc-100">
            <span>←</span><span>Kembali</span>
          </button>
          <div className="h-5 w-px bg-zinc-200" />
          <div>
            <div className="flex items-center gap-2">
              <span className="text-sm font-bold text-zinc-900">Studio Editor Video</span>
              <span className="rounded bg-zinc-100 px-2 py-0.5 text-[11px] font-medium text-zinc-600">9:16 Vertical</span>
            </div>
            <p className="text-[11px] text-zinc-500">Potong segmen, tambah soundtrack, teks, efek, dan ekspor MP4</p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {clips.length > 0 && (
            <select value={selectedClipIndex} onChange={(e) => onSelectClipIndex(Number(e.target.value))} className="rounded-lg border border-zinc-200 bg-zinc-50 px-2.5 py-1.5 text-xs font-medium text-zinc-800">
              {clips.map((c, idx) => (
                <option key={idx} value={idx}>#{idx + 1} • {fmtTime(c.start)}–{fmtTime(c.end)} {c.title ? `(${c.title.slice(0, 24)})` : ""}</option>
              ))}
            </select>
          )}
          <button type="button" onClick={onNewProject} className="rounded-lg border border-zinc-200 bg-white px-3 py-1.5 text-xs font-semibold text-zinc-700 hover:bg-zinc-50">+ Proyek Baru</button>
          <button type="button" onClick={handleExportMp4} disabled={isExporting} className="rounded-lg bg-zinc-900 px-4 py-1.5 text-xs font-semibold text-white hover:bg-zinc-800 disabled:opacity-50">
            {isExporting ? "Merender MP4..." : "Export MP4"}
          </button>
        </div>
      </div>

      {exportError && <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-2 text-xs text-red-700">{exportError}</div>}
      {exportUrl && (
        <div className="flex items-center justify-between rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2 text-xs text-emerald-900">
          <span className="font-semibold">Render selesai! Video hasil edit siap diunduh.</span>
          <a href={exportUrl} download className="rounded-lg bg-emerald-600 px-3.5 py-1.5 font-semibold text-white hover:bg-emerald-700">Unduh MP4 Sekarang</a>
        </div>
      )}

      {/* 3-PANE STUDIO WORKSPACE */}
      <div className="grid grid-cols-1 gap-3 lg:grid-cols-12">
        {/* PANE KIRI: DOCK ALAT */}
        <div className="flex flex-col overflow-hidden rounded-xl border border-zinc-200 bg-white shadow-sm lg:col-span-4">
          <div className="grid grid-cols-5 border-b border-zinc-200 bg-zinc-50 text-[11px] font-semibold">
            {[{ id: "media", label: "Layout" }, { id: "audio", label: "Audio" }, { id: "text", label: "Teks" }, { id: "captions", label: "Subtitle" }, { id: "effects", label: "Efek" }].map((t) => (
              <button key={t.id} type="button" onClick={() => { setDockTab(t.id as any); setInspectorTarget(t.id === "audio" ? "audio" : t.id === "text" ? "text" : t.id === "captions" ? "captions" : "video"); }}
                className={`py-2.5 text-center ${dockTab === t.id ? "border-b-2 border-zinc-900 bg-white text-zinc-900" : "text-zinc-500 hover:text-zinc-800"}`}>{t.label}</button>
            ))}
          </div>
          <div className="max-h-[410px] flex-1 space-y-3 overflow-y-auto p-3.5 text-xs">
            {dockTab === "media" && (
              <>
                <div className="grid grid-cols-2 gap-2">
                  <button type="button" onClick={() => setLayout("split")} className={`rounded-lg border px-3 py-2 font-semibold ${layout === "split" ? "border-zinc-900 bg-zinc-900 text-white" : "border-zinc-200 text-zinc-700"}`}>Split-Cam 9:16</button>
                  <button type="button" onClick={() => setLayout("standard")} className={`rounded-lg border px-3 py-2 font-semibold ${layout === "standard" ? "border-zinc-900 bg-zinc-900 text-white" : "border-zinc-200 text-zinc-700"}`}>Full Frame 9:16</button>
                </div>
                <div>
                  <label className="mb-1 block font-semibold text-zinc-800">Banner Hook Tengah</label>
                  <input type="text" value={hookText} onChange={(e) => setHookText(e.target.value)} placeholder="Contoh: DETIK-DETIK MENEGANGKAN!" className="w-full rounded-lg border border-zinc-200 px-3 py-2" />
                </div>
                <div>
                  <label className="mb-1 block font-semibold text-zinc-800">Watermark Channel</label>
                  <input type="text" value={watermark} onChange={(e) => setWatermark(e.target.value)} className="w-full rounded-lg border border-zinc-200 px-3 py-2" />
                </div>
              </>
            )}
            {dockTab === "audio" && (
              <div className="space-y-3">
                <div className="rounded-lg border border-dashed border-zinc-300 bg-zinc-50 p-3 text-center">
                  <p className="mb-2 font-semibold text-zinc-800">Tambah Soundtrack / Backsound</p>
                  <label className="inline-block cursor-pointer rounded-lg bg-zinc-900 px-3.5 py-2 font-semibold text-white hover:bg-zinc-800">
                    {uploadingAudio ? "Mengunggah..." : "+ Pilih File MP3 / WAV"}
                    <input type="file" accept="audio/*" onChange={handleUploadSoundtrack} className="hidden" />
                  </label>
                  {audioName && (
                    <div className="mt-2 flex items-center justify-between rounded border border-emerald-200 bg-white px-2.5 py-1 text-[11px] text-emerald-700">
                      <span className="truncate">{audioName}</span>
                      <button type="button" onClick={() => { setAudioId(null); setAudioName(""); setAudioPreviewUrl(""); }} className="ml-2 text-red-600">Hapus</button>
                    </div>
                  )}
                </div>
                <div>
                  <div className="mb-1 flex justify-between"><span>Volume Suara Utama</span><span>{Math.round(voiceVolume * 100)}%</span></div>
                  <input type="range" min={0} max={1.5} step={0.05} value={voiceVolume} onChange={(e) => setVoiceVolume(Number(e.target.value))} className="w-full accent-zinc-900" />
                </div>
                <div>
                  <div className="mb-1 flex justify-between"><span>Volume Soundtrack</span><span>{Math.round(musicVolume * 100)}%</span></div>
                  <input type="range" min={0} max={1} step={0.05} value={musicVolume} onChange={(e) => setMusicVolume(Number(e.target.value))} className="w-full accent-zinc-900" />
                </div>
              </div>
            )}
            {dockTab === "text" && (
              <div className="space-y-2">
                <button type="button" onClick={handleAddTextLayer} className="w-full rounded-lg bg-zinc-900 py-2 font-semibold text-white">+ Tambah Lapisan Teks Baru</button>
                {textLayers.map((tl, idx) => (
                  <div key={tl.id} onClick={() => { setSelectedTextId(tl.id); setInspectorTarget("text"); }} className={`cursor-pointer rounded-lg border p-2 ${selectedTextId === tl.id ? "border-zinc-900 bg-zinc-50" : "border-zinc-200"}`}>
                    <div className="flex justify-between font-semibold"><span>Teks #{idx + 1}: {tl.text}</span><button type="button" onClick={(e) => { e.stopPropagation(); setTextLayers((p) => p.filter((x) => x.id !== tl.id)); }} className="text-red-600">Hapus</button></div>
                    <div className="text-[11px] text-zinc-500">{fmtTime(tl.start)} – {fmtTime(tl.end)}</div>
                  </div>
                ))}
              </div>
            )}
            {dockTab === "captions" && (
              <div className="space-y-2">
                <div className="grid grid-cols-2 gap-2">
                  <div><label className="block">Warna Highlight</label><input type="color" value={subColor} onChange={(e) => setSubColor(e.target.value)} className="h-8 w-full rounded border" /></div>
                  <div><label className="block">Posisi Y ({subY}%)</label><input type="range" min={15} max={88} value={subY} onChange={(e) => setSubY(Number(e.target.value))} className="mt-2 w-full accent-zinc-900" /></div>
                </div>
                {subtitles.map((sub) => (
                  <div key={sub.id} className="rounded border border-zinc-200 p-1.5">
                    <div className="mb-1 flex justify-between text-[10px] text-zinc-400"><span>{fmtTime(sub.start)}</span><button type="button" onClick={() => seekTo(sub.start)} className="text-zinc-700 underline">Lompat</button></div>
                    <input type="text" value={sub.text} onChange={(e) => setSubtitles((p) => p.map((x) => x.id === sub.id ? { ...x, text: e.target.value } : x))} className="w-full rounded border border-zinc-200 px-2 py-1 text-xs" />
                  </div>
                ))}
              </div>
            )}
            {dockTab === "effects" && (
              <div className="grid grid-cols-2 gap-2">
                {EFFECTS.map((ef) => (
                  <button key={ef.id} type="button" onClick={() => setEffect(ef.id)} className={`rounded-lg border p-2.5 text-left ${effect === ef.id ? "border-zinc-900 bg-zinc-900 text-white" : "border-zinc-200"}`}>
                    <div className="font-semibold">{ef.label}</div><div className="text-[10px] opacity-70">{ef.badge}</div>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* PANE TENGAH: CANVAS PLAYER */}
        <div className="flex flex-col items-center justify-between rounded-xl border border-zinc-200 bg-zinc-950 p-3 text-white shadow-sm lg:col-span-4">
          <div className="relative aspect-[9/16] h-[370px] overflow-hidden rounded-lg bg-black ring-1 ring-white/15">
            {layout === "split" ? (
              <div className="flex h-full w-full flex-col">
                <div className="relative h-1/2 w-full overflow-hidden">
                  <video ref={topVideoRef} src={videoSrc} playsInline preload="auto" style={{ filter: activeEffectCss, transform: camPosition === "top" ? `scale(${(1 / Math.max(0.25, camZoom)).toFixed(2)})` : "scale(1.3)", transformOrigin: camPosition === "top" ? `${Math.round(camX * 100)}% ${Math.round(camY * 100)}%` : "50% 50%" }} className="h-full w-full object-cover" />
                </div>
                <div className="relative h-1/2 w-full overflow-hidden border-t border-white/15">
                  <video ref={botVideoRef} src={videoSrc} playsInline muted preload="auto" style={{ filter: activeEffectCss, transform: camPosition === "bottom" ? `scale(${(1 / Math.max(0.25, camZoom)).toFixed(2)})` : "scale(1.3)", transformOrigin: camPosition === "bottom" ? `${Math.round(camX * 100)}% ${Math.round(camY * 100)}%` : "50% 50%" }} className="h-full w-full object-cover" />
                </div>
              </div>
            ) : (
              <video ref={topVideoRef} src={videoSrc} playsInline preload="auto" style={{ filter: activeEffectCss }} className="h-full w-full object-cover" />
            )}
            {watermark.trim() && <div className="pointer-events-none absolute left-2.5 top-2.5 rounded bg-black/40 px-1.5 py-0.5 text-[10px] font-bold">{watermark}</div>}
            {hookText.trim() && <div style={{ top: layout === "split" ? "49%" : "16%" }} className="pointer-events-none absolute left-1/2 w-[88%] -translate-x-1/2 -translate-y-1/2 rounded bg-black/80 px-2.5 py-1 text-center text-[11px] font-extrabold uppercase">{hookText}</div>}
            {activeTexts.map((tl) => (
              <div key={tl.id} onClick={() => { setSelectedTextId(tl.id); setInspectorTarget("text"); }} style={{ left: `${tl.x}%`, top: `${tl.y}%`, color: tl.color, fontSize: `${Math.max(11, Math.round(tl.fontSize * 0.34))}px` }}
                className={`absolute -translate-x-1/2 -translate-y-1/2 cursor-pointer px-2 py-0.5 font-extrabold uppercase ${tl.bgStyle === "pill" ? "rounded bg-black/75" : ""}`}>{tl.text}</div>
            ))}
            {activeSub && <div style={{ top: `${subY}%`, color: subColor }} className="pointer-events-none absolute left-1/2 w-[90%] -translate-x-1/2 -translate-y-1/2 text-center text-xs font-black uppercase drop-shadow-[0_2px_4px_rgba(0,0,0,0.95)]">{activeSub.text}</div>}
          </div>
          <div className="mt-2.5 flex w-full items-center justify-between rounded-lg bg-zinc-900 px-3 py-1.5 text-xs">
            <span className="font-mono text-[11px] text-zinc-300">{fmtTime(playhead)} / {fmtTime(totalDuration)}</span>
            <div className="flex items-center gap-2">
              <button type="button" onClick={() => seekTo(playhead - 1)} className="rounded px-2 py-0.5 hover:bg-zinc-800">-1d</button>
              <button type="button" onClick={() => setIsPlaying((p) => !p)} className="rounded-md bg-white px-3 py-1 font-bold text-zinc-900">{isPlaying ? "Pause" : "Play"}</button>
              <button type="button" onClick={() => seekTo(playhead + 1)} className="rounded px-2 py-0.5 hover:bg-zinc-800">+1d</button>
            </div>
          </div>
        </div>

        {/* PANE KANAN: INSPECTOR */}
        <div className="flex flex-col rounded-xl border border-zinc-200 bg-white p-3.5 shadow-sm lg:col-span-4">
          <div className="mb-3 flex items-center justify-between border-b border-zinc-100 pb-2">
            <span className="text-xs font-bold text-zinc-900">{inspectorTarget === "text" && selectedTextLayer ? "Properti Teks" : "Properti Kamera & Framing"}</span>
            <span className="rounded bg-zinc-100 px-2 py-0.5 text-[10px] font-semibold text-zinc-600">Inspector</span>
          </div>
          {inspectorTarget === "text" && selectedTextLayer ? (
            <div className="space-y-3 text-xs">
              <div><label className="mb-1 block font-medium">Isi Teks</label><input type="text" value={selectedTextLayer.text} onChange={(e) => setTextLayers((p) => p.map((t) => t.id === selectedTextLayer.id ? { ...t, text: e.target.value } : t))} className="w-full rounded-lg border border-zinc-200 px-2.5 py-1.5" /></div>
              <div className="grid grid-cols-2 gap-2">
                <div><label className="mb-1 block">Mulai (d)</label><input type="number" step={0.1} value={selectedTextLayer.start} onChange={(e) => setTextLayers((p) => p.map((t) => t.id === selectedTextLayer.id ? { ...t, start: Number(e.target.value) } : t))} className="w-full rounded border px-2 py-1" /></div>
                <div><label className="mb-1 block">Selesai (d)</label><input type="number" step={0.1} value={selectedTextLayer.end} onChange={(e) => setTextLayers((p) => p.map((t) => t.id === selectedTextLayer.id ? { ...t, end: Number(e.target.value) } : t))} className="w-full rounded border px-2 py-1" /></div>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div><label className="mb-1 block">X ({selectedTextLayer.x}%)</label><input type="range" min={5} max={95} value={selectedTextLayer.x} onChange={(e) => setTextLayers((p) => p.map((t) => t.id === selectedTextLayer.id ? { ...t, x: Number(e.target.value) } : t))} className="w-full accent-zinc-900" /></div>
                <div><label className="mb-1 block">Y ({selectedTextLayer.y}%)</label><input type="range" min={5} max={95} value={selectedTextLayer.y} onChange={(e) => setTextLayers((p) => p.map((t) => t.id === selectedTextLayer.id ? { ...t, y: Number(e.target.value) } : t))} className="w-full accent-zinc-900" /></div>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div><label className="mb-1 block">Warna</label><input type="color" value={selectedTextLayer.color} onChange={(e) => setTextLayers((p) => p.map((t) => t.id === selectedTextLayer.id ? { ...t, color: e.target.value } : t))} className="h-8 w-full rounded border" /></div>
                <div><label className="mb-1 block">Latar</label><select value={selectedTextLayer.bgStyle} onChange={(e) => setTextLayers((p) => p.map((t) => t.id === selectedTextLayer.id ? { ...t, bgStyle: e.target.value as any } : t))} className="w-full rounded border px-2 py-1.5"><option value="pill">Kotak Gelap</option><option value="dark">Outline</option><option value="none">Polos</option></select></div>
              </div>
            </div>
          ) : (
            <div className="space-y-3 text-xs">
              <div>
                <label className="mb-1 block font-medium">Susunan Facecam</label>
                <select value={camPosition} onChange={(e) => setCamPosition(e.target.value as any)} className="w-full rounded-lg border border-zinc-200 px-2.5 py-1.5">
                  <option value="top">Facecam Atas • Gameplay Bawah</option>
                  <option value="bottom">Gameplay Atas • Facecam Bawah</option>
                </select>
              </div>
              <div className="grid grid-cols-4 gap-1.5">
                {[{ l: "Kanan Bawah", x: 0.99, y: 0.99 }, { l: "Kiri Bawah", x: 0.01, y: 0.99 }, { l: "Kanan Atas", x: 0.99, y: 0.01 }, { l: "Kiri Atas", x: 0.01, y: 0.01 }].map((pr) => (
                  <button key={pr.l} type="button" onClick={() => { setCamX(pr.x); setCamY(pr.y); }} className="rounded border border-zinc-200 px-1.5 py-1 text-[10px] hover:bg-zinc-100">{pr.l}</button>
                ))}
              </div>
              <div><div className="mb-1 flex justify-between"><span>Geser X</span><span>{Math.round(camX * 100)}%</span></div><input type="range" min={0} max={1} step={0.01} value={camX} onChange={(e) => setCamX(Number(e.target.value))} className="w-full accent-zinc-900" /></div>
              <div><div className="mb-1 flex justify-between"><span>Geser Y</span><span>{Math.round(camY * 100)}%</span></div><input type="range" min={0} max={1} step={0.01} value={camY} onChange={(e) => setCamY(Number(e.target.value))} className="w-full accent-zinc-900" /></div>
              <div><div className="mb-1 flex justify-between"><span>Zoom Wajah</span><span>{(1 / Math.max(0.25, camZoom)).toFixed(1)}x</span></div><input type="range" min={0.25} max={0.65} step={0.01} value={camZoom} onChange={(e) => setCamZoom(Number(e.target.value))} className="w-full accent-zinc-900" /></div>
            </div>
          )}
        </div>
      </div>

      {/* BOTTOM MULTI-TRACK TIMELINE */}
      <div className="rounded-xl border border-zinc-200 bg-zinc-900 p-3 text-white shadow-sm">
        <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2 border-b border-zinc-800 pb-2 text-xs">
          <div className="flex flex-wrap items-center gap-1.5">
            <button type="button" onClick={handleSplitAtPlayhead} className="rounded-md bg-zinc-800 px-2.5 py-1.5 font-semibold hover:bg-zinc-700">✂️ Potong (Split)</button>
            <button type="button" onClick={handleDeleteSegment} disabled={segments.length <= 1} className="rounded-md bg-zinc-800 px-2.5 py-1.5 font-semibold text-red-400 hover:bg-zinc-700 disabled:opacity-40">🗑️ Hapus Potongan</button>
            <button type="button" onClick={handleResetSegments} className="rounded-md bg-zinc-800 px-2.5 py-1.5 text-zinc-300 hover:bg-zinc-700">↺ Reset</button>
            <button type="button" onClick={handleAddTextLayer} className="rounded-md bg-zinc-800 px-2.5 py-1.5 text-amber-300 hover:bg-zinc-700">+ Teks</button>
            <button type="button" onClick={() => setDockTab("audio")} className="rounded-md bg-zinc-800 px-2.5 py-1.5 text-emerald-300 hover:bg-zinc-700">+ Soundtrack</button>
          </div>
          <div className="flex items-center gap-2 text-[11px] text-zinc-400">
            <span>Zoom</span>
            <input type="range" min={1} max={3} step={0.25} value={timelineZoom} onChange={(e) => setTimelineZoom(Number(e.target.value))} className="w-24 accent-sky-400" />
          </div>
        </div>
        <div className="overflow-x-auto pb-1">
          <div onClick={(e) => { const r = e.currentTarget.getBoundingClientRect(); seekTo(Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * totalDuration); }}
            style={{ width: `${timelineZoom * 100}%`, minWidth: "100%" }} className="relative cursor-pointer space-y-2 rounded-lg bg-zinc-950 p-2.5">
            <div style={{ left: `${(playhead / totalDuration) * 100}%` }} className="pointer-events-none absolute bottom-0 top-0 z-20 w-0.5 bg-sky-400"><div className="-ml-1.5 h-3 w-3 rounded-full bg-sky-400" /></div>
            <div>
              <div className="mb-1 text-[10px] font-semibold uppercase text-zinc-400">Track V1 • Video & Potongan ({segments.length} segmen)</div>
              <div className="flex h-10 w-full gap-1 rounded bg-zinc-900 p-1">
                {segments.map((seg, idx) => (
                  <div key={seg.id} onClick={(e) => { e.stopPropagation(); setSelectedSegId(seg.id); setInspectorTarget("video"); }} style={{ width: `${((seg.end - seg.start) / totalDuration) * 100}%` }}
                    className={`flex h-full items-center justify-between overflow-hidden rounded px-2 text-[11px] font-semibold ${seg.id === selectedSegId ? "bg-sky-600 text-white ring-2 ring-white" : "bg-zinc-700 text-zinc-200"}`}>
                    <span className="truncate">Segmen {idx + 1}</span><span className="font-mono text-[10px]">{(seg.end - seg.start).toFixed(1)}d</span>
                  </div>
                ))}
              </div>
            </div>
            <div>
              <div className="mb-1 text-[10px] font-semibold uppercase text-zinc-400">Track T1 • Teks & Subtitle</div>
              <div className="relative h-7 w-full overflow-hidden rounded bg-zinc-900">
                {subtitles.map((sub) => (
                  <div key={sub.id} style={{ left: `${(sub.start / totalDuration) * 100}%`, width: `${Math.max(1.5, ((sub.end - sub.start) / totalDuration) * 100)}%` }} className="absolute bottom-0.5 top-0.5 truncate rounded bg-indigo-500/50 px-1 text-[9px] leading-6">{sub.text}</div>
                ))}
                {textLayers.map((tl) => (
                  <div key={tl.id} onClick={(e) => { e.stopPropagation(); setSelectedTextId(tl.id); setInspectorTarget("text"); }} style={{ left: `${(tl.start / totalDuration) * 100}%`, width: `${Math.max(3, ((tl.end - tl.start) / totalDuration) * 100)}%` }} className="absolute bottom-0.5 top-0.5 z-10 truncate rounded bg-amber-500 px-1.5 text-[10px] font-bold leading-6 text-zinc-950">T: {tl.text}</div>
                ))}
              </div>
            </div>
            <div>
              <div className="mb-1 text-[10px] font-semibold uppercase text-zinc-400">Track A1 • Soundtrack</div>
              <div className="flex h-7 w-full items-center rounded bg-zinc-900 px-2 text-[11px]">
                {audioName ? <span className="truncate font-semibold text-emerald-400">🎵 {audioName} (Vol {Math.round(musicVolume * 100)}%)</span> : <span className="text-zinc-500">Audio asli video aktif</span>}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
'''
with out_tsx.open("a", encoding="utf-8") as f:
    f.write(part2)
print("[OK 3/4] Komponen NleVideoEditor.tsx lengkap!")
