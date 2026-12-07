from pathlib import Path

part1 = r'''"use client";
import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowLeft, Check, Download, Film, MessageSquare, Music, Pause, Play,
  Plus, RotateCcw, Scissors, SkipBack, SkipForward, Sliders, Smile,
  Sparkles, Trash2, Type, Upload, Volume2,
} from "lucide-react";

interface ClipItem {
  id?: string | number; video_id?: string; title?: string;
  start?: number; end?: number; hook?: string; segments?: any[]; subtitles?: any[];
}
interface VideoSegment { id: string; start: number; end: number; }
interface SubItem { id: string; start: number; end: number; text: string; }
interface TextOverlayItem {
  id: string; text: string; start: number; end: number;
  x: number; y: number; fontSize: number; color: string; bg: string;
}
interface StickerItem { id: string; label: string; start: number; end: number; x: number; y: number; }
interface NleVideoEditorProps {
  apiBase: string; videoId: string; aiClipUrl?: string; fallbackVideoUrl?: string;
  clips: ClipItem[]; selectedClipIndex: number; onSelectClipIndex: (index: number) => void;
  initialSubtitles: any; onBack: () => void; onNewProject: () => void;
}

const FILTERS = [
  { id: "none", label: "Original", css: "none" },
  { id: "cinema", label: "Cinema", css: "contrast(1.14) saturate(1.18) brightness(0.96)" },
  { id: "vivid", label: "Vivid Pop", css: "saturate(1.42) contrast(1.1) brightness(1.03)" },
  { id: "warm", label: "Warm Glow", css: "sepia(0.22) saturate(1.25) brightness(1.04)" },
  { id: "cool", label: "Cool Cyber", css: "hue-rotate(-14deg) saturate(1.2) contrast(1.08)" },
  { id: "bw", label: "Mono B&W", css: "grayscale(1) contrast(1.2)" },
];
const STICKER_PRESETS = ["🔥 VIRAL", "😱 OMG!", "💀 RIP", "⚡ CLUTCH", "😂 NGAKAK", "👀 LIHAT INI", "🎯 HEADSHOT", "🔔 SUBSCRIBE"];

function fmtTime(sec: number): string {
  const s = Math.max(0, sec);
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${(s % 60).toFixed(1).padStart(4, "0")}`;
}

export default function NleVideoEditor({
  apiBase, videoId, aiClipUrl, fallbackVideoUrl, clips, selectedClipIndex, onSelectClipIndex, initialSubtitles, onBack, onNewProject,
}: NleVideoEditorProps) {
  const activeClip = clips?.[selectedClipIndex] || clips?.[0] || { start: 0, end: 60, title: "Klip #1" };
  const clipStart = Number(activeClip?.start ?? 0);
  const clipEnd = Number(activeClip?.end ?? (clipStart + 60));
  const baseDuration = Math.max(1, clipEnd - clipStart);

  const [latestServerClip, setLatestServerClip] = useState<string>("");
  const [sourceMode, setSourceMode] = useState<"ai_clip" | "raw_split">("ai_clip");
  const [sourceOffset, setSourceOffset] = useState<number>(0);
  const [videoErr, setVideoErr] = useState<string>("");

  useEffect(() => {
    fetch(`${apiBase}/api/nle/latest-clip`)
      .then((r) => r.json())
      .then((d) => { if (d?.url) setLatestServerClip(`${apiBase}${d.url}`); })
      .catch(() => {});
  }, [apiBase]);

  const resolvedAiUrl = useMemo(() => {
    if (aiClipUrl && aiClipUrl.trim()) {
      return aiClipUrl.startsWith("http") || aiClipUrl.startsWith("blob:") ? aiClipUrl : `${apiBase}${aiClipUrl}`;
    }
    if (latestServerClip) return latestServerClip;
    return `${apiBase}/api/nle/source-video/latest_clip`;
  }, [aiClipUrl, latestServerClip, apiBase]);

  const resolvedRawUrl = useMemo(() => {
    if (fallbackVideoUrl && fallbackVideoUrl.trim()) {
      return fallbackVideoUrl.startsWith("http") || fallbackVideoUrl.startsWith("blob:") ? fallbackVideoUrl : `${apiBase}${fallbackVideoUrl}`;
    }
    const vid = String(videoId || activeClip?.video_id || "latest_raw").trim();
    return `${apiBase}/api/nle/source-video/${encodeURIComponent(vid)}`;
  }, [fallbackVideoUrl, videoId, activeClip, apiBase]);

  const videoSrc = sourceMode === "ai_clip" ? resolvedAiUrl : resolvedRawUrl;

  const [activeTab, setActiveTab] = useState<"media"|"audio"|"text"|"stickers"|"effects"|"captions"|"adjust">("media");
  const [camPosition, setCamPosition] = useState<"top" | "bottom">("top");
  const [camZoom, setCamZoom] = useState<number>(0.48);
  const [camX, setCamX] = useState<number>(0.85);
  const [camY, setCamY] = useState<number>(0.85);

  const [segments, setSegments] = useState<VideoSegment[]>([{ id: "seg-1", start: clipStart, end: clipEnd }]);
  const [selectedSegId, setSelectedSegId] = useState<string>("seg-1");
  const [playhead, setPlayhead] = useState<number>(0);
  const [isPlaying, setIsPlaying] = useState<boolean>(false);
  const [zoomPx, setZoomPx] = useState<number>(14);

  const [hookText, setHookText] = useState<string>("");
  const [watermark, setWatermark] = useState<string>("");
  const [texts, setTexts] = useState<TextOverlayItem[]>([]);
  const [newTextValue, setNewTextValue] = useState<string>("MOMEN GOKIL!");
  const [selectedItem, setSelectedItem] = useState<{ kind: "segment"|"text"|"sticker"|"subtitle"; id: string } | null>(null);
  const [stickers, setStickers] = useState<StickerItem[]>([]);
  const [subtitles, setSubtitles] = useState<SubItem[]>([]);
  const [subY, setSubY] = useState<number>(32);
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
    if (typeof src === "string") { try { src = JSON.parse(src); } catch { src = []; } }
    const raw: any = Array.isArray(src) ? src : src?.segments || src?.words || src?.lines || src?.items || (activeClip as any)?.segments || [];
    if (!Array.isArray(raw)) return [];
    return raw.map((s: any) => ({
      start: Number(s?.start ?? s?.start_time ?? s?.t0 ?? 0),
      end: Number(s?.end ?? s?.end_time ?? s?.t1 ?? 0),
      text: String(s?.text ?? s?.word ?? s?.content ?? s?.caption ?? "").trim(),
    })).filter((s: any) => s.text.length > 0 && s.end > s.start);
  }, [initialSubtitles, activeClip]);

  useEffect(() => {
    setSegments([{ id: "seg-1", start: clipStart, end: clipEnd }]);
    setSelectedSegId("seg-1"); setPlayhead(0); setIsPlaying(false);
    setDownloadUrl(""); setExportMsg(""); setVideoErr("");
    const mapped = normalizedInitialSubs.filter((s) => s.end > clipStart && s.start < clipEnd).map((s, i) => ({
      id: `sub-${i}`, start: Number(Math.max(0, s.start - clipStart).toFixed(2)),
      end: Number(Math.min(baseDuration, s.end - clipStart).toFixed(2)), text: s.text,
    }));
    const chunked: SubItem[] = [];
    mapped.forEach((item, idx) => {
      const words = item.text.split(/\s+/).filter(Boolean);
      if (words.length <= 3) {
        chunked.push(item);
      } else {
        const totalDur = Math.max(0.3, item.end - item.start);
        const step = 3;
        const numChunks = Math.ceil(words.length / step);
        const chunkDur = totalDur / numChunks;
        for (let c = 0; c < numChunks; c++) {
          chunked.push({
            id: `sub-${idx}-${c}`,
            start: Number((item.start + c * chunkDur).toFixed(2)),
            end: Number((item.start + (c + 1) * chunkDur).toFixed(2)),
            text: words.slice(c * step, (c + 1) * step).join(" "),
          });
        }
      }
    });
    setSubtitles(chunked);
  }, [selectedClipIndex, clipStart, clipEnd, baseDuration, normalizedInitialSubs]);

  const totalDuration = useMemo(() => Math.max(0.5, Number(segments.reduce((a, s) => a + Math.max(0.2, s.end - s.start), 0).toFixed(2))), [segments]);

  const mapPlayheadToSource = (t: number): number => {
    let elapsed = 0;
    for (const seg of segments) {
      const len = Math.max(0.2, seg.end - seg.start);
      if (t <= elapsed + len) return Math.max(0, (seg.start - sourceOffset) + (t - elapsed));
      elapsed += len;
    }
    const last = segments[segments.length - 1];
    return Math.max(0, (last ? last.end : clipStart) - sourceOffset);
  };

  const syncVideoElements = (targetSec: number) => {
    const srcTime = mapPlayheadToSource(targetSec);
    [topVideoRef.current, botVideoRef.current, singleVideoRef.current].forEach((v) => {
      if (v && Math.abs(v.currentTime - srcTime) > 0.18) { try { v.currentTime = srcTime; } catch {} }
    });
  };

  useEffect(() => {
    if (!isPlaying) return;
    const iv = setInterval(() => {
      setPlayhead((prev) => {
        const next = prev + 0.1;
        if (next >= totalDuration) { setIsPlaying(false); syncVideoElements(0); return 0; }
        syncVideoElements(next);
        return Number(next.toFixed(2));
      });
    }, 100);
    return () => clearInterval(iv);
  }, [isPlaying, totalDuration, segments, sourceOffset]);

  const togglePlay = () => {
    if (!isPlaying) {
      syncVideoElements(playhead);
      [topVideoRef.current, botVideoRef.current, singleVideoRef.current].forEach((v) => {
        if (v) { v.muted = v !== topVideoRef.current && v !== singleVideoRef.current; v.volume = origVolume; v.play().catch(() => {}); }
      });
      setIsPlaying(true);
    } else {
      [topVideoRef.current, botVideoRef.current, singleVideoRef.current].forEach((v) => v?.pause());
      setIsPlaying(false);
    }
  };

  const handleScrub = (sec: number) => {
    const c = Math.max(0, Math.min(totalDuration, Number(sec.toFixed(2))));
    setPlayhead(c); syncVideoElements(c);
  };

  const handleSplitAtPlayhead = () => {
    let elapsed = 0;
    for (let i = 0; i < segments.length; i++) {
      const seg = segments[i], len = seg.end - seg.start;
      if (playhead > elapsed + 0.25 && playhead < elapsed + len - 0.25) {
        const splitT = Number((seg.start + (playhead - elapsed)).toFixed(2));
        const r = { id: `seg-${Date.now()}-b`, start: splitT, end: seg.end };
        const next = [...segments];
        next.splice(i, 1, { id: `seg-${Date.now()}-a`, start: seg.start, end: splitT }, r);
        setSegments(next); setSelectedSegId(r.id); setSelectedItem({ kind: "segment", id: r.id });
        return;
      }
      elapsed += len;
    }
  };

  const handleDeleteSegment = (segId: string) => {
    if (segments.length <= 1) return;
    const next = segments.filter((s) => s.id !== segId);
    setSegments(next); setSelectedSegId(next[0].id); setSelectedItem(null); handleScrub(0);
  };

  const handleAddText = () => {
    const start = Number(playhead.toFixed(2));
    const item: TextOverlayItem = { id: `txt-${Date.now()}`, text: newTextValue.trim() || "TEKS BARU", start, end: Math.max(start + 0.5, Number(Math.min(totalDuration, start + 4).toFixed(2))), x: 50, y: 22, fontSize: 22, color: "#ffffff", bg: "#dc2626" };
    setTexts((p) => [...p, item]); setSelectedItem({ kind: "text", id: item.id });
  };

  const handleAddSticker = (label: string) => {
    const start = Number(playhead.toFixed(2));
    const item: StickerItem = { id: `stk-${Date.now()}`, label, start, end: Math.max(start + 0.5, Number(Math.min(totalDuration, start + 3.5).toFixed(2))), x: 50, y: 55 };
    setStickers((p) => [...p, item]); setSelectedItem({ kind: "sticker", id: item.id });
  };

  const handleAddSubtitle = () => {
    const start = Number(playhead.toFixed(2));
    const item: SubItem = { id: `sub-${Date.now()}`, start, end: Math.max(start + 0.4, Number(Math.min(totalDuration, start + 2.5).toFixed(2))), text: "Tulis subtitle tambahan" };
    setSubtitles((p) => [...p, item].sort((a, b) => a.start - b.start));
    setShowSubtitles(true);
    setSelectedItem({ kind: "subtitle", id: item.id });
  };

  const handleUploadAudio = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]; if (!file) return;
    const fd = new FormData(); fd.append("file", file);
    try {
      const res = await fetch(`${apiBase}/api/nle/upload-audio`, { method: "POST", body: fd });
      const data = await res.json();
      if (data?.audio_id) { setAudioId(data.audio_id); setAudioName(file.name); }
    } catch { setExportMsg("Gagal mengunggah file audio."); }
  };

  const handleExportMp4 = async () => {
    setExporting(true); setExportMsg("Merender hasil edit MP4 (1080x1920)..."); setDownloadUrl("");
    try {
      const exportTargetId = sourceMode === "ai_clip" ? "latest_clip" : (videoId || "latest_raw");
      const res = await fetch(`${apiBase}/api/nle/export`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          video_id: exportTargetId,
          segments: segments.map((s) => ({ start: Math.max(0, s.start - sourceOffset), end: Math.max(0.2, s.end - sourceOffset) })),
          layout: sourceMode === "ai_clip" ? "standard" : "split",
          cam_position: camPosition, cam_zoom: camZoom, cam_x: camX, cam_y: camY,
          hook_text: hookText, watermark, subtitles: showSubtitles ? subtitles : [],
          texts, stickers, sub_y: subY, filter_name: filterId,
          audio_id: audioId || null, music_volume: musicVolume, orig_volume: origVolume,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data?.detail || "Gagal export MP4");
      setDownloadUrl(data.download_url.startsWith("http") ? data.download_url : `${apiBase}${data.download_url}`);
      setExportMsg("Export MP4 selesai!");
    } catch (err: any) { setExportMsg(err?.message || "Gagal render MP4."); }
    finally { setExporting(false); }
  };

  const activeFilterCss = FILTERS.find((f) => f.id === filterId)?.css || "none";
  const activeSubtitle = showSubtitles ? subtitles.find((s) => playhead >= s.start && playhead <= s.end) : null;
  const activeTexts = texts.filter((t) => playhead >= t.start && playhead <= t.end);
  const activeStickers = stickers.filter((s) => playhead >= s.start && playhead <= s.end);
  const selectedTextObj = selectedItem?.kind === "text" ? texts.find((t) => t.id === selectedItem.id) : null;
  const selectedStickerObj = selectedItem?.kind === "sticker" ? stickers.find((s) => s.id === selectedItem.id) : null;
  const selectedSubObj = selectedItem?.kind === "subtitle" ? subtitles.find((s) => s.id === selectedItem.id) : null;
'''

Path(r"D:\CLIP\app\components\NleVideoEditor.tsx").write_text(part1, encoding="utf-8")
print("[OK 1/2] Bagian 1 NleVideoEditor.tsx bersih tersimpan!")
