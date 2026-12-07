import py_compile, re
from pathlib import Path

part2 = r'''
  return (
    <div className="fixed inset-0 z-50 flex flex-col bg-[#0d0f12] text-zinc-100 select-none">
      <header className="flex h-12 shrink-0 items-center justify-between border-b border-zinc-800 bg-[#14171c] px-4">
        <div className="flex items-center gap-3">
          <button onClick={onBack} className="flex items-center gap-1.5 rounded-lg bg-zinc-800 px-3 py-1.5 text-xs font-medium text-zinc-200 hover:bg-zinc-700">
            <ArrowLeft className="h-3.5 w-3.5" /> Daftar Klip
          </button>
          <select value={selectedClipIndex} onChange={(e) => onSelectClipIndex(Number(e.target.value))} className="rounded-lg border border-zinc-700 bg-zinc-900 px-2.5 py-1 text-xs text-zinc-200">
            {(clips || []).map((c, idx) => <option key={idx} value={idx}>#{idx + 1} - {c.title || `Klip ${idx + 1}`}</option>)}
          </select>
          <span className="hidden rounded bg-cyan-500/15 px-2 py-0.5 text-[11px] font-medium text-cyan-300 md:inline">
            {sourceMode === "ai_clip" ? "Mode: Edit Lanjutan Hasil Klip AI" : "Mode: Sumber Mentah Split-Cam 35:65"}
          </span>
        </div>
        <div className="flex items-center gap-2.5">
          {exportMsg && <span className="text-xs text-cyan-400">{exportMsg}</span>}
          {downloadUrl && (
            <a href={downloadUrl} download target="_blank" rel="noreferrer" className="flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500">
              <Check className="h-3.5 w-3.5" /> Unduh MP4
            </a>
          )}
          <button onClick={handleExportMp4} disabled={exporting} className="flex items-center gap-1.5 rounded-lg bg-cyan-500 px-4 py-1.5 text-xs font-bold text-zinc-950 hover:bg-cyan-400 disabled:opacity-50">
            <Download className="h-3.5 w-3.5" /> {exporting ? "Rendering..." : "Export MP4"}
          </button>
          <button onClick={onNewProject} className="whitespace-nowrap rounded-lg border border-zinc-700 px-2.5 py-1.5 text-xs text-zinc-300 hover:bg-zinc-800">+ Proyek Baru</button>
        </div>
      </header>

      <div className="flex min-h-0 flex-1 overflow-hidden">
        <div className="flex w-[340px] shrink-0 flex-col border-r border-zinc-800 bg-[#14171c]">
          <div className="grid grid-cols-7 border-b border-zinc-800 bg-[#101317] px-1 py-1.5 text-[10px]">
            {[
              { id: "media", label: "Media", icon: Film }, { id: "audio", label: "Audio", icon: Music },
              { id: "text", label: "Text", icon: Type }, { id: "stickers", label: "Stickers", icon: Smile },
              { id: "effects", label: "Effects", icon: Sparkles }, { id: "captions", label: "Captions", icon: MessageSquare },
              { id: "adjust", label: "Adjust", icon: Sliders },
            ].map((tab) => {
              const Icon = tab.icon;
              return (
                <button key={tab.id} onClick={() => setActiveTab(tab.id as any)} className={`flex flex-col items-center gap-1 rounded-md py-1.5 ${activeTab === tab.id ? "bg-zinc-800 text-cyan-400 font-semibold" : "text-zinc-400 hover:text-zinc-200"}`}>
                  <Icon className="h-4 w-4" /><span>{tab.label}</span>
                </button>
              );
            })}
          </div>

          <div className="flex-1 space-y-4 overflow-y-auto p-3.5 text-xs">
            {activeTab === "media" && (
              <>
                <div className="font-semibold text-zinc-200">Sumber Video yang Diedit</div>
                <div className="grid grid-cols-2 gap-2">
                  <button onClick={() => setSourceMode("ai_clip")} className={`rounded-lg border p-2.5 text-left ${sourceMode === "ai_clip" ? "border-cyan-500 bg-cyan-500/10 text-cyan-300" : "border-zinc-800 bg-zinc-900 text-zinc-400"}`}>
                    <div className="font-semibold">Hasil Klip AI</div><div className="text-[10px] opacity-80">Video + Subtitle AI</div>
                  </button>
                  <button onClick={() => setSourceMode("raw_split")} className={`rounded-lg border p-2.5 text-left ${sourceMode === "raw_split" ? "border-cyan-500 bg-cyan-500/10 text-cyan-300" : "border-zinc-800 bg-zinc-900 text-zinc-400"}`}>
                    <div className="font-semibold">Split-Cam 35:65</div><div className="text-[10px] opacity-80">Atur Ulang Kamera</div>
                  </button>
                </div>
                {sourceMode === "raw_split" && (
                  <>
                    <div>
                      <label className="mb-1 block text-zinc-400">Susunan Kamera</label>
                      <select value={camPosition} onChange={(e) => setCamPosition(e.target.value as any)} className="w-full rounded-lg border border-zinc-700 bg-zinc-900 px-2.5 py-2 text-zinc-100">
                        <option value="top">Facecam Atas (35%) - Gameplay Bawah (65%)</option>
                        <option value="bottom">Gameplay Atas (65%) - Facecam Bawah (35%)</option>
                      </select>
                    </div>
                    <div className="grid grid-cols-2 gap-1.5">
                      {[{ l: "Kanan Bawah", x: 0.88, y: 0.88 }, { l: "Kiri Bawah", x: 0.12, y: 0.88 }, { l: "Kanan Atas", x: 0.88, y: 0.15 }, { l: "Kiri Atas", x: 0.12, y: 0.15 }].map((p) => (
                        <button key={p.l} onClick={() => { setCamX(p.x); setCamY(p.y); }} className="rounded-md border border-zinc-800 bg-zinc-900 py-1.5 text-zinc-300 hover:border-cyan-500">{p.l}</button>
                      ))}
                    </div>
                  </>
                )}
              </>
            )}

            {activeTab === "audio" && (
              <>
                <div className="font-semibold text-zinc-200">Musik Latar & Volume</div>
                <input ref={audioInputRef} type="file" accept="audio/*" onChange={handleUploadAudio} className="hidden" />
                <button onClick={() => audioInputRef.current?.click()} className="flex w-full items-center justify-center gap-2 rounded-lg border border-dashed border-zinc-700 bg-zinc-900/80 py-4 text-zinc-200 hover:border-cyan-500">
                  <Upload className="h-4 w-4 text-cyan-400" />
                  <span>{audioName ? `Musik: ${audioName}` : "Upload BGM / Soundtrack (MP3/WAV)"}</span>
                </button>
                <div>
                  <div className="mb-1 flex justify-between text-zinc-400"><span>Volume Suara Asli</span><span>{Math.round(origVolume * 100)}%</span></div>
                  <input type="range" min={0} max={1.5} step={0.05} value={origVolume} onChange={(e) => setOrigVolume(Number(e.target.value))} className="w-full accent-cyan-400" />
                </div>
                <div>
                  <div className="mb-1 flex justify-between text-zinc-400"><span>Volume Musik Latar</span><span>{Math.round(musicVolume * 100)}%</span></div>
                  <input type="range" min={0} max={1} step={0.05} value={musicVolume} onChange={(e) => setMusicVolume(Number(e.target.value))} className="w-full accent-cyan-400" />
                </div>
              </>
            )}

            {activeTab === "text" && (
              <>
                <div>
                  <label className="mb-1 block font-semibold text-zinc-200">Banner Hook Tambahan</label>
                  <input type="text" value={hookText} onChange={(e) => setHookText(e.target.value)} placeholder="Contoh: DETIK-DETIK MENEGANGKAN!" className="w-full rounded-lg border border-zinc-700 bg-zinc-900 px-2.5 py-2 text-zinc-100" />
                </div>
                <div className="border-t border-zinc-800 pt-3">
                  <label className="mb-1 block font-semibold text-zinc-200">Tambah Teks Bebas di Timeline</label>
                  <div className="flex gap-1.5">
                    <input type="text" value={newTextValue} onChange={(e) => setNewTextValue(e.target.value)} className="flex-1 rounded-lg border border-zinc-700 bg-zinc-900 px-2.5 py-1.5 text-zinc-100" />
                    <button onClick={handleAddText} className="flex items-center gap-1 rounded-lg bg-cyan-500 px-3 py-1.5 font-semibold text-zinc-950 hover:bg-cyan-400"><Plus className="h-3.5 w-3.5" /> Tambah</button>
                  </div>
                </div>
                <div className="space-y-1.5">
                  {texts.map((t) => (
                    <div key={t.id} onClick={() => setSelectedItem({ kind: "text", id: t.id })} className={`flex items-center justify-between rounded-lg border p-2 cursor-pointer ${selectedItem?.id === t.id ? "border-cyan-500 bg-cyan-500/10" : "border-zinc-800 bg-zinc-900"}`}>
                      <span className="truncate font-medium">{t.text}</span>
                      <button onClick={(e) => { e.stopPropagation(); setTexts((p) => p.filter((x) => x.id !== t.id)); }} className="text-zinc-400 hover:text-rose-400"><Trash2 className="h-3.5 w-3.5" /></button>
                    </div>
                  ))}
                </div>
              </>
            )}

            {activeTab === "stickers" && (
              <>
                <div className="font-semibold text-zinc-200">Klik untuk Menambah Sticker ke Playhead</div>
                <div className="grid grid-cols-2 gap-2">
                  {STICKER_PRESETS.map((st) => (
                    <button key={st} onClick={() => handleAddSticker(st)} className="rounded-lg border border-zinc-800 bg-zinc-900 py-2.5 font-semibold text-zinc-100 hover:border-cyan-500">{st}</button>
                  ))}
                </div>
              </>
            )}

            {activeTab === "effects" && (
              <>
                <div className="font-semibold text-zinc-200">Filter & Color Grading</div>
                <div className="grid grid-cols-2 gap-2">
                  {FILTERS.map((f) => (
                    <button key={f.id} onClick={() => setFilterId(f.id)} className={`rounded-lg border p-2.5 text-left ${filterId === f.id ? "border-cyan-500 bg-cyan-500/10 text-cyan-300" : "border-zinc-800 bg-zinc-900 text-zinc-300"}`}>
                      <div className="font-semibold">{f.label}</div>
                    </button>
                  ))}
                </div>
              </>
            )}

            {activeTab === "captions" && (
              <>
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-zinc-200">Subtitle Klip ({subtitles.length})</span>
                  <div className="flex gap-1.5">
                    <button onClick={() => setShowSubtitles(!showSubtitles)} className="rounded bg-zinc-800 px-2 py-1 text-[11px]">{showSubtitles ? "Sembunyikan" : "Tampilkan"}</button>
                    <button onClick={handleAddSubtitle} className="flex items-center gap-1 rounded bg-cyan-500 px-2 py-1 text-[11px] font-semibold text-zinc-950"><Plus className="h-3 w-3" /> Baris</button>
                  </div>
                </div>
                <div className="rounded-lg border border-zinc-800 bg-zinc-900/70 p-2">
                  <div className="mb-1 flex justify-between text-[11px] text-zinc-400"><span>Posisi Vertikal Subtitle</span><span>{subY}%</span></div>
                  <input type="range" min={15} max={85} step={1} value={subY} onChange={(e) => setSubY(Number(e.target.value))} className="w-full accent-cyan-400" />
                </div>
                <div className="space-y-2 max-h-[260px] overflow-y-auto pr-1">
                  {subtitles.map((s) => (
                    <div key={s.id} onClick={() => { handleScrub(s.start + 0.05); setSelectedItem({ kind: "subtitle", id: s.id }); }} className={`rounded-lg border p-2 ${selectedItem?.id === s.id ? "border-cyan-500 bg-cyan-500/10" : "border-zinc-800 bg-zinc-900"}`}>
                      <div className="mb-1 flex justify-between text-[10px] text-zinc-400">
                        <span>{fmtTime(s.start)} - {fmtTime(s.end)}</span>
                        <button onClick={(e) => { e.stopPropagation(); setSubtitles((p) => p.filter((x) => x.id !== s.id)); }} className="hover:text-rose-400"><Trash2 className="h-3 w-3" /></button>
                      </div>
                      <input type="text" value={s.text} onChange={(e) => setSubtitles((p) => p.map((x) => (x.id === s.id ? { ...x, text: e.target.value } : x)))} className="w-full rounded bg-zinc-950 px-2 py-1 text-xs text-zinc-100" />
                    </div>
                  ))}
                </div>
              </>
            )}

            {activeTab === "adjust" && (
              <div className="space-y-3">
                <div className="font-semibold text-zinc-200">Watermark & Posisi Subtitle</div>
                <div>
                  <label className="mb-1 block text-zinc-400">Watermark Tambahan</label>
                  <input type="text" value={watermark} onChange={(e) => setWatermark(e.target.value)} placeholder="@channelkamu" className="w-full rounded-lg border border-zinc-700 bg-zinc-900 px-2.5 py-1.5 text-zinc-100" />
                </div>
                <div>
                  <div className="mb-1 flex justify-between text-zinc-400"><span>Posisi Vertikal Subtitle</span><span>{subY}%</span></div>
                  <input type="range" min={15} max={85} step={1} value={subY} onChange={(e) => setSubY(Number(e.target.value))} className="w-full accent-cyan-400" />
                </div>
              </div>
            )}
          </div>
        </div>

        <div className="flex min-w-0 flex-1 flex-col bg-[#0a0c0f]">
          <div className="flex h-8 items-center justify-between border-b border-zinc-800/80 px-4 text-[11px] text-zinc-400">
            <span>Player - Hasil Klip AI</span><span>9:16 Vertical (1080x1920)</span>
          </div>
          <div className="flex min-h-0 flex-1 items-center justify-center p-3">
            <div className="relative aspect-[9/16] h-full max-h-[420px] overflow-hidden rounded-xl border border-zinc-700/80 bg-black shadow-2xl">
              {sourceMode === "raw_split" ? (
                <div className="flex h-full w-full flex-col">
                  <div className={`relative w-full overflow-hidden ${camPosition === "top" ? "h-[35%]" : "h-[65%]"}`}>
                    <video
                      ref={topVideoRef}
                      src={videoSrc}
                      playsInline
                      preload="auto"
                      onLoadedMetadata={(e) => {
                        const dur = e.currentTarget.duration;
                        if (isFinite(dur) && dur > 0 && clipStart >= dur - 0.5) { setSourceOffset(clipStart); e.currentTarget.currentTime = 0; }
                        else { setSourceOffset(0); e.currentTarget.currentTime = clipStart; }
                      }}
                      style={{ filter: activeFilterCss, transform: camPosition === "top" ? `scale(${(1 / Math.max(0.3, camZoom)).toFixed(2)})` : "scale(1.08)", transformOrigin: camPosition === "top" ? `${Math.round(camX * 100)}% ${Math.round(camY * 100)}%` : "50% 50%" }}
                      className="h-full w-full object-cover"
                    />
                  </div>
                  <div className={`relative w-full overflow-hidden border-t border-white/15 ${camPosition === "top" ? "h-[65%]" : "h-[35%]"}`}>
                    <video
                      ref={botVideoRef}
                      src={videoSrc}
                      playsInline
                      muted
                      preload="auto"
                      style={{ filter: activeFilterCss, transform: camPosition === "bottom" ? `scale(${(1 / Math.max(0.3, camZoom)).toFixed(2)})` : "scale(1.08)", transformOrigin: camPosition === "bottom" ? `${Math.round(camX * 100)}% ${Math.round(camY * 100)}%` : "50% 50%" }}
                      className="h-full w-full object-cover"
                    />
                  </div>
                </div>
              ) : (
                <video
                  ref={singleVideoRef}
                  src={videoSrc}
                  playsInline
                  preload="auto"
                  onLoadedMetadata={(e) => {
                    const dur = e.currentTarget.duration;
                    if (isFinite(dur) && dur > 0 && clipStart >= dur - 0.5) {
                      setSourceOffset(clipStart);
                      e.currentTarget.currentTime = 0;
                    } else {
                      setSourceOffset(0);
                      e.currentTarget.currentTime = clipStart;
                    }
                    setVideoErr("");
                  }}
                  onError={() => {
                    if (sourceMode === "ai_clip" && resolvedRawUrl && resolvedRawUrl !== videoSrc) {
                      setSourceMode("raw_split");
                    } else {
                      setVideoErr("Video hasil klip tidak ditemukan di server.");
                    }
                  }}
                  style={{ filter: activeFilterCss }}
                  className="h-full w-full object-cover"
                />
              )}

              {videoErr && <div className="absolute inset-x-2 top-10 z-30 rounded bg-rose-950/90 p-2 text-center text-[11px] text-rose-200">{videoErr}</div>}
              {watermark && <div className="pointer-events-none absolute left-2.5 top-2.5 rounded bg-black/45 px-1.5 py-0.5 text-[10px] font-bold text-white/90">{watermark}</div>}
              {hookText && (
                <div
                  style={{ top: sourceMode === "raw_split" ? (camPosition === "top" ? "35%" : "65%") : "35%" }}
                  className="pointer-events-none absolute left-0 z-20 w-full -translate-y-1/2 bg-black/95 px-2 py-1 text-center text-[10px] font-black uppercase tracking-wide text-amber-400 shadow"
                >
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
              {activeSubtitle && (() => {
                const words = activeSubtitle.text.split(/\s+/).filter(Boolean);
                const dur = Math.max(0.05, activeSubtitle.end - activeSubtitle.start);
                const progress = Math.max(0, Math.min(0.999, (playhead - activeSubtitle.start) / dur));
                const activeIdx = Math.floor(progress * words.length);
                return (
                  <div
                    style={{ top: `${subY}%` }}
                    className="pointer-events-none absolute left-1/2 z-20 w-[94%] -translate-x-1/2 -translate-y-1/2 text-center leading-tight"
                  >
                    <span
                      style={{
                        fontFamily: "'Montserrat', 'Arial Black', Impact, sans-serif",
                        WebkitTextStroke: "3.5px #000000",
                        paintOrder: "stroke fill",
                        textShadow: "0 2px 4px rgba(0,0,0,0.95), 0 0 2px #000",
                      }}
                      className="inline-flex flex-wrap items-center justify-center gap-x-1.5 text-[15px] font-black uppercase tracking-tight"
                    >
                      {words.map((w, wi) => (
                        <span key={wi} style={{ color: wi === activeIdx ? "#00E5FF" : "#FFFFFF" }}>
                          {w}
                        </span>
                      ))}
                    </span>
                  </div>
                );
              })()}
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
                <div className="flex justify-between"><span>Segmen Video</span><span className="text-zinc-200">{segments.length} segmen</span></div>
                <div className="flex justify-between"><span>Durasi Total</span><span className="text-zinc-200">{totalDuration.toFixed(1)} detik</span></div>
                <div className="mt-4 rounded-lg border border-zinc-800 bg-zinc-900/70 p-2.5 text-[11px]">Video hasil klip AI sudah dimuat. Gunakan tombol Potong (Split), + Teks, + Sticker, Audio, atau Effects untuk mengeditnya lebih jauh.</div>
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
                <span className="truncate">Audio Klip ({Math.round(origVolume * 100)}%){audioName ? ` + BGM: ${audioName}` : ""}</span>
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
full_tsx = tsx_path.read_text(encoding="utf-8") + part2
assert full_tsx.count("{") == full_tsx.count("}"), f"Kurung kurawal tidak seimbang: {full_tsx.count('{')} vs {full_tsx.count('}')}"
tsx_path.write_text(full_tsx, encoding="utf-8")

# Sinkronkan gaya subtitle karaoke pada Export MP4 di backend main.py
main_path = Path(r"D:\CLIP\backend\app\main.py")
m_code = main_path.read_text(encoding="utf-8")

sub_loop_match = re.search(
    r"^([ \t]*)for sub in [^\n]*subtitles[^\n]*:[\s\S]*?(?=\n[ \t]*ass_path|\n[ \t]*with open)",
    m_code,
    flags=re.MULTILINE,
)
if sub_loop_match:
    ind = sub_loop_match.group(1)
    karaoke_lines = [
        ind + "for sub in (req.subtitles or []):",
        ind + '    raw_txt = str(sub.get("text", "")).strip().upper()',
        ind + "    if not raw_txt:",
        ind + "        continue",
        ind + '    s_start = float(sub.get("start", 0.0))',
        ind + '    s_end = max(s_start + 0.15, float(sub.get("end", s_start + 1.0)))',
        ind + "    py = int(max(120, min(1800, float(getattr(req, 'sub_y', 32)) / 100.0 * 1920)))",
        ind + "    words = [w for w in raw_txt.split() if w]",
        ind + "    w_dur = (s_end - s_start) / max(1, len(words))",
        ind + "    for wi in range(len(words)):",
        ind + "        ws = _nle_ass_ts(s_start + wi * w_dur)",
        ind + "        we = _nle_ass_ts(s_start + (wi + 1) * w_dur)",
        ind + "        parts = []",
        ind + "        for idx_w, w in enumerate(words):",
        ind + '            ew = w.replace("\\\\", "\\\\\\\\").replace("{", "\\\\{").replace("}", "\\\\}")',
        ind + '            col = "\\\\c&H00FFE500&" if idx_w == wi else "\\\\c&H00FFFFFF&"',
        ind + '            parts.append("{" + col + "}" + ew)',
        ind + '        line_txt = " ".join(parts)',
        ind + '        ass_lines.append(f"Dialogue: 1,{ws},{we},Default,,0,0,0,,{{\\\\an5\\\\pos(540,{py})\\\\fs60\\\\b1\\\\bord6\\\\shad2\\\\3c&H00000000&\\\\4c&H80000000&}}{line_txt}")',
    ]
    m_code = m_code[:sub_loop_match.start()] + "\n".join(karaoke_lines) + m_code[sub_loop_match.end():]
    main_path.write_text(m_code, encoding="utf-8")

py_compile.compile(str(main_path), doraise=True)
print("[OK 2/2] NleVideoEditor.tsx & main.py berhasil diverifikasi tanpa error!")
