from pathlib import Path

tsx_code = r'''"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowLeft,
  Check,
  Download,
  Film,
  MessageSquare,
  Music,
  Pause,
  Play,
  Plus,
  RotateCcw,
  Scissors,
  SkipBack,
  SkipForward,
  Sliders,
  Smile,
  Sparkles,
  Trash2,
  Type,
  Upload,
  Volume2,
} from "lucide-react";

interface ClipItem {
  id?: string | number;
  video_id?: string;
  title?: string;
  start?: number;
  end?: number;
  duration?: number;
  hook?: string;
  caption?: string;
  segments?: any[];
  subtitles?: any[];
}

interface VideoSegment {
  id: string;
  start: number;
  end: number;
}

interface SubItem {
  id: string;
  start: number;
  end: number;
  text: string;
}

interface TextOverlayItem {
  id: string;
  text: string;
  start: number;
  end: number;
  x: number;
  y: number;
  fontSize: number;
  color: string;
  bg: string;
}

interface StickerItem {
  id: string;
  label: string;
  start: number;
  end: number;
  x: number;
  y: number;
}

interface NleVideoEditorProps {
  apiBase: string;
  videoId: string;
  clips: ClipItem[];
  selectedClipIndex: number;
  onSelectClipIndex: (index: number) => void;
  initialSubtitles: any;
  onBack: () => void;
  onNewProject: () => void;
}

const FILTERS: { id: string; label: string; css: string }[] = [
  { id: "none", label: "Original", css: "none" },
  { id: "cinema", label: "Cinema", css: "contrast(1.14) saturate(1.18) brightness(0.96)" },
  { id: "vivid", label: "Vivid Pop", css: "saturate(1.42) contrast(1.1) brightness(1.03)" },
  { id: "warm", label: "Warm Glow", css: "sepia(0.22) saturate(1.25) brightness(1.04)" },
  { id: "cool", label: "Cool Cyber", css: "hue-rotate(-14deg) saturate(1.2) contrast(1.08)" },
  { id: "bw", label: "Mono B&W", css: "grayscale(1) contrast(1.2)" },
];

const STICKER_PRESETS = [
  "🔥 VIRAL",
  "😱 OMG!",
  "💀 RIP",
  "⚡ CLUTCH",
  "😂 NGAKAK",
  "👀 LIHAT INI",
  "🎯 HEADSHOT",
  "🔔 SUBSCRIBE",
];

function fmtTime(sec: number): string {
  const s = Math.max(0, sec);
  const mins = Math.floor(s / 60);
  const rem = s % 60;
  return `${String(mins).padStart(2, "0")}:${rem.toFixed(1).padStart(4, "0")}`;
}

export default function NleVideoEditor({
  apiBase,
  videoId,
  clips,
  selectedClipIndex,
  onSelectClipIndex,
  initialSubtitles,
  onBack,
  onNewProject,
}: NleVideoEditorProps) {
  const activeClip = clips?.[selectedClipIndex] || clips?.[0] || { start: 0, end: 60, title: "Klip #1" };
  const resolvedVideoId = videoId || activeClip?.video_id || "";
  const videoSrc = resolvedVideoId ? `${apiBase}/api/nle/source-video/${resolvedVideoId}` : "";

  const clipStart = Number(activeClip?.start ?? 0);
  const clipEnd = Number(activeClip?.end ?? (clipStart + 60));
  const baseDuration = Math.max(1, clipEnd - clipStart);

  const [activeTab, setActiveTab] = useState<
    "media" | "audio" | "text" | "stickers" | "effects" | "captions" | "adjust"
  >("media");

  // Split-Cam 35% Facecam : 65% Gameplay (tanpa ruang hitam)
  const [layout, setLayout] = useState<"split" | "standard">("split");
  const [camPosition, setCamPosition] = useState<"top" | "bottom">("top");
  const [camZoom, setCamZoom] = useState<number>(0.48);
  const [camX, setCamX] = useState<number>(0.85);
  const [camY, setCamY] = useState<number>(0.85);

  const [segments, setSegments] = useState<VideoSegment[]>([
    { id: "seg-1", start: clipStart, end: clipEnd },
  ]);
  const [selectedSegId, setSelectedSegId] = useState<string>("seg-1");
  const [playhead, setPlayhead] = useState<number>(0);
  const [isPlaying, setIsPlaying] = useState<boolean>(false);
  const [zoomPx, setZoomPx] = useState<number>(14);

  const [hookText, setHookText] = useState<string>(activeClip?.hook || "");
  const [watermark, setWatermark] = useState<string>("@clipforge");
  const [texts, setTexts] = useState<TextOverlayItem[]>([]);
  const [newTextValue, setNewTextValue] = useState<string>("MOMEN GOKIL!");
  const [selectedItem, setSelectedItem] = useState<{
    kind: "segment" | "text" | "sticker" | "subtitle";
    id: string;
  } | null>(null);

  const [stickers, setStickers] = useState<StickerItem[]>([]);
  const [subtitles, setSubtitles] = useState<SubItem[]>([]);
  const [subY, setSubY] = useState<number>(39);
  const [showSubtitles, setShowSubtitles] = useState<boolean>(true);

  const [filterId, setFilterId] = useState<string>("none");
  const [audioId, setAudioId] = useState<string>("");
  const [audioName, setAudioName] = useState<string>("");
  const [musicVolume, setMusicVolume] = useState<number>(0.35);
  const [origVolume, setOrigVolume] = useState<number>(1.0);

  const [exporting, setExporting] = useState<boolean>(false);
  const [exportMsg, setExportMsg] = useState<string>("");
  const [downloadUrl, setDownloadUrl] = useState<string>("");

  const topVideoRef = useRef<HTMLVideoElement | null>(null);
  const botVideoRef = useRef<HTMLVideoElement | null>(null);
  const singleVideoRef = useRef<HTMLVideoElement | null>(null);
  const audioInputRef = useRef<HTMLInputElement | null>(null);

  const normalizedInitialSubs = useMemo(() => {
    let src: any = initialSubtitles;
    if (typeof src === "string") {
      try {
        src = JSON.parse(src);
      } catch {
        src = [];
      }
    }
    const raw: any = Array.isArray(src)
      ? src
      : src?.segments ||
        src?.items ||
        src?.chunks ||
        src?.words ||
        (activeClip as any)?.segments ||
        (activeClip as any)?.subtitles ||
        [];
    if (!Array.isArray(raw)) return [];
    return raw
      .map((s: any) => ({
        start: Number(s?.start ?? s?.start_time ?? s?.from ?? 0),
        end: Number(s?.end ?? s?.end_time ?? s?.to ?? 0),
        text: String(s?.text ?? s?.content ?? s?.word ?? s?.caption ?? "").trim(),
      }))
      .filter((s: any) => s.text.length > 0 && s.end > s.start);
  }, [initialSubtitles, activeClip]);

  useEffect(() => {
    setSegments([{ id: "seg-1", start: clipStart, end: clipEnd }]);
    setSelectedSegId("seg-1");
    setPlayhead(0);
    setIsPlaying(false);
    setHookText(activeClip?.hook || "");
    setDownloadUrl("");
    setExportMsg("");

    const mapped = normalizedInitialSubs
      .filter((s) => s.end > clipStart && s.start < clipEnd)
      .map((s, i) => ({
        id: `sub-${i}`,
        start: Number(Math.max(0, s.start - clipStart).toFixed(2)),
        end: Number(Math.min(baseDuration, s.end - clipStart).toFixed(2)),
        text: s.text,
      }));
    setSubtitles(mapped);
  }, [selectedClipIndex, clipStart, clipEnd, baseDuration, normalizedInitialSubs, activeClip]);

  const totalDuration = useMemo(() => {
    const sum = segments.reduce((acc, seg) => acc + Math.max(0.2, seg.end - seg.start), 0);
    return Math.max(0.5, Number(sum.toFixed(2)));
  }, [segments]);

  const mapPlayheadToSource = (t: number): number => {
    let elapsed = 0;
    for (const seg of segments) {
      const len = Math.max(0.2, seg.end - seg.start);
      if (t <= elapsed + len) {
        return seg.start + (t - elapsed);
      }
      elapsed += len;
    }
    const last = segments[segments.length - 1];
    return last ? last.end : clipStart;
  };

  const syncVideoElements = (targetTimelineSec: number) => {
    const srcTime = mapPlayheadToSource(targetTimelineSec);
    [topVideoRef.current, botVideoRef.current, singleVideoRef.current].forEach((v) => {
      if (v && Math.abs(v.currentTime - srcTime) > 0.18) {
        try {
          v.currentTime = srcTime;
        } catch {}
      }
    });
  };

  useEffect(() => {
    if (!isPlaying) return;
    const interval = setInterval(() => {
      setPlayhead((prev) => {
        const next = prev + 0.1;
        if (next >= totalDuration) {
          setIsPlaying(false);
          syncVideoElements(0);
          return 0;
        }
        syncVideoElements(next);
        return Number(next.toFixed(2));
      });
    }, 100);
    return () => clearInterval(interval);
  }, [isPlaying, totalDuration, segments]);

  const togglePlay = () => {
    if (!isPlaying) {
      syncVideoElements(playhead);
      [topVideoRef.current, botVideoRef.current, singleVideoRef.current].forEach((v) => {
        if (v) {
          v.muted = v !== topVideoRef.current && v !== singleVideoRef.current;
          v.volume = origVolume;
          v.play().catch(() => {});
        }
      });
      setIsPlaying(true);
    } else {
      [topVideoRef.current, botVideoRef.current, singleVideoRef.current].forEach((v) => v?.pause());
      setIsPlaying(false);
    }
  };

  const handleScrub = (sec: number) => {
    const clamped = Math.max(0, Math.min(totalDuration, Number(sec.toFixed(2))));
    setPlayhead(clamped);
    syncVideoElements(clamped);
  };

  const handleSplitAtPlayhead = () => {
    let elapsed = 0;
    for (let i = 0; i < segments.length; i++) {
      const seg = segments[i];
      const len = seg.end - seg.start;
      if (playhead > elapsed + 0.25 && playhead < elapsed + len - 0.25) {
        const splitSrcTime = Number((seg.start + (playhead - elapsed)).toFixed(2));
        const leftSeg: VideoSegment = { id: `seg-${Date.now()}-a`, start: seg.start, end: splitSrcTime };
        const rightSeg: VideoSegment = { id: `seg-${Date.now()}-b`, start: splitSrcTime, end: seg.end };
        const next = [...segments];
        next.splice(i, 1, leftSeg, rightSeg);
        setSegments(next);
        setSelectedSegId(rightSeg.id);
        setSelectedItem({ kind: "segment", id: rightSeg.id });
        return;
      }
      elapsed += len;
    }
  };

  const handleDeleteSegment = (segId: string) => {
    if (segments.length <= 1) return;
    const next = segments.filter((s) => s.id !== segId);
    setSegments(next);
    setSelectedSegId(next[0].id);
    setSelectedItem(null);
    handleScrub(0);
  };

  const handleAddText = () => {
    const start = Number(playhead.toFixed(2));
    const end = Number(Math.min(totalDuration, start + 4).toFixed(2));
    const item: TextOverlayItem = {
      id: `txt-${Date.now()}`,
      text: newTextValue.trim() || "TEKS BARU",
      start,
      end: Math.max(start + 0.5, end),
      x: 50,
      y: 22,
      fontSize: 22,
      color: "#ffffff",
      bg: "#dc2626",
    };
    setTexts((prev) => [...prev, item]);
    setSelectedItem({ kind: "text", id: item.id });
  };

  const handleAddSticker = (label: string) => {
    const start = Number(playhead.toFixed(2));
    const end = Number(Math.min(totalDuration, start + 3.5).toFixed(2));
    const item: StickerItem = {
      id: `stk-${Date.now()}`,
      label,
      start,
      end: Math.max(start + 0.5, end),
      x: 50,
      y: 55,
    };
    setStickers((prev) => [...prev, item]);
    setSelectedItem({ kind: "sticker", id: item.id });
  };

  const handleAddSubtitle = () => {
    const start = Number(playhead.toFixed(2));
    const end = Number(Math.min(totalDuration, start + 2.5).toFixed(2));
    const item: SubItem = {
      id: `sub-${Date.now()}`,
      start,
      end: Math.max(start + 0.4, end),
      text: "Tulis subtitle di sini",
    };
    setSubtitles((prev) => [...prev, item].sort((a, b) => a.start - b.start));
    setSelectedItem({ kind: "subtitle", id: item.id });
  };

  const handleUploadAudio = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    try {
      const res = await fetch(`${apiBase}/api/nle/upload-audio`, { method: "POST", body: fd });
      const data = await res.json();
      if (data?.audio_id) {
        setAudioId(data.audio_id);
        setAudioName(file.name);
      }
    } catch {
      setExportMsg("Gagal mengunggah file audio.");
    }
  };

  const handleExportMp4 = async () => {
    if (!resolvedVideoId) {
      setExportMsg("Video ID tidak ditemukan. Silakan muat ulang proyek.");
      return;
    }
    setExporting(true);
    setExportMsg("Merender video MP4 (1080×1920)...");
    setDownloadUrl("");
    try {
      const res = await fetch(`${apiBase}/api/nle/export`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          video_id: resolvedVideoId,
          segments: segments.map((s) => ({ start: s.start, end: s.end })),
          layout,
          cam_position: camPosition,
          cam_zoom: camZoom,
          cam_x: camX,
          cam_y: camY,
          hook_text: hookText,
          watermark,
          subtitles: showSubtitles ? subtitles : [],
          texts,
          stickers,
          sub_y: subY,
          filter_name: filterId,
          audio_id: audioId || null,
          music_volume: musicVolume,
          orig_volume: origVolume,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data?.detail || "Gagal export MP4");
      const fullUrl = data.download_url.startsWith("http")
        ? data.download_url
        : `${apiBase}${data.download_url}`;
      setDownloadUrl(fullUrl);
      setExportMsg("Export MP4 selesai!");
    } catch (err: any) {
      setExportMsg(err?.message || "Terjadi kesalahan saat render MP4.");
    } finally {
      setExporting(false);
    }
  };

  const activeFilterCss = FILTERS.find((f) => f.id === filterId)?.css || "none";
  const activeSubtitle = showSubtitles
    ? subtitles.find((s) => playhead >= s.start && playhead <= s.end)
    : null;
  const activeTexts = texts.filter((t) => playhead >= t.start && playhead <= t.end);
  const activeStickers = stickers.filter((s) => playhead >= s.start && playhead <= s.end);

  const selectedTextObj =
    selectedItem?.kind === "text" ? texts.find((t) => t.id === selectedItem.id) : null;
  const selectedStickerObj =
    selectedItem?.kind === "sticker" ? stickers.find((s) => s.id === selectedItem.id) : null;
  const selectedSubObj =
    selectedItem?.kind === "subtitle" ? subtitles.find((s) => s.id === selectedItem.id) : null;

  return (
    <div className="fixed inset-0 z-50 flex flex-col bg-[#0d0f12] text-zinc-100 select-none">
      {/* HEADER ATAS */}
      <header className="flex h-12 shrink-0 items-center justify-between border-b border-zinc-800 bg-[#14171c] px-4">
        <div className="flex items-center gap-3">
          <button
            onClick={onBack}
            className="flex items-center gap-1.5 rounded-lg bg-zinc-800/90 px-3 py-1.5 text-xs font-medium text-zinc-200 hover:bg-zinc-700"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Daftar Klip
          </button>
          <select
            value={selectedClipIndex}
            onChange={(e) => onSelectClipIndex(Number(e.target.value))}
            className="rounded-lg border border-zinc-700 bg-zinc-900 px-2.5 py-1 text-xs text-zinc-200"
          >
            {(clips || []).map((c, idx) => (
              <option key={idx} value={idx}>
                #{idx + 1} • {c.title || `Klip ${idx + 1}`}
              </option>
            ))}
          </select>
          <span className="hidden text-xs text-zinc-400 md:inline">
            {layout === "split" ? "Split-Cam (35% Facecam : 65% Gameplay)" : "Single Frame 9:16"} • 1080×1920
          </span>
        </div>

        <div className="flex items-center gap-2.5">
          {exportMsg && <span className="text-xs text-cyan-400">{exportMsg}</span>}
          {downloadUrl && (
            <a
              href={downloadUrl}
              download
              target="_blank"
              rel="noreferrer"
              className="flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500"
            >
              <Check className="h-3.5 w-3.5" />
              Unduh MP4
            </a>
          )}
          <button
            onClick={handleExportMp4}
            disabled={exporting}
            className="flex items-center gap-1.5 rounded-lg bg-cyan-500 px-4 py-1.5 text-xs font-bold text-zinc-950 hover:bg-cyan-400 disabled:opacity-50"
          >
            <Download className="h-3.5 w-3.5" />
            {exporting ? "Rendering..." : "Export MP4"}
          </button>
          <button
            onClick={onNewProject}
            className="rounded-lg border border-zinc-700 px-2.5 py-1.5 text-xs text-zinc-300 hover:bg-zinc-800"
          >
            + Proyek Baru
          </button>
        </div>
      </header>

      {/* AREA KERJA ATAS: PANEL KIRI | PLAYER TENGAH | DETAILS KANAN */}
      <div className="flex min-h-0 flex-1 overflow-hidden">
        {/* PANEL KIRI: TAB ALAT CAPCUT-STYLE */}
        <div className="flex w-[340px] shrink-0 flex-col border-r border-zinc-800 bg-[#14171c]">
          <div className="grid grid-cols-7 border-b border-zinc-800 bg-[#101317] px-1 py-1.5 text-[10px]">
            {[
              { id: "media", label: "Media", icon: Film },
              { id: "audio", label: "Audio", icon: Music },
              { id: "text", label: "Text", icon: Type },
              { id: "stickers", label: "Stickers", icon: Smile },
              { id: "effects", label: "Effects", icon: Sparkles },
              { id: "captions", label: "Captions", icon: MessageSquare },
              { id: "adjust", label: "Adjust", icon: Sliders },
            ].map((tab) => {
              const Icon = tab.icon;
              const active = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id as any)}
                  className={`flex flex-col items-center gap-1 rounded-md py-1.5 transition ${
                    active
                      ? "bg-zinc-800 text-cyan-400 font-semibold"
                      : "text-zinc-400 hover:text-zinc-200"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  <span>{tab.label}</span>
                </button>
              );
            })}
          </div>

          <div className="flex-1 space-y-4 overflow-y-auto p-3.5 text-xs">
            {activeTab === "media" && (
              <>
                <div className="font-semibold text-zinc-200">Tata Letak Video</div>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    onClick={() => setLayout("split")}
                    className={`rounded-lg border p-2.5 text-left ${
                      layout === "split"
                        ? "border-cyan-500 bg-cyan-500/10 text-cyan-300"
                        : "border-zinc-800 bg-zinc-900 text-zinc-400"
                    }`}
                  >
                    <div className="font-semibold">Split-Cam 35:65</div>
                    <div className="text-[10px] opacity-80">35% Cam • 65% Game</div>
                  </button>
                  <button
                    onClick={() => setLayout("standard")}
                    className={`rounded-lg border p-2.5 text-left ${
                      layout === "standard"
                        ? "border-cyan-500 bg-cyan-500/10 text-cyan-300"
                        : "border-zinc-800 bg-zinc-900 text-zinc-400"
                    }`}
                  >
                    <div className="font-semibold">Single Frame</div>
                    <div className="text-[10px] opacity-80">Full 9:16 Tengah</div>
                  </button>
                </div>

                {layout === "split" && (
                  <>
                    <div>
                      <label className="mb-1 block text-zinc-400">Susunan Kamera</label>
                      <select
                        value={camPosition}
                        onChange={(e) => setCamPosition(e.target.value as any)}
                        className="w-full rounded-lg border border-zinc-700 bg-zinc-900 px-2.5 py-2 text-zinc-100"
                      >
                        <option value="top">Facecam Atas (35%) • Gameplay Bawah (65%)</option>
                        <option value="bottom">Gameplay Atas (65%) • Facecam Bawah (35%)</option>
                      </select>
                    </div>

                    <div>
                      <label className="mb-1.5 block text-zinc-400">Preset Posisi Facecam</label>
                      <div className="grid grid-cols-2 gap-1.5">
                        {[
                          { label: "Kanan Bawah", x: 0.88, y: 0.88 },
                          { label: "Kiri Bawah", x: 0.12, y: 0.88 },
                          { label: "Kanan Atas", x: 0.88, y: 0.15 },
                          { label: "Kiri Atas", x: 0.12, y: 0.15 },
                        ].map((p) => (
                          <button
                            key={p.label}
                            onClick={() => {
                              setCamX(p.x);
                              setCamY(p.y);
                            }}
                            className="rounded-md border border-zinc-800 bg-zinc-900 py-1.5 text-zinc-300 hover:border-cyan-500"
                          >
                            {p.label}
                          </button>
                        ))}
                      </div>
                    </div>
                  </>
                )}
              </>
            )}

            {activeTab === "audio" && (
              <>
                <div className="font-semibold text-zinc-200">Musik Latar & Volume</div>
                <input
                  ref={audioInputRef}
                  type="file"
                  accept="audio/*"
                  onChange={handleUploadAudio}
                  className="hidden"
                />
                <button
                  onClick={() => audioInputRef.current?.click()}
                  className="flex w-full items-center justify-center gap-2 rounded-lg border border-dashed border-zinc-700 bg-zinc-900/80 py-4 text-zinc-200 hover:border-cyan-500"
                >
                  <Upload className="h-4 w-4 text-cyan-400" />
                  <span>{audioName ? `Musik: ${audioName}` : "Upload BGM / Soundtrack (MP3/WAV)"}</span>
                </button>

                <div className="space-y-3 pt-2">
                  <div>
                    <div className="mb-1 flex justify-between text-zinc-400">
                      <span>Volume Suara Asli</span>
                      <span>{Math.round(origVolume * 100)}%</span>
                    </div>
                    <input
                      type="range"
                      min={0}
                      max={1.5}
                      step={0.05}
                      value={origVolume}
                      onChange={(e) => setOrigVolume(Number(e.target.value))}
                      className="w-full accent-cyan-400"
                    />
                  </div>
                  <div>
                    <div className="mb-1 flex justify-between text-zinc-400">
                      <span>Volume Musik Latar</span>
                      <span>{Math.round(musicVolume * 100)}%</span>
                    </div>
                    <input
                      type="range"
                      min={0}
                      max={1}
                      step={0.05}
                      value={musicVolume}
                      onChange={(e) => setMusicVolume(Number(e.target.value))}
                      className="w-full accent-cyan-400"
                    />
                  </div>
                </div>
              </>
            )}

            {activeTab === "text" && (
              <>
                <div>
                  <label className="mb-1 block font-semibold text-zinc-200">
                    Banner Hook (Garis Batas Split-Cam)
                  </label>
                  <input
                    type="text"
                    value={hookText}
                    onChange={(e) => setHookText(e.target.value)}
                    placeholder="Contoh: DETIK-DETIK MENEGANGKAN!"
                    className="w-full rounded-lg border border-zinc-700 bg-zinc-900 px-2.5 py-2 text-zinc-100"
                  />
                </div>

                <div className="border-t border-zinc-800 pt-3">
                  <label className="mb-1 block font-semibold text-zinc-200">
                    Tambah Teks Bebas di Timeline
                  </label>
                  <div className="flex gap-1.5">
                    <input
                      type="text"
                      value={newTextValue}
                      onChange={(e) => setNewTextValue(e.target.value)}
                      placeholder="Isi teks..."
                      className="flex-1 rounded-lg border border-zinc-700 bg-zinc-900 px-2.5 py-1.5 text-zinc-100"
                    />
                    <button
                      onClick={handleAddText}
                      className="flex items-center gap-1 rounded-lg bg-cyan-500 px-3 py-1.5 font-semibold text-zinc-950 hover:bg-cyan-400"
                    >
                      <Plus className="h-3.5 w-3.5" />
                      Tambah
                    </button>
                  </div>
                </div>

                <div className="space-y-1.5">
                  {texts.map((t) => (
                    <div
                      key={t.id}
                      onClick={() => setSelectedItem({ kind: "text", id: t.id })}
                      className={`flex items-center justify-between rounded-lg border p-2 cursor-pointer ${
                        selectedItem?.id === t.id
                          ? "border-cyan-500 bg-cyan-500/10"
                          : "border-zinc-800 bg-zinc-900"
                      }`}
                    >
                      <span className="truncate font-medium">{t.text}</span>
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          setTexts((prev) => prev.filter((x) => x.id !== t.id));
                        }}
                        className="text-zinc-400 hover:text-rose-400"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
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
                    <button
                      key={st}
                      onClick={() => handleAddSticker(st)}
                      className="rounded-lg border border-zinc-800 bg-zinc-900 py-2.5 font-semibold text-zinc-100 hover:border-cyan-500 hover:bg-zinc-800"
                    >
                      {st}
                    </button>
                  ))}
                </div>
              </>
            )}

            {activeTab === "effects" && (
              <>
                <div className="font-semibold text-zinc-200">Filter & Color Grading</div>
                <div className="grid grid-cols-2 gap-2">
                  {FILTERS.map((f) => (
                    <button
                      key={f.id}
                      onClick={() => setFilterId(f.id)}
                      className={`rounded-lg border p-2.5 text-left ${
                        filterId === f.id
                          ? "border-cyan-500 bg-cyan-500/10 text-cyan-300"
                          : "border-zinc-800 bg-zinc-900 text-zinc-300"
                      }`}
                    >
                      <div className="font-semibold">{f.label}</div>
                    </button>
                  ))}
                </div>
              </>
            )}

            {activeTab === "captions" && (
              <>
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-zinc-200">Subtitle Otomatis ({subtitles.length})</span>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => setShowSubtitles(!showSubtitles)}
                      className="rounded bg-zinc-800 px-2 py-1 text-[11px] text-zinc-300"
                    >
                      {showSubtitles ? "Sembunyikan" : "Tampilkan"}
                    </button>
                    <button
                      onClick={handleAddSubtitle}
                      className="flex items-center gap-1 rounded bg-cyan-500 px-2 py-1 text-[11px] font-semibold text-zinc-950"
                    >
                      <Plus className="h-3 w-3" /> Baris
                    </button>
                  </div>
                </div>

                <div className="space-y-2 max-h-[320px] overflow-y-auto pr-1">
                  {subtitles.map((s) => (
                    <div
                      key={s.id}
                      onClick={() => {
                        handleScrub(s.start + 0.05);
                        setSelectedItem({ kind: "subtitle", id: s.id });
                      }}
                      className={`rounded-lg border p-2 ${
                        selectedItem?.id === s.id
                          ? "border-cyan-500 bg-cyan-500/10"
                          : "border-zinc-800 bg-zinc-900"
                      }`}
                    >
                      <div className="mb-1 flex items-center justify-between text-[10px] text-zinc-400">
                        <span>
                          {fmtTime(s.start)} - {fmtTime(s.end)}
                        </span>
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            setSubtitles((prev) => prev.filter((x) => x.id !== s.id));
                          }}
                          className="hover:text-rose-400"
                        >
                          <Trash2 className="h-3 w-3" />
                        </button>
                      </div>
                      <input
                        type="text"
                        value={s.text}
                        onChange={(e) =>
                          setSubtitles((prev) =>
                            prev.map((x) => (x.id === s.id ? { ...x, text: e.target.value } : x))
                          )
                        }
                        className="w-full rounded bg-zinc-950 px-2 py-1 text-xs text-zinc-100"
                      />
                    </div>
                  ))}
                </div>
              </>
            )}

            {activeTab === "adjust" && (
              <div className="space-y-3">
                <div className="font-semibold text-zinc-200">Penyesuaian Kamera & Watermark</div>
                <div>
                  <div className="mb-1 flex justify-between text-zinc-400">
                    <span>Zoom Facecam</span>
                    <span>{(1 / Math.max(0.3, camZoom)).toFixed(1)}x</span>
                  </div>
                  <input
                    type="range"
                    min={0.3}
                    max={0.8}
                    step={0.02}
                    value={camZoom}
                    onChange={(e) => setCamZoom(Number(e.target.value))}
                    className="w-full accent-cyan-400"
                  />
                </div>
                <div>
                  <div className="mb-1 flex justify-between text-zinc-400">
                    <span>Geser Kamera Horizontal (X)</span>
                    <span>{Math.round(camX * 100)}%</span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={1}
                    step={0.02}
                    value={camX}
                    onChange={(e) => setCamX(Number(e.target.value))}
                    className="w-full accent-cyan-400"
                  />
                </div>
                <div>
                  <div className="mb-1 flex justify-between text-zinc-400">
                    <span>Geser Kamera Vertikal (Y)</span>
                    <span>{Math.round(camY * 100)}%</span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={1}
                    step={0.02}
                    value={camY}
                    onChange={(e) => setCamY(Number(e.target.value))}
                    className="w-full accent-cyan-400"
                  />
                </div>
                <div>
                  <div className="mb-1 flex justify-between text-zinc-400">
                    <span>Posisi Vertikal Subtitle</span>
                    <span>{subY}%</span>
                  </div>
                  <input
                    type="range"
                    min={15}
                    max={85}
                    step={1}
                    value={subY}
                    onChange={(e) => setSubY(Number(e.target.value))}
                    className="w-full accent-cyan-400"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-zinc-400">Watermark</label>
                  <input
                    type="text"
                    value={watermark}
                    onChange={(e) => setWatermark(e.target.value)}
                    className="w-full rounded-lg border border-zinc-700 bg-zinc-900 px-2.5 py-1.5 text-zinc-100"
                  />
                </div>
              </div>
            )}
          </div>
        </div>

        {/* PANEL TENGAH: PLAYER - TIMELINE 01 */}
        <div className="flex min-w-0 flex-1 flex-col bg-[#0a0c0f]">
          <div className="flex h-8 items-center justify-between border-b border-zinc-800/80 px-4 text-[11px] text-zinc-400">
            <span>Player - Timeline 01</span>
            <span>9:16 Vertical (1080×1920)</span>
          </div>

          <div className="flex min-h-0 flex-1 items-center justify-center p-3">
            <div className="relative aspect-[9/16] h-full max-h-[420px] overflow-hidden rounded-xl border border-zinc-700/80 bg-black shadow-2xl">
              {videoSrc ? (
                layout === "split" ? (
                  <div className="flex h-full w-full flex-col">
                    <div
                      className={`relative w-full overflow-hidden ${
                        camPosition === "top" ? "h-[35%]" : "h-[65%]"
                      }`}
                    >
                      <video
                        ref={topVideoRef}
                        src={videoSrc}
                        playsInline
                        preload="auto"
                        style={{
                          filter: activeFilterCss,
                          transform:
                            camPosition === "top"
                              ? `scale(${(1 / Math.max(0.3, camZoom)).toFixed(2)})`
                              : "scale(1.08)",
                          transformOrigin:
                            camPosition === "top"
                              ? `${Math.round(camX * 100)}% ${Math.round(camY * 100)}%`
                              : "50% 50%",
                        }}
                        className="h-full w-full object-cover"
                      />
                    </div>
                    <div
                      className={`relative w-full overflow-hidden border-t border-white/15 ${
                        camPosition === "top" ? "h-[65%]" : "h-[35%]"
                      }`}
                    >
                      <video
                        ref={botVideoRef}
                        src={videoSrc}
                        playsInline
                        muted
                        preload="auto"
                        style={{
                          filter: activeFilterCss,
                          transform:
                            camPosition === "bottom"
                              ? `scale(${(1 / Math.max(0.3, camZoom)).toFixed(2)})`
                              : "scale(1.08)",
                          transformOrigin:
                            camPosition === "bottom"
                              ? `${Math.round(camX * 100)}% ${Math.round(camY * 100)}%`
                              : "50% 50%",
                        }}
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
                    style={{ filter: activeFilterCss }}
                    className="h-full w-full object-cover"
                  />
                )
              ) : (
                <div className="flex h-full items-center justify-center p-4 text-center text-xs text-zinc-500">
                  Video sumber belum dimuat
                </div>
              )}

              {watermark && (
                <div className="pointer-events-none absolute left-2.5 top-2.5 rounded bg-black/45 px-1.5 py-0.5 text-[10px] font-bold text-white/90">
                  {watermark}
                </div>
              )}

              {hookText && (
                <div
                  style={{ top: layout === "split" ? (camPosition === "top" ? "35%" : "65%") : "16%" }}
                  className="pointer-events-none absolute left-1/2 z-20 w-[90%] -translate-x-1/2 -translate-y-1/2 rounded-md bg-amber-400 px-2.5 py-1 text-center text-[11px] font-black uppercase tracking-tight text-zinc-950 shadow-lg"
                >
                  {hookText}
                </div>
              )}

              {activeTexts.map((t) => (
                <div
                  key={t.id}
                  onClick={() => setSelectedItem({ kind: "text", id: t.id })}
                  style={{
                    left: `${t.x}%`,
                    top: `${t.y}%`,
                    color: t.color,
                    backgroundColor: t.bg,
                  }}
                  className="absolute z-20 -translate-x-1/2 -translate-y-1/2 cursor-pointer rounded px-2 py-0.5 text-center text-xs font-extrabold shadow"
                >
                  {t.text}
                </div>
              ))}

              {activeStickers.map((s) => (
                <div
                  key={s.id}
                  onClick={() => setSelectedItem({ kind: "sticker", id: s.id })}
                  style={{ left: `${s.x}%`, top: `${s.y}%` }}
                  className="absolute z-20 -translate-x-1/2 -translate-y-1/2 cursor-pointer rounded-full bg-zinc-950/85 px-2.5 py-1 text-xs font-black text-amber-300 ring-1 ring-amber-400/60 shadow-lg"
                >
                  {s.label}
                </div>
              ))}

              {activeSubtitle && (
                <div
                  style={{ top: `${subY}%` }}
                  className="pointer-events-none absolute left-1/2 z-20 w-[88%] -translate-x-1/2 text-center"
                >
                  <span className="inline-block rounded bg-black/70 px-2 py-0.5 text-xs font-extrabold uppercase text-amber-300 drop-shadow">
                    {activeSubtitle.text}
                  </span>
                </div>
              )}
            </div>
          </div>

          <div className="flex h-10 items-center justify-between border-t border-zinc-800/80 bg-[#12151a] px-4 text-xs">
            <div className="font-mono text-[11px] text-cyan-400">
              {fmtTime(playhead)} <span className="text-zinc-500">/ {fmtTime(totalDuration)}</span>
            </div>
            <div className="flex items-center gap-3">
              <button
                onClick={() => handleScrub(playhead - 2)}
                className="text-zinc-400 hover:text-white"
                title="Mundur 2 detik"
              >
                <SkipBack className="h-4 w-4" />
              </button>
              <button
                onClick={togglePlay}
                className="flex h-7 w-7 items-center justify-center rounded-full bg-cyan-500 text-zinc-950 hover:bg-cyan-400"
              >
                {isPlaying ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5 ml-0.5" />}
              </button>
              <button
                onClick={() => handleScrub(playhead + 2)}
                className="text-zinc-400 hover:text-white"
                title="Maju 2 detik"
              >
                <SkipForward className="h-4 w-4" />
              </button>
            </div>
            <div className="text-[11px] text-zinc-400">30.00fps</div>
          </div>
        </div>

        {/* PANEL KANAN: DETAILS & INSPECTOR */}
        <div className="hidden w-[290px] shrink-0 flex-col border-l border-zinc-800 bg-[#14171c] lg:flex">
          <div className="flex h-8 items-center border-b border-zinc-800 px-3.5 text-xs font-semibold text-cyan-400">
            Details & Inspector
          </div>
          <div className="flex-1 space-y-3 overflow-y-auto p-3.5 text-xs">
            {selectedTextObj ? (
              <div className="space-y-3">
                <div className="font-semibold text-zinc-200">Edit Teks Terpilih</div>
                <input
                  type="text"
                  value={selectedTextObj.text}
                  onChange={(e) =>
                    setTexts((prev) =>
                      prev.map((t) => (t.id === selectedTextObj.id ? { ...t, text: e.target.value } : t))
                    )
                  }
                  className="w-full rounded border border-zinc-700 bg-zinc-900 px-2.5 py-1.5"
                />
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="text-[10px] text-zinc-400">Mulai (dtk)</label>
                    <input
                      type="number"
                      step={0.1}
                      value={selectedTextObj.start}
                      onChange={(e) =>
                        setTexts((prev) =>
                          prev.map((t) =>
                            t.id === selectedTextObj.id ? { ...t, start: Number(e.target.value) } : t
                          )
                        )
                      }
                      className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1"
                    />
                  </div>
                  <div>
                    <label className="text-[10px] text-zinc-400">Selesai (dtk)</label>
                    <input
                      type="number"
                      step={0.1}
                      value={selectedTextObj.end}
                      onChange={(e) =>
                        setTexts((prev) =>
                          prev.map((t) =>
                            t.id === selectedTextObj.id ? { ...t, end: Number(e.target.value) } : t
                          )
                        )
                      }
                      className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1"
                    />
                  </div>
                </div>
                <div>
                  <label className="text-[10px] text-zinc-400">Posisi X ({selectedTextObj.x}%)</label>
                  <input
                    type="range"
                    min={10}
                    max={90}
                    value={selectedTextObj.x}
                    onChange={(e) =>
                      setTexts((prev) =>
                        prev.map((t) =>
                          t.id === selectedTextObj.id ? { ...t, x: Number(e.target.value) } : t
                        )
                      )
                    }
                    className="w-full accent-cyan-400"
                  />
                </div>
                <div>
                  <label className="text-[10px] text-zinc-400">Posisi Y ({selectedTextObj.y}%)</label>
                  <input
                    type="range"
                    min={8}
                    max={92}
                    value={selectedTextObj.y}
                    onChange={(e) =>
                      setTexts((prev) =>
                        prev.map((t) =>
                          t.id === selectedTextObj.id ? { ...t, y: Number(e.target.value) } : t
                        )
                      )
                    }
                    className="w-full accent-cyan-400"
                  />
                </div>
              </div>
            ) : selectedStickerObj ? (
              <div className="space-y-3">
                <div className="font-semibold text-zinc-200">Edit Sticker ({selectedStickerObj.label})</div>
                <div>
                  <label className="text-[10px] text-zinc-400">Posisi X ({selectedStickerObj.x}%)</label>
                  <input
                    type="range"
                    min={10}
                    max={90}
                    value={selectedStickerObj.x}
                    onChange={(e) =>
                      setStickers((prev) =>
                        prev.map((s) =>
                          s.id === selectedStickerObj.id ? { ...s, x: Number(e.target.value) } : s
                        )
                      )
                    }
                    className="w-full accent-cyan-400"
                  />
                </div>
                <div>
                  <label className="text-[10px] text-zinc-400">Posisi Y ({selectedStickerObj.y}%)</label>
                  <input
                    type="range"
                    min={10}
                    max={90}
                    value={selectedStickerObj.y}
                    onChange={(e) =>
                      setStickers((prev) =>
                        prev.map((s) =>
                          s.id === selectedStickerObj.id ? { ...s, y: Number(e.target.value) } : s
                        )
                      )
                    }
                    className="w-full accent-cyan-400"
                  />
                </div>
                <button
                  onClick={() => {
                    setStickers((prev) => prev.filter((s) => s.id !== selectedStickerObj.id));
                    setSelectedItem(null);
                  }}
                  className="w-full rounded bg-rose-600/20 py-1.5 text-rose-400 hover:bg-rose-600/30"
                >
                  Hapus Sticker
                </button>
              </div>
            ) : selectedSubObj ? (
              <div className="space-y-3">
                <div className="font-semibold text-zinc-200">Edit Baris Subtitle</div>
                <textarea
                  rows={3}
                  value={selectedSubObj.text}
                  onChange={(e) =>
                    setSubtitles((prev) =>
                      prev.map((s) => (s.id === selectedSubObj.id ? { ...s, text: e.target.value } : s))
                    )
                  }
                  className="w-full rounded border border-zinc-700 bg-zinc-900 p-2"
                />
              </div>
            ) : (
              <div className="space-y-2.5 text-zinc-400">
                <div className="flex justify-between">
                  <span>Nama Klip</span>
                  <span className="font-medium text-zinc-200 truncate max-w-[140px]">
                    {activeClip?.title || `Klip #${selectedClipIndex + 1}`}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span>Aspect Ratio</span>
                  <span className="text-zinc-200">9:16 Vertical</span>
                </div>
                <div className="flex justify-between">
                  <span>Resolusi</span>
                  <span className="text-zinc-200">1080 × 1920 px</span>
                </div>
                <div className="flex justify-between">
                  <span>Rasio Split-Cam</span>
                  <span className="text-cyan-400">35% Cam : 65% Game</span>
                </div>
                <div className="flex justify-between">
                  <span>Jumlah Potongan</span>
                  <span className="text-zinc-200">{segments.length} segmen</span>
                </div>
                <div className="flex justify-between">
                  <span>Durasi Total</span>
                  <span className="text-zinc-200">{totalDuration.toFixed(1)} detik</span>
                </div>
                <div className="mt-4 rounded-lg border border-zinc-800 bg-zinc-900/70 p-2.5 text-[11px] text-zinc-400">
                  Klik segmen video, teks, sticker, atau subtitle pada timeline di bawah untuk mengedit detailnya di panel ini.
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* TIMELINE MULTI-TRACK BAWAH */}
      <div className="flex h-[225px] shrink-0 flex-col border-t border-zinc-800 bg-[#12151a]">
        <div className="flex h-9 items-center justify-between border-b border-zinc-800 px-3 text-xs">
          <div className="flex items-center gap-2">
            <button
              onClick={handleSplitAtPlayhead}
              className="flex items-center gap-1.5 rounded bg-zinc-800 px-2.5 py-1 font-medium text-zinc-100 hover:bg-cyan-500 hover:text-zinc-950"
              title="Potong video tepat di garis playhead"
            >
              <Scissors className="h-3.5 w-3.5" />
              Potong (Split)
            </button>
            <button
              onClick={() => handleDeleteSegment(selectedSegId)}
              disabled={segments.length <= 1}
              className="flex items-center gap-1.5 rounded bg-zinc-800 px-2.5 py-1 text-zinc-200 hover:bg-rose-600 hover:text-white disabled:opacity-40"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Hapus Potongan
            </button>
            <button
              onClick={handleAddText}
              className="flex items-center gap-1 rounded bg-zinc-800/80 px-2 py-1 text-zinc-300 hover:bg-zinc-700"
            >
              <Type className="h-3.5 w-3.5 text-amber-400" />
              + Teks
            </button>
            <button
              onClick={() => handleAddSticker("🔥 VIRAL")}
              className="flex items-center gap-1 rounded bg-zinc-800/80 px-2 py-1 text-zinc-300 hover:bg-zinc-700"
            >
              <Smile className="h-3.5 w-3.5 text-pink-400" />
              + Sticker
            </button>
            <button
              onClick={() => {
                setSegments([{ id: "seg-1", start: clipStart, end: clipEnd }]);
                setSelectedSegId("seg-1");
                handleScrub(0);
              }}
              className="flex items-center gap-1 rounded bg-zinc-800/80 px-2 py-1 text-zinc-400 hover:text-white"
            >
              <RotateCcw className="h-3 w-3" />
              Reset
            </button>
          </div>

          <div className="flex items-center gap-2 text-[11px] text-zinc-400">
            <span>Zoom</span>
            <input
              type="range"
              min={8}
              max={36}
              value={zoomPx}
              onChange={(e) => setZoomPx(Number(e.target.value))}
              className="w-24 accent-cyan-400"
            />
          </div>
        </div>

        <div className="relative flex-1 overflow-x-auto overflow-y-hidden px-4 py-2">
          <div
            style={{ width: `${Math.max(760, totalDuration * zoomPx + 120)}px` }}
            className="relative h-full space-y-1.5"
          >
            <div
              onClick={(e) => {
                const rect = e.currentTarget.getBoundingClientRect();
                handleScrub((e.clientX - rect.left) / zoomPx);
              }}
              className="relative h-5 cursor-pointer border-b border-zinc-800 text-[10px] text-zinc-500"
            >
              {Array.from({ length: Math.ceil(totalDuration) + 1 }).map((_, sec) => (
                <div
                  key={sec}
                  style={{ left: `${sec * zoomPx}px` }}
                  className="absolute top-0 flex flex-col items-start"
                >
                  <div className="h-2 w-px bg-zinc-700" />
                  {sec % 2 === 0 && <span>{sec}s</span>}
                </div>
              ))}
            </div>

            <div className="relative h-7 rounded bg-zinc-900/70">
              <span className="pointer-events-none absolute left-1.5 top-1.5 z-10 text-[9px] font-bold text-amber-400/80">
                T • TEKS & STICKER
              </span>
              {texts.map((t) => (
                <div
                  key={t.id}
                  onClick={() => {
                    handleScrub(t.start);
                    setSelectedItem({ kind: "text", id: t.id });
                  }}
                  style={{
                    left: `${t.start * zoomPx}px`,
                    width: `${Math.max(24, (t.end - t.start) * zoomPx)}px`,
                  }}
                  className={`absolute top-1 h-5 cursor-pointer truncate rounded px-1.5 text-[10px] font-semibold leading-5 ${
                    selectedItem?.id === t.id
                      ? "bg-amber-400 text-zinc-950"
                      : "bg-amber-500/30 text-amber-200 border border-amber-500/50"
                  }`}
                >
                  {t.text}
                </div>
              ))}
              {stickers.map((s) => (
                <div
                  key={s.id}
                  onClick={() => {
                    handleScrub(s.start);
                    setSelectedItem({ kind: "sticker", id: s.id });
                  }}
                  style={{
                    left: `${s.start * zoomPx}px`,
                    width: `${Math.max(24, (s.end - s.start) * zoomPx)}px`,
                  }}
                  className="absolute top-1 h-5 cursor-pointer truncate rounded border border-pink-500/60 bg-pink-500/30 px-1.5 text-[10px] font-semibold leading-5 text-pink-200"
                >
                  {s.label}
                </div>
              ))}
            </div>

            <div className="relative h-7 rounded bg-zinc-900/70">
              <span className="pointer-events-none absolute left-1.5 top-1.5 z-10 text-[9px] font-bold text-purple-400/80">
                CC • SUBTITLE
              </span>
              {showSubtitles &&
                subtitles.map((s) => (
                  <div
                    key={s.id}
                    onClick={() => {
                      handleScrub(s.start + 0.05);
                      setSelectedItem({ kind: "subtitle", id: s.id });
                    }}
                    style={{
                      left: `${s.start * zoomPx}px`,
                      width: `${Math.max(16, (s.end - s.start) * zoomPx)}px`,
                    }}
                    className={`absolute top-1 h-5 cursor-pointer truncate rounded px-1 text-[10px] leading-5 ${
                      selectedItem?.id === s.id
                        ? "bg-purple-400 text-zinc-950 font-semibold"
                        : "bg-purple-500/25 text-purple-200 border border-purple-500/40"
                    }`}
                  >
                    {s.text}
                  </div>
                ))}
            </div>

            <div className="relative flex h-10 items-center rounded bg-zinc-900/90">
              {segments.map((seg, idx) => {
                const dur = Math.max(0.2, seg.end - seg.start);
                const isSel = seg.id === selectedSegId;
                return (
                  <div
                    key={seg.id}
                    onClick={() => {
                      setSelectedSegId(seg.id);
                      setSelectedItem({ kind: "segment", id: seg.id });
                    }}
                    style={{ width: `${dur * zoomPx}px` }}
                    className={`flex h-8 shrink-0 cursor-pointer items-center justify-between overflow-hidden rounded border px-2 text-[11px] font-semibold transition ${
                      isSel
                        ? "border-cyan-400 bg-cyan-500/25 text-cyan-100"
                        : "border-zinc-700 bg-zinc-800 text-zinc-300 hover:border-zinc-500"
                    }`}
                  >
                    <span className="truncate">
                      V{idx + 1} ({dur.toFixed(1)}s)
                    </span>
                  </div>
                );
              })}
            </div>

            <div className="relative h-7 rounded bg-zinc-900/70">
              <div
                style={{ width: `${totalDuration * zoomPx}px` }}
                className="flex h-full items-center gap-1.5 rounded border border-emerald-500/40 bg-emerald-500/15 px-2 text-[10px] text-emerald-300"
              >
                <Volume2 className="h-3 w-3 shrink-0" />
                <span className="truncate">
                  Audio Asli ({Math.round(origVolume * 100)}%)
                  {audioName ? ` + BGM: ${audioName} (${Math.round(musicVolume * 100)}%)` : ""}
                </span>
              </div>
            </div>

            <div
              style={{ left: `${playhead * zoomPx}px` }}
              className="pointer-events-none absolute bottom-0 top-0 z-30 w-0.5 bg-cyan-400 shadow-[0_0_8px_#22d3ee]"
            >
              <div className="-ml-1.5 h-3 w-3.5 rounded-b bg-cyan-400" />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
'''

Path(r"D:\CLIP\app\components\NleVideoEditor.tsx").write_text(tsx_code, encoding="utf-8")
print("[OK 2/3] Studio NLE CapCut-Style berhasil ditulis ke NleVideoEditor.tsx!")
