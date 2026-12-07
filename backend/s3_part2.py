from pathlib import Path

p2 = r'''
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
          <span className="hidden text-xs text-zinc-400 md:inline">
            {layout === "split" ? "Split-Cam (35% Facecam : 65% Gameplay)" : "Single Frame 9:16"} - 1080x1920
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
          <button onClick={onNewProject} className="rounded-lg border border-zinc-700 px-2.5 py-1.5 text-xs text-zinc-300 hover:bg-zinc-800">+ Proyek Baru</button>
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
                <div className="font-semibold text-zinc-200">Tata Letak Video</div>
                <div className="grid grid-cols-2 gap-2">
                  <button onClick={() => setLayout("split")} className={`rounded-lg border p-2.5 text-left ${layout === "split" ? "border-cyan-500 bg-cyan-500/10 text-cyan-300" : "border-zinc-800 bg-zinc-900 text-zinc-400"}`}>
                    <div className="font-semibold">Split-Cam 35:65</div><div className="text-[10px] opacity-80">35% Cam / 65% Game</div>
                  </button>
                  <button onClick={() => setLayout("standard")} className={`rounded-lg border p-2.5 text-left ${layout === "standard" ? "border-cyan-500 bg-cyan-500/10 text-cyan-300" : "border-zinc-800 bg-zinc-900 text-zinc-400"}`}>
                    <div className="font-semibold">Single Frame</div><div className="text-[10px] opacity-80">Full 9:16 Tengah</div>
                  </button>
                </div>
                {layout === "split" && (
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
                  <label className="mb-1 block font-semibold text-zinc-200">Banner Hook (Garis Batas Split-Cam)</label>
                  <input type="text" value={hookText} onChange={(e) => setHookText(e.target.value)} placeholder="DETIK-DETIK MENEGANGKAN!" className="w-full rounded-lg border border-zinc-700 bg-zinc-900 px-2.5 py-2 text-zinc-100" />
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
                  <span className="font-semibold text-zinc-200">Subtitle ({subtitles.length})</span>
                  <div className="flex gap-1.5">
                    <button onClick={() => setShowSubtitles(!showSubtitles)} className="rounded bg-zinc-800 px-2 py-1 text-[11px]">{showSubtitles ? "Sembunyikan" : "Tampilkan"}</button>
                    <button onClick={handleAddSubtitle} className="flex items-center gap-1 rounded bg-cyan-500 px-2 py-1 text-[11px] font-semibold text-zinc-950"><Plus className="h-3 w-3" /> Baris</button>
                  </div>
                </div>
                <div className="space-y-2 max-h-[300px] overflow-y-auto pr-1">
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
                <div className="font-semibold text-zinc-200">Kamera & Watermark</div>
                <div>
                  <div className="mb-1 flex justify-between text-zinc-400"><span>Zoom Facecam</span><span>{(1 / Math.max(0.3, camZoom)).toFixed(1)}x</span></div>
                  <input type="range" min={0.3} max={0.8} step={0.02} value={camZoom} onChange={(e) => setCamZoom(Number(e.target.value))} className="w-full accent-cyan-400" />
                </div>
                <div>
                  <div className="mb-1 flex justify-between text-zinc-400"><span>Geser Kamera X</span><span>{Math.round(camX * 100)}%</span></div>
                  <input type="range" min={0} max={1} step={0.02} value={camX} onChange={(e) => setCamX(Number(e.target.value))} className="w-full accent-cyan-400" />
                </div>
                <div>
                  <div className="mb-1 flex justify-between text-zinc-400"><span>Geser Kamera Y</span><span>{Math.round(camY * 100)}%</span></div>
                  <input type="range" min={0} max={1} step={0.02} value={camY} onChange={(e) => setCamY(Number(e.target.value))} className="w-full accent-cyan-400" />
                </div>
                <div>
                  <div className="mb-1 flex justify-between text-zinc-400"><span>Posisi Vertikal Subtitle</span><span>{subY}%</span></div>
                  <input type="range" min={15} max={85} step={1} value={subY} onChange={(e) => setSubY(Number(e.target.value))} className="w-full accent-cyan-400" />
                </div>
                <div>
                  <label className="mb-1 block text-zinc-400">Watermark</label>
                  <input type="text" value={watermark} onChange={(e) => setWatermark(e.target.value)} className="w-full rounded-lg border border-zinc-700 bg-zinc-900 px-2.5 py-1.5 text-zinc-100" />
                </div>
              </div>
            )}
          </div>
        </div>
'''

tsx_path = Path(r"D:\CLIP\app\components\NleVideoEditor.tsx")
tsx_path.write_text(tsx_path.read_text(encoding="utf-8") + p2, encoding="utf-8")
print("[OK 3/4] Bagian 2 NleVideoEditor.tsx ditambahkan!")
