"use client";
import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowLeft, Camera, Check, CheckSquare, Download, Film, Image as ImageIcon, Maximize2,
  MessageSquare, Mic, Move, Music, Pause, Play, Plus, RotateCcw, Scissors,
  SkipBack, SkipForward, Sliders, Smile, Sparkles, Trash2, Type, Upload, Volume2,
} from "lucide-react";

interface ClipItem {
  id?: string | number; video_id?: string; title?: string;
  start?: number; end?: number; hook?: string; segments?: any[]; subtitles?: any[];
}
interface VideoSegment { id: string; start: number; end: number; timelineStart: number; }
interface SubItem { id: string; start: number; end: number; text: string; }
interface TextOverlayItem {
  id: string; text: string; start: number; end: number;
  x: number; y: number; fontSize: number; color: string; bg: string;
}
interface StickerItem { id: string; label: string; start: number; end: number; x: number; y: number; }
interface ImageOverlayItem {
  id: string; image_id: string; imageUrl: string; name: string;
  start: number; end: number; x: number; y: number; scale: number; fullCover?: boolean;
}
interface TtsItem {
  id: string; tts_id: string; text: string; voice: string;
  audioUrl: string; start: number; duration: number; volume: number;
}
interface TimelineDragState {
  kind: "text" | "sticker" | "image" | "subtitle" | "tts" | "segment" | "orig-audio" | "bgm-audio";
  id: string;
  mode: "move" | "trim-left" | "trim-right";
  startX: number;
  origStart: number;
  origEnd: number;
  origTimelineStart?: number;
  origSubsSnapshot?: { id: string; start: number; end: number }[];
}
interface CanvasDragState {
  kind: "text" | "sticker" | "image" | "facecam";
  id: string;
  startX: number;
  startY: number;
  origX: number;
  origY: number;
}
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
const TTS_VOICES = [
  { id: "id-ID-ArdiNeural", label: "Ardi — Pria Indonesia (Tegas)" },
  { id: "id-ID-GadisNeural", label: "Gadis — Wanita Indonesia (Natural)" },
  { id: "en-US-ChristopherNeural", label: "Christopher — Male English" },
  { id: "en-US-JennyNeural", label: "Jenny — Female English" },
];
const TTS_PRESETS = [
  "Detik-detik momen paling menegangkan terjadi!",
  "Jangan berkedip, lihat apa yang terjadi selanjutnya!",
  "Tunggu sampai akhir video ini!",
  "Parah sih, momen ini bikin kaget!",
];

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

  const [activeTab, setActiveTab] = useState<"media"|"audio"|"voice"|"text"|"stickers"|"effects"|"captions"|"thumbnail"|"adjust">("media");
  const [camPosition, setCamPosition] = useState<"top" | "bottom">("top");
  const [camZoom, setCamZoom] = useState<number>(0.55);
  const [camX, setCamX] = useState<number>(0.98);
  const [camY, setCamY] = useState<number>(0.92);

  const [segments, setSegments] = useState<VideoSegment[]>([{ id: "seg-1", start: clipStart, end: clipEnd, timelineStart: 0 }]);
  const [selectedSegId, setSelectedSegId] = useState<string>("seg-1");
  const [playhead, setPlayhead] = useState<number>(0);
  const [isPlaying, setIsPlaying] = useState<boolean>(false);
  const [zoomPx, setZoomPx] = useState<number>(16);

  const [hookText, setHookText] = useState<string>("");
  const [watermark, setWatermark] = useState<string>("");
  const [texts, setTexts] = useState<TextOverlayItem[]>([]);
  const [newTextValue, setNewTextValue] = useState<string>("MOMEN GOKIL!");
  const [stickers, setStickers] = useState<StickerItem[]>([]);
  const [images, setImages] = useState<ImageOverlayItem[]>([]);
  const [subtitles, setSubtitles] = useState<SubItem[]>([]);
  const [selectedSubIds, setSelectedSubIds] = useState<string[]>([]);
  const [subY, setSubY] = useState<number>(32);
  const [showSubtitles, setShowSubtitles] = useState<boolean>(true);

  const [selectedItem, setSelectedItem] = useState<{ kind: "segment"|"text"|"sticker"|"image"|"subtitle"|"tts"|"orig-audio"|"bgm-audio"; id: string } | null>(null);
  const [timelineDrag, setTimelineDrag] = useState<TimelineDragState | null>(null);
  const [canvasDrag, setCanvasDrag] = useState<CanvasDragState | null>(null);

  const [filterId, setFilterId] = useState<string>("none");
  const [audioId, setAudioId] = useState<string>("");
  const [audioName, setAudioName] = useState<string>("");
  const [audioPreviewUrl, setAudioPreviewUrl] = useState<string>("");
  const [musicVolume, setMusicVolume] = useState<number>(0.85);
  const [origVolume, setOrigVolume] = useState<number>(1.0);
  const [origAudioStart, setOrigAudioStart] = useState<number>(0);
  const [origAudioEnd, setOrigAudioEnd] = useState<number>(baseDuration);
  const [bgmStart, setBgmStart] = useState<number>(0);
  const [bgmEnd, setBgmEnd] = useState<number>(baseDuration);
  const bgmAudioRef = useRef<HTMLAudioElement | null>(null);

  // Voice AI (TTS)
  const [ttsItems, setTtsItems] = useState<TtsItem[]>([]);
  const [ttsText, setTtsText] = useState<string>("Detik-detik momen paling menegangkan terjadi!");
  const [ttsVoice, setTtsVoice] = useState<string>("id-ID-ArdiNeural");
  const [ttsRate, setTtsRate] = useState<string>("+10%");
  const [ttsStart, setTtsStart] = useState<number>(0);
  const [ttsVolume, setTtsVolume] = useState<number>(1.3);
  const [ttsLoading, setTtsLoading] = useState<boolean>(false);
  const ttsAudioRefs = useRef<Record<string, HTMLAudioElement | null>>({});

  // Thumbnail Maker
  const [thumbAspect, setThumbAspect] = useState<"9:16" | "16:9">("9:16");
  const [thumbBadge, setThumbBadge] = useState<string>("DETIK-DETIK CLUTCH");
  const [thumbHeadline, setThumbHeadline] = useState<string>("MOMEN PALING GOKIL!");
  const [thumbColor, setThumbColor] = useState<string>("#FACC15");
  const [thumbPos, setThumbPos] = useState<"top" | "center" | "bottom">("center");
  const [thumbSticker, setThumbSticker] = useState<string>("😱 OMG!");
  const [thumbBoost, setThumbBoost] = useState<boolean>(true);
  const [thumbFrameSrc, setThumbFrameSrc] = useState<string>("");
  const thumbCanvasRef = useRef<HTMLCanvasElement | null>(null);

  const [exporting, setExporting] = useState<boolean>(false);
  const [exportMsg, setExportMsg] = useState<string>("");
  const [downloadUrl, setDownloadUrl] = useState<string>("");

  const topVideoRef = useRef<HTMLVideoElement | null>(null);
  const botVideoRef = useRef<HTMLVideoElement | null>(null);
  const singleVideoRef = useRef<HTMLVideoElement | null>(null);
  const playerBoxRef = useRef<HTMLDivElement | null>(null);
  const audioInputRef = useRef<HTMLInputElement | null>(null);
  const imageInputRef = useRef<HTMLInputElement | null>(null);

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
    setSegments([{ id: "seg-1", start: clipStart, end: clipEnd, timelineStart: 0 }]);
    setSelectedSegId("seg-1");
    setSelectedSubIds([]);
    setOrigAudioStart(0);
    setOrigAudioEnd(baseDuration);
    setBgmStart(0);
    setBgmEnd(baseDuration);
    setPlayhead(0); setIsPlaying(false);
    setDownloadUrl(""); setExportMsg(""); setVideoErr("");
    const mapped = normalizedInitialSubs.filter((s) => s.end > clipStart && s.start < clipEnd).map((s, i) => ({
      id: `sub-${i}`, start: Number(Math.max(0, s.start - clipStart).toFixed(2)),
      end: Number(Math.min(baseDuration, s.end - clipStart).toFixed(2)), text: s.text,
    }));
    const chunked: SubItem[] = [];
    let lastEnd = 0;
    mapped.forEach((item, idx) => {
      const words = item.text.split(/\s+/).filter(Boolean);
      const step = 3;
      const numChunks = Math.max(1, Math.ceil(words.length / step));
      const totalDur = Math.max(0.35, item.end - item.start);
      const chunkDur = totalDur / numChunks;
      for (let c = 0; c < numChunks; c++) {
        const s0 = Math.max(lastEnd, Number((item.start + c * chunkDur).toFixed(2)));
        const e0 = Math.max(s0 + 0.25, Number((item.start + (c + 1) * chunkDur).toFixed(2)));
        if (s0 < baseDuration) {
          chunked.push({
            id: `sub-${idx}-${c}`,
            start: s0,
            end: Math.min(baseDuration, e0),
            text: words.slice(c * step, (c + 1) * step).join(" "),
          });
          lastEnd = Math.min(baseDuration, e0);
        }
      }
    });
    setSubtitles(chunked);
  }, [selectedClipIndex, clipStart, clipEnd, baseDuration, normalizedInitialSubs]);

  const hasBgm = Boolean(audioId || audioPreviewUrl);

  const totalDuration = useMemo(() => {
    const maxSeg = segments.reduce((m, s) => Math.max(m, s.timelineStart + Math.max(0.2, s.end - s.start)), 0);
    const maxImg = images.reduce((m, im) => Math.max(m, im.end), 0);
    const maxTxt = texts.reduce((m, t) => Math.max(m, t.end), 0);
    const maxSub = subtitles.reduce((m, s) => Math.max(m, s.end), 0);
    const maxTts = ttsItems.reduce((m, t) => Math.max(m, t.start + t.duration), 0);
    const maxAud = Math.max(origAudioEnd, hasBgm ? bgmEnd : 0);
    return Math.max(1.0, Number(Math.max(maxSeg, maxImg, maxTxt, maxSub, maxTts, maxAud).toFixed(2)));
  }, [segments, images, texts, subtitles, ttsItems, origAudioEnd, hasBgm, bgmEnd]);

  // Global Mouse Drag & Trim di Timeline
  useEffect(() => {
    if (!timelineDrag) return;
    const onMove = (e: MouseEvent) => {
      const deltaSec = (e.clientX - timelineDrag.startX) / zoomPx;
      const minLen = 0.25;
      const maxSpan = Math.max(totalDuration + 30, baseDuration + 30);

      const calcRange = (origS: number, origE: number, maxDur: number) => {
        const len = origE - origS;
        if (timelineDrag.mode === "move") {
          const ns = Math.max(0, Math.min(maxDur - len, origS + deltaSec));
          return { start: Number(ns.toFixed(2)), end: Number((ns + len).toFixed(2)) };
        } else if (timelineDrag.mode === "trim-left") {
          const ns = Math.max(0, Math.min(origE - minLen, origS + deltaSec));
          return { start: Number(ns.toFixed(2)), end: origE };
        } else {
          const ne = Math.max(origS + minLen, Math.min(maxDur, origE + deltaSec));
          return { start: origS, end: Number(ne.toFixed(2)) };
        }
      };

      if (timelineDrag.kind === "text") {
        const r = calcRange(timelineDrag.origStart, timelineDrag.origEnd, maxSpan);
        setTexts((prev) => prev.map((x) => (x.id === timelineDrag.id ? { ...x, start: r.start, end: r.end } : x)));
      } else if (timelineDrag.kind === "sticker") {
        const r = calcRange(timelineDrag.origStart, timelineDrag.origEnd, maxSpan);
        setStickers((prev) => prev.map((x) => (x.id === timelineDrag.id ? { ...x, start: r.start, end: r.end } : x)));
      } else if (timelineDrag.kind === "image") {
        const r = calcRange(timelineDrag.origStart, timelineDrag.origEnd, maxSpan);
        setImages((prev) => prev.map((x) => (x.id === timelineDrag.id ? { ...x, start: r.start, end: r.end } : x)));
      } else if (timelineDrag.kind === "subtitle") {
        if (timelineDrag.mode === "move" && timelineDrag.origSubsSnapshot && timelineDrag.origSubsSnapshot.length > 1) {
          const snap = timelineDrag.origSubsSnapshot;
          const minOrigStart = snap.reduce((m, item) => Math.min(m, item.start), Infinity);
          const clampedDelta = Math.max(-minOrigStart, deltaSec);
          const mapSnap = new Map(snap.map((item) => [item.id, item]));
          setSubtitles((prev) =>
            prev.map((x) => {
              const orig = mapSnap.get(x.id);
              if (!orig) return x;
              return {
                ...x,
                start: Number((orig.start + clampedDelta).toFixed(2)),
                end: Number((orig.end + clampedDelta).toFixed(2)),
              };
            })
          );
        } else {
          const r = calcRange(timelineDrag.origStart, timelineDrag.origEnd, maxSpan);
          setSubtitles((prev) => prev.map((x) => (x.id === timelineDrag.id ? { ...x, start: r.start, end: r.end } : x)));
        }
      } else if (timelineDrag.kind === "tts") {
        const len = timelineDrag.origEnd - timelineDrag.origStart;
        const ns = Math.max(0, Math.min(maxSpan - len, timelineDrag.origStart + deltaSec));
        setTtsItems((prev) => prev.map((x) => (x.id === timelineDrag.id ? { ...x, start: Number(ns.toFixed(2)), duration: len } : x)));
      } else if (timelineDrag.kind === "segment") {
        if (timelineDrag.mode === "move") {
          const baseTl = timelineDrag.origTimelineStart ?? 0;
          const newTlStart = Number(Math.max(0, baseTl + deltaSec).toFixed(2));
          setSegments((prev) => prev.map((x) => (x.id === timelineDrag.id ? { ...x, timelineStart: newTlStart } : x)));
        } else if (timelineDrag.mode === "trim-left") {
          const ns = Math.max(clipStart, Math.min(timelineDrag.origEnd - minLen, timelineDrag.origStart + deltaSec));
          const diff = ns - timelineDrag.origStart;
          const baseTl = timelineDrag.origTimelineStart ?? 0;
          setSegments((prev) => prev.map((x) => (x.id === timelineDrag.id ? { ...x, start: Number(ns.toFixed(2)), timelineStart: Number(Math.max(0, baseTl + diff).toFixed(2)) } : x)));
        } else {
          const ne = Math.max(timelineDrag.origStart + minLen, Math.min(clipEnd, timelineDrag.origEnd + deltaSec));
          setSegments((prev) => prev.map((x) => (x.id === timelineDrag.id ? { ...x, end: Number(ne.toFixed(2)) } : x)));
        }
      } else if (timelineDrag.kind === "orig-audio") {
        const r = calcRange(timelineDrag.origStart, timelineDrag.origEnd, maxSpan);
        setOrigAudioStart(r.start);
        setOrigAudioEnd(r.end);
      } else if (timelineDrag.kind === "bgm-audio") {
        const r = calcRange(timelineDrag.origStart, timelineDrag.origEnd, maxSpan);
        setBgmStart(r.start);
        setBgmEnd(r.end);
      }
    };
    const onUp = () => setTimelineDrag(null);
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
    return () => {
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
    };
  }, [timelineDrag, zoomPx, totalDuration, baseDuration, clipStart, clipEnd]);

  // Global Mouse Drag Overlay & Facecam di dalam Player Canvas
  useEffect(() => {
    if (!canvasDrag) return;
    const onMove = (e: MouseEvent) => {
      const box = playerBoxRef.current?.getBoundingClientRect();
      if (!box) return;
      const dxPct = ((e.clientX - canvasDrag.startX) / box.width) * 100;
      const dyPct = ((e.clientY - canvasDrag.startY) / box.height) * 100;
      if (canvasDrag.kind === "text") {
        const nx = Number(Math.max(0, Math.min(100, canvasDrag.origX + dxPct)).toFixed(1));
        const ny = Number(Math.max(0, Math.min(100, canvasDrag.origY + dyPct)).toFixed(1));
        setTexts((prev) => prev.map((x) => (x.id === canvasDrag.id ? { ...x, x: nx, y: ny } : x)));
      } else if (canvasDrag.kind === "sticker") {
        const nx = Number(Math.max(0, Math.min(100, canvasDrag.origX + dxPct)).toFixed(1));
        const ny = Number(Math.max(0, Math.min(100, canvasDrag.origY + dyPct)).toFixed(1));
        setStickers((prev) => prev.map((x) => (x.id === canvasDrag.id ? { ...x, x: nx, y: ny } : x)));
      } else if (canvasDrag.kind === "image") {
        const nx = Number(Math.max(0, Math.min(100, canvasDrag.origX + dxPct)).toFixed(1));
        const ny = Number(Math.max(0, Math.min(100, canvasDrag.origY + dyPct)).toFixed(1));
        setImages((prev) => prev.map((x) => (x.id === canvasDrag.id ? { ...x, x: nx, y: ny, fullCover: false } : x)));
      } else if (canvasDrag.kind === "facecam") {
        const nx = Number(Math.max(0.0, Math.min(1.0, canvasDrag.origX - (dxPct / 100) * 1.2)).toFixed(3));
        const ny = Number(Math.max(0.0, Math.min(1.0, canvasDrag.origY - (dyPct / 100) * 1.2)).toFixed(3));
        setCamX(nx);
        setCamY(ny);
      }
    };
    const onUp = () => setCanvasDrag(null);
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
    return () => {
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
    };
  }, [canvasDrag]);

  const activeSegAtPlayhead = useMemo(() => {
    const sorted = [...segments].sort((a, b) => a.timelineStart - b.timelineStart);
    return sorted.find((seg) => {
      const len = Math.max(0.2, seg.end - seg.start);
      return playhead >= seg.timelineStart && playhead <= seg.timelineStart + len;
    }) || null;
  }, [segments, playhead]);

  const mapPlayheadToSource = (t: number): number | null => {
    const sorted = [...segments].sort((a, b) => a.timelineStart - b.timelineStart);
    for (const seg of sorted) {
      const len = Math.max(0.2, seg.end - seg.start);
      if (t >= seg.timelineStart && t <= seg.timelineStart + len) {
        return Math.max(0, (seg.start - sourceOffset) + (t - seg.timelineStart));
      }
    }
    return null;
  };

  const syncBgmAudio = (currentSec: number, playing: boolean) => {
    const el = bgmAudioRef.current;
    if (!el || !hasBgm) return;
    const inWindow = currentSec >= bgmStart && currentSec <= bgmEnd;
    if (playing && inWindow) {
      const offset = Math.max(0, currentSec - bgmStart);
      const dur = el.duration && isFinite(el.duration) && el.duration > 0 ? el.duration : 0;
      const targetTime = dur > 0 ? (offset % dur) : offset;
      if (Math.abs(el.currentTime - targetTime) > 0.25) {
        try { el.currentTime = targetTime; } catch {}
      }
      el.volume = Math.max(0, Math.min(1, musicVolume));
      if (el.paused) el.play().catch(() => {});
    } else {
      if (!el.paused) el.pause();
    }
  };

  const syncTtsAudio = (currentSec: number, playing: boolean) => {
    ttsItems.forEach((item) => {
      const el = ttsAudioRefs.current[item.id];
      if (!el) return;
      const inWindow = currentSec >= item.start && currentSec <= item.start + item.duration;
      if (playing && inWindow) {
        const targetOffset = Math.max(0, currentSec - item.start);
        if (Math.abs(el.currentTime - targetOffset) > 0.25) {
          try { el.currentTime = targetOffset; } catch {}
        }
        el.volume = Math.min(1, item.volume / 1.5);
        el.play().catch(() => {});
      } else {
        el.pause();
      }
    });
  };

  const syncVideoElements = (targetSec: number, playingState = isPlaying) => {
    const srcTime = mapPlayheadToSource(targetSec);
    const audioActive = targetSec >= origAudioStart && targetSec <= origAudioEnd;
    [topVideoRef.current, botVideoRef.current, singleVideoRef.current].forEach((v) => {
      if (!v) return;
      const isPrimaryAudio = v === topVideoRef.current || v === singleVideoRef.current;
      v.muted = !isPrimaryAudio || !audioActive;
      v.volume = Math.min(1, origVolume);
      if (srcTime === null) {
        v.pause();
      } else {
        if (Math.abs(v.currentTime - srcTime) > 0.18) {
          try { v.currentTime = srcTime; } catch {}
        }
        if (playingState && v.paused) {
          v.play().catch(() => {});
        }
      }
    });
    syncBgmAudio(targetSec, playingState);
    syncTtsAudio(targetSec, playingState);
  };

  useEffect(() => {
    if (!isPlaying) {
      syncBgmAudio(playhead, false);
      syncTtsAudio(playhead, false);
      return;
    }
    const iv = setInterval(() => {
      setPlayhead((prev) => {
        const next = prev + 0.1;
        if (next >= totalDuration) {
          setIsPlaying(false);
          syncVideoElements(0, false);
          return 0;
        }
        syncVideoElements(next, true);
        return Number(next.toFixed(2));
      });
    }, 100);
    return () => clearInterval(iv);
  }, [isPlaying, totalDuration, segments, sourceOffset, ttsItems, origAudioStart, origAudioEnd, origVolume, hasBgm, bgmStart, bgmEnd, musicVolume]);

  const togglePlay = () => {
    if (!isPlaying) {
      syncVideoElements(playhead, true);
      setIsPlaying(true);
    } else {
      [topVideoRef.current, botVideoRef.current, singleVideoRef.current].forEach((v) => v?.pause());
      syncBgmAudio(playhead, false);
      syncTtsAudio(playhead, false);
      setIsPlaying(false);
    }
  };

  const handleScrub = (sec: number) => {
    const c = Math.max(0, Math.min(totalDuration, Number(sec.toFixed(2))));
    setPlayhead(c);
    syncVideoElements(c, isPlaying);
  };

  const handleSplitAtPlayhead = () => {
    for (let i = 0; i < segments.length; i++) {
      const seg = segments[i];
      const len = seg.end - seg.start;
      if (playhead > seg.timelineStart + 0.25 && playhead < seg.timelineStart + len - 0.25) {
        const offsetInSeg = playhead - seg.timelineStart;
        const splitT = Number((seg.start + offsetInSeg).toFixed(2));
        const r: VideoSegment = { id: `seg-${Date.now()}-b`, start: splitT, end: seg.end, timelineStart: Number(playhead.toFixed(2)) };
        const next = [...segments];
        next.splice(i, 1, { id: `seg-${Date.now()}-a`, start: seg.start, end: splitT, timelineStart: seg.timelineStart }, r);
        setSegments(next); setSelectedSegId(r.id); setSelectedItem({ kind: "segment", id: r.id });
        return;
      }
    }
  };

  const handleDeleteSegment = (segId: string) => {
    if (segments.length <= 1) return;
    const next = segments.filter((s) => s.id !== segId);
    setSegments(next); setSelectedSegId(next[0].id); setSelectedItem(null); handleScrub(0);
  };

  const handleRemoveBgm = () => {
    if (bgmAudioRef.current) {
      bgmAudioRef.current.pause();
      bgmAudioRef.current.currentTime = 0;
    }
    if (audioPreviewUrl && audioPreviewUrl.startsWith("blob:")) {
      URL.revokeObjectURL(audioPreviewUrl);
    }
    setAudioId("");
    setAudioName("");
    setAudioPreviewUrl("");
    setBgmStart(0);
    setBgmEnd(baseDuration);
    if (selectedItem?.kind === "bgm-audio") setSelectedItem(null);
  };

  const canDeleteSelected = Boolean(
    selectedItem && (
      selectedItem.kind === "bgm-audio" ||
      selectedItem.kind === "tts" ||
      selectedItem.kind === "image" ||
      selectedItem.kind === "text" ||
      selectedItem.kind === "sticker" ||
      selectedItem.kind === "subtitle" ||
      (selectedItem.kind === "segment" && segments.length > 1)
    )
  );

  const handleDeleteSelected = () => {
    if (!selectedItem) return;
    if (selectedItem.kind === "bgm-audio") { handleRemoveBgm(); return; }
    if (selectedItem.kind === "tts") { setTtsItems((p) => p.filter((x) => x.id !== selectedItem.id)); setSelectedItem(null); return; }
    if (selectedItem.kind === "image") { setImages((p) => p.filter((x) => x.id !== selectedItem.id)); setSelectedItem(null); return; }
    if (selectedItem.kind === "text") { setTexts((p) => p.filter((x) => x.id !== selectedItem.id)); setSelectedItem(null); return; }
    if (selectedItem.kind === "sticker") { setStickers((p) => p.filter((x) => x.id !== selectedItem.id)); setSelectedItem(null); return; }
    if (selectedItem.kind === "subtitle") {
      setSubtitles((p) => p.filter((x) => x.id !== selectedItem.id));
      setSelectedSubIds((p) => p.filter((id) => id !== selectedItem.id));
      setSelectedItem(null);
      return;
    }
    if (selectedItem.kind === "segment" && segments.length > 1) { handleDeleteSegment(selectedItem.id); return; }
  };

  const handleSelectAllSubtitles = () => {
    if (subtitles.length === 0) return;
    if (selectedSubIds.length === subtitles.length) {
      setSelectedSubIds([]);
      setSelectedItem(null);
    } else {
      const allIds = subtitles.map((s) => s.id);
      setSelectedSubIds(allIds);
      setSelectedItem({ kind: "subtitle", id: allIds[0] });
    }
  };

  const handleAlignSubtitlesToV1 = () => {
    if (subtitles.length === 0) return;
    const sortedSegs = [...segments].sort((a, b) => a.timelineStart - b.timelineStart);
    const v1Start = sortedSegs[0]?.timelineStart ?? 0;
    const sortedSubs = [...subtitles].sort((a, b) => a.start - b.start);
    const firstSubStart = sortedSubs[0].start;
    const shift = v1Start - firstSubStart;
    setSubtitles((prev) =>
      prev.map((s) => ({
        ...s,
        start: Number(Math.max(0, s.start + shift).toFixed(2)),
        end: Number(Math.max(0.25, s.end + shift).toFixed(2)),
      }))
    );
  };

  const handleShiftSelectedSubtitles = (deltaSec: number) => {
    const targetIds = selectedSubIds.length > 0 ? selectedSubIds : subtitles.map((s) => s.id);
    const targetSet = new Set(targetIds);
    const minS = subtitles.filter((s) => targetSet.has(s.id)).reduce((m, s) => Math.min(m, s.start), Infinity);
    const safeDelta = Math.max(-minS, deltaSec);
    setSubtitles((prev) =>
      prev.map((s) =>
        targetSet.has(s.id)
          ? { ...s, start: Number((s.start + safeDelta).toFixed(2)), end: Number((s.end + safeDelta).toFixed(2)) }
          : s
      )
    );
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

  const handleUploadImage = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    try {
      const res = await fetch(`${apiBase}/api/nle/upload-image`, { method: "POST", body: fd });
      const data = await res.json();
      if (!res.ok) throw new Error(data?.detail || "Gagal upload gambar");
      const fullImgUrl = data.image_url.startsWith("http") ? data.image_url : `${apiBase}${data.image_url}`;
      const start = Number(playhead.toFixed(2));
      const newImg: ImageOverlayItem = {
        id: `img-ov-${Date.now()}`,
        image_id: data.image_id,
        imageUrl: fullImgUrl,
        name: file.name,
        start,
        end: Math.max(start + 1.0, Number(Math.min(totalDuration, start + 4.0).toFixed(2))),
        x: 50,
        y: 50,
        scale: 100,
        fullCover: false,
      };
      setImages((prev) => [...prev, newImg]);
      setSelectedItem({ kind: "image", id: newImg.id });
    } catch (err: any) {
      setExportMsg(err?.message || "Gagal mengunggah gambar.");
    } finally {
      e.target.value = "";
    }
  };

  const handleAddSubtitle = () => {
    const start = Number(playhead.toFixed(2));
    const item: SubItem = { id: `sub-${Date.now()}`, start, end: Math.max(start + 0.4, Number(Math.min(totalDuration, start + 2.5).toFixed(2))), text: "Tulis subtitle tambahan" };
    setSubtitles((p) => [...p, item].sort((a, b) => a.start - b.start));
    setShowSubtitles(true);
    setSelectedSubIds([item.id]);
    setSelectedItem({ kind: "subtitle", id: item.id });
  };

  const handleUploadAudio = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const localBlobUrl = URL.createObjectURL(file);
    setAudioPreviewUrl((prev) => {
      if (prev && prev.startsWith("blob:")) URL.revokeObjectURL(prev);
      return localBlobUrl;
    });
    setAudioName(file.name);
    const startPos = Number(playhead.toFixed(2));
    setBgmStart(startPos);
    setBgmEnd(Math.max(startPos + 3.0, totalDuration));
    setSelectedItem({ kind: "bgm-audio", id: "bgm-audio" });

    const fd = new FormData();
    fd.append("file", file);
    try {
      const res = await fetch(`${apiBase}/api/nle/upload-audio`, { method: "POST", body: fd });
      const data = await res.json();
      if (data?.audio_id) {
        setAudioId(data.audio_id);
      }
    } catch {
      setExportMsg("Audio siap diputar di preview, tetapi gagal tersimpan di server.");
    } finally {
      e.target.value = "";
    }
  };

  const handleTestPlayBgm = () => {
    const el = bgmAudioRef.current;
    if (!el) return;
    el.currentTime = 0;
    el.volume = Math.max(0, Math.min(1, musicVolume));
    el.play().catch(() => {});
  };

  const handleGenerateTts = async () => {
    if (!ttsText.trim()) return;
    setTtsLoading(true);
    setExportMsg("");
    try {
      const res = await fetch(`${apiBase}/api/nle/tts`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: ttsText.trim(), voice: ttsVoice, rate: ttsRate }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data?.detail || "Gagal membuat suara TTS");
      const fullAudioUrl = data.audio_url.startsWith("http") ? data.audio_url : `${apiBase}${data.audio_url}`;
      const dur = Number(data.duration || 2.5);
      let safeStart = Number(Math.max(0, ttsStart).toFixed(2));
      for (const existing of [...ttsItems].sort((a, b) => a.start - b.start)) {
        if (safeStart < existing.start + existing.duration && safeStart + dur > existing.start) {
          safeStart = Number((existing.start + existing.duration + 0.1).toFixed(2));
        }
      }
      const newItem: TtsItem = {
        id: `tts-ui-${Date.now()}`,
        tts_id: data.tts_id,
        text: data.text,
        voice: data.voice,
        audioUrl: fullAudioUrl,
        start: safeStart,
        duration: dur,
        volume: ttsVolume,
      };
      setTtsItems((prev) => [...prev, newItem]);
      setSelectedItem({ kind: "tts", id: newItem.id });
      const previewAudio = new Audio(fullAudioUrl);
      previewAudio.volume = Math.min(1, ttsVolume / 1.5);
      previewAudio.play().catch(() => {});
    } catch (err: any) {
      setExportMsg(err?.message || "Gagal membuat suara dari teks.");
    } finally {
      setTtsLoading(false);
    }
  };

  const captureFrameForThumbnail = () => {
    try {
      const c = document.createElement("canvas");
      if (sourceMode === "raw_split" && topVideoRef.current && botVideoRef.current) {
        c.width = 540; c.height = 960;
        const ctx = c.getContext("2d");
        if (ctx) {
          const topH = camPosition === "top" ? 336 : 624;
          const botH = 960 - topH;
          ctx.drawImage(topVideoRef.current, 0, 0, 540, topH);
          ctx.drawImage(botVideoRef.current, 0, topH, 540, botH);
          setThumbFrameSrc(c.toDataURL("image/jpeg", 0.92));
          return;
        }
      } else if (singleVideoRef.current && singleVideoRef.current.videoWidth > 0) {
        c.width = singleVideoRef.current.videoWidth;
        c.height = singleVideoRef.current.videoHeight;
        const ctx = c.getContext("2d");
        if (ctx) {
          ctx.drawImage(singleVideoRef.current, 0, 0, c.width, c.height);
          setThumbFrameSrc(c.toDataURL("image/jpeg", 0.92));
          return;
        }
      }
    } catch {}
    const vidTarget = sourceMode === "ai_clip" ? "latest_clip" : (videoId || "latest_raw");
    const srcSec = mapPlayheadToSource(playhead) ?? 0;
    setThumbFrameSrc(`${apiBase}/api/nle/frame?video_id=${encodeURIComponent(vidTarget)}&t=${srcSec.toFixed(2)}&ts=${Date.now()}`);
  };

  useEffect(() => {
    if (activeTab === "thumbnail" && !thumbFrameSrc) {
      captureFrameForThumbnail();
    }
  }, [activeTab]);

  useEffect(() => {
    const canvas = thumbCanvasRef.current;
    if (!canvas) return;
    const w = thumbAspect === "9:16" ? 540 : 640;
    const h = thumbAspect === "9:16" ? 960 : 360;
    canvas.width = w;
    canvas.height = h;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const drawOverlays = () => {
      const grad = ctx.createLinearGradient(0, 0, 0, h);
      grad.addColorStop(0, "rgba(0,0,0,0.45)");
      grad.addColorStop(0.5, "rgba(0,0,0,0.12)");
      grad.addColorStop(1, "rgba(0,0,0,0.65)");
      ctx.fillStyle = grad;
      ctx.fillRect(0, 0, w, h);

      const baseY = thumbPos === "top" ? h * 0.22 : thumbPos === "bottom" ? h * 0.78 : h * 0.50;

      if (thumbBadge.trim()) {
        ctx.font = `900 ${Math.round(w * 0.042)}px "Arial Black", Impact, sans-serif`;
        const bTxt = thumbBadge.trim().toUpperCase();
        const tw = ctx.measureText(bTxt).width;
        const bw = Math.min(w * 0.9, tw + 28);
        const bh = Math.round(w * 0.075);
        const bx = (w - bw) / 2;
        const by = baseY - bh - Math.round(w * 0.08);
        ctx.fillStyle = "#DC2626";
        ctx.beginPath();
        ctx.roundRect(bx, by, bw, bh, 8);
        ctx.fill();
        ctx.fillStyle = "#FFFFFF";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(bTxt, w / 2, by + bh / 2);
      }

      if (thumbHeadline.trim()) {
        const fontSize = Math.round(w * (thumbAspect === "9:16" ? 0.095 : 0.085));
        ctx.font = `900 ${fontSize}px "Arial Black", Impact, sans-serif`;
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        const words = thumbHeadline.trim().toUpperCase().split(/\s+/);
        const lines: string[] = [];
        let cur = "";
        for (const wd of words) {
          const test = cur ? `${cur} ${wd}` : wd;
          if (ctx.measureText(test).width > w * 0.88 && cur) {
            lines.push(cur);
            cur = wd;
          } else {
            cur = test;
          }
        }
        if (cur) lines.push(cur);

        const lineH = fontSize * 1.12;
        lines.forEach((ln, idx) => {
          const ly = baseY + idx * lineH;
          ctx.lineWidth = Math.max(6, Math.round(fontSize * 0.16));
          ctx.strokeStyle = "#000000";
          ctx.lineJoin = "round";
          ctx.strokeText(ln, w / 2, ly);
          ctx.fillStyle = thumbColor;
          ctx.fillText(ln, w / 2, ly);
        });
      }

      if (thumbSticker && thumbSticker !== "NONE") {
        const sFont = Math.round(w * 0.055);
        ctx.font = `900 ${sFont}px "Arial Black", sans-serif`;
        const stw = ctx.measureText(thumbSticker).width + 24;
        const sth = sFont + 16;
        ctx.save();
        ctx.translate(w - stw / 2 - 18, h - sth / 2 - 22);
        ctx.rotate(-0.08);
        ctx.fillStyle = "rgba(9,9,11,0.9)";
        ctx.strokeStyle = "#FACC15";
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.roundRect(-stw / 2, -sth / 2, stw, sth, 999);
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = "#FDE047";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(thumbSticker, 0, 0);
        ctx.restore();
      }
    };

    if (thumbFrameSrc) {
      const img = new Image();
      img.crossOrigin = "anonymous";
      img.onload = () => {
        ctx.save();
        if (thumbBoost) ctx.filter = "contrast(1.16) saturate(1.28) brightness(1.04)";
        const scale = Math.max(w / img.width, h / img.height);
        const dw = img.width * scale;
        const dh = img.height * scale;
        ctx.drawImage(img, (w - dw) / 2, (h - dh) / 2, dw, dh);
        ctx.restore();
        drawOverlays();
      };
      img.onerror = () => {
        ctx.fillStyle = "#18181b";
        ctx.fillRect(0, 0, w, h);
        drawOverlays();
      };
      img.src = thumbFrameSrc;
    } else {
      ctx.fillStyle = "#18181b";
      ctx.fillRect(0, 0, w, h);
      drawOverlays();
    }
  }, [thumbFrameSrc, thumbAspect, thumbBadge, thumbHeadline, thumbColor, thumbPos, thumbSticker, thumbBoost]);

  const handleDownloadThumbnail = () => {
    const canvas = thumbCanvasRef.current;
    if (!canvas) return;
    try {
      const url = canvas.toDataURL("image/png");
      const a = document.createElement("a");
      a.href = url;
      a.download = `clipforge-thumbnail-${Date.now()}.png`;
      a.click();
    } catch {
      setExportMsg("Klik 'Ambil Frame Video' terlebih dahulu sebelum unduh thumbnail.");
    }
  };

  const handleExportMp4 = async () => {
    setExporting(true); setExportMsg("Merender hasil edit MP4 (1080x1920)..."); setDownloadUrl("");
    try {
      const rawUrlTail = decodeURIComponent((resolvedRawUrl.split("?")[0].split("/").pop() || "")).trim();
      const validRawId = [videoId, String(activeClip?.video_id || ""), rawUrlTail].find((v) => v && v !== "latest_clip" && v !== "latest_raw") || "latest_raw";
      const exportTargetId = sourceMode === "ai_clip" ? "latest_clip" : validRawId;
      const sortedSegs = [...segments].sort((a, b) => a.timelineStart - b.timelineStart);
      const res = await fetch(`${typeof window !== "undefined" ? (typeof window !== "undefined" ? `http://${window.location.hostname}:8000` : "http://127.0.0.1:8000") : (typeof window !== "undefined" ? `http://${window.location.hostname}:8000` : "http://127.0.0.1:8000")}/api/nle/export`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          video_id: exportTargetId,
          fallback_url: sourceMode === "ai_clip" ? resolvedAiUrl : resolvedRawUrl,
          segments: sortedSegs.map((s) => ({
            start: Math.max(0, s.start - sourceOffset),
            end: Math.max(0.2, s.end - sourceOffset),
            timeline_start: s.timelineStart,
          })),
          layout: sourceMode === "ai_clip" ? "standard" : "split",
          cam_position: camPosition, cam_zoom: camZoom, cam_x: camX, cam_y: camY,
          hook_text: hookText, watermark, subtitles: showSubtitles ? subtitles : [],
          texts, stickers, sub_y: subY, filter_name: filterId,
          audio_id: audioId || null, music_volume: musicVolume, orig_volume: origVolume,
          orig_audio_start: origAudioStart, orig_audio_end: origAudioEnd,
          bgm_start: bgmStart, bgm_end: bgmEnd,
          tts_tracks: ttsItems.map((t) => ({ tts_id: t.tts_id, start: t.start, volume: t.volume })),
          images: images.map((im) => ({ image_id: im.image_id, start: im.start, end: im.end, x: im.x, y: im.y, scale: im.scale, full_cover: Boolean(im.fullCover) })),
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data?.detail || "Gagal export MP4");
      setDownloadUrl(data.download_url.startsWith("http") ? data.download_url : `${typeof window !== "undefined" ? (typeof window !== "undefined" ? `http://${window.location.hostname}:8000` : "http://127.0.0.1:8000") : (typeof window !== "undefined" ? `http://${window.location.hostname}:8000` : "http://127.0.0.1:8000")}${data.download_url}`);
      setExportMsg("Export MP4 selesai!");
    } catch (err: any) { setExportMsg(err?.message || "Gagal render MP4."); }
    finally { setExporting(false); }
  };

  const activeFilterCss = FILTERS.find((f) => f.id === filterId)?.css || "none";
  const activeSubtitle = showSubtitles ? subtitles.find((s) => playhead >= s.start && playhead <= s.end) : null;
  const activeTexts = texts.filter((t) => playhead >= t.start && playhead <= t.end);
  const activeStickers = stickers.filter((s) => playhead >= s.start && playhead <= s.end);
  const activeImages = images.filter((im) => playhead >= im.start && playhead <= im.end);

  const selectedSegObj = selectedItem?.kind === "segment" ? segments.find((s) => s.id === selectedItem.id) : null;
  const selectedTextObj = selectedItem?.kind === "text" ? texts.find((t) => t.id === selectedItem.id) : null;
  const selectedStickerObj = selectedItem?.kind === "sticker" ? stickers.find((s) => s.id === selectedItem.id) : null;
  const selectedImageObj = selectedItem?.kind === "image" ? images.find((im) => im.id === selectedItem.id) : null;
  const selectedSubObj = selectedItem?.kind === "subtitle" ? subtitles.find((s) => s.id === selectedItem.id) : null;
  const selectedTtsObj = selectedItem?.kind === "tts" ? ttsItems.find((t) => t.id === selectedItem.id) : null;

  return (
    <div className="fixed inset-0 z-50 flex flex-col bg-[#0d0f12] text-zinc-100 select-none">
      <input ref={imageInputRef} type="file" accept="image/*" onChange={handleUploadImage} className="hidden" />
      <input ref={audioInputRef} type="file" accept="audio/*" onChange={handleUploadAudio} className="hidden" />

      {/* Pemutar Audio BGM / Sound Effect untuk Live Preview */}
      {audioPreviewUrl && (
        <audio
          ref={bgmAudioRef}
          src={audioPreviewUrl}
          preload="auto"
          onLoadedMetadata={(e) => {
            const dur = e.currentTarget.duration;
            if (isFinite(dur) && dur > 0) {
              const st = Number(playhead.toFixed(2));
              setBgmStart(st);
              setBgmEnd(Number((st + dur).toFixed(2)));
            }
          }}
        />
      )}

      {ttsItems.map((t) => (
        <audio key={t.id} ref={(el) => { ttsAudioRefs.current[t.id] = el; }} src={t.audioUrl} preload="auto" />
      ))}

      <header className="flex h-12 shrink-0 items-center justify-between border-b border-zinc-800 bg-[#14171c] px-4">
        <div className="flex items-center gap-3">
          <button onClick={onBack} className="flex items-center gap-1.5 rounded-lg bg-zinc-800 px-3 py-1.5 text-xs font-medium text-zinc-200 hover:bg-zinc-700">
            <ArrowLeft className="h-3.5 w-3.5" /> Daftar Klip
          </button>
          <select value={selectedClipIndex} onChange={(e) => onSelectClipIndex(Number(e.target.value))} className="max-w-[260px] rounded-lg border border-zinc-700 bg-zinc-900 px-2.5 py-1 text-xs text-zinc-200">
            {(clips || []).map((c, idx) => <option key={idx} value={idx}>#{idx + 1} - {c.title || `Klip ${idx + 1}`}</option>)}
          </select>
          <span className="hidden rounded bg-cyan-500/15 px-2 py-0.5 text-[11px] font-medium text-cyan-300 md:inline">
            {sourceMode === "ai_clip" ? "Mode: Hasil Klip AI" : "Mode: Split-Cam (Facecam Manual)"}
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
        {/* PANEL KIRI */}
        <div className="flex w-[355px] shrink-0 flex-col border-r border-zinc-800 bg-[#14171c]">
          <div className="grid grid-cols-3 gap-1 border-b border-zinc-800 bg-[#101317] p-1.5 text-[11px]">
            {[
              { id: "media", label: "Media", icon: Film },
              { id: "voice", label: "Voice AI", icon: Mic },
              { id: "thumbnail", label: "Thumbnail", icon: ImageIcon },
              { id: "audio", label: "Audio", icon: Music },
              { id: "text", label: "Text", icon: Type },
              { id: "stickers", label: "Stickers", icon: Smile },
              { id: "effects", label: "Effects", icon: Sparkles },
              { id: "captions", label: "Captions", icon: MessageSquare },
              { id: "adjust", label: "Adjust", icon: Sliders },
            ].map((tab) => {
              const Icon = tab.icon;
              return (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id as any)}
                  className={`flex items-center justify-center gap-1.5 rounded-md py-1.5 ${activeTab === tab.id ? "bg-cyan-500/20 text-cyan-300 font-semibold ring-1 ring-cyan-500/50" : "text-zinc-400 hover:bg-zinc-800/70 hover:text-zinc-200"}`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  <span>{tab.label}</span>
                </button>
              );
            })}
          </div>

          <div className="flex-1 space-y-3.5 overflow-y-auto p-3.5 text-xs">
            {activeTab === "media" && (
              <>
                <div className="font-semibold text-zinc-200">Mode Tata Letak Video</div>
                <div className="grid grid-cols-2 gap-2">
                  <button onClick={() => setSourceMode("ai_clip")} className={`rounded-lg border p-2.5 text-left ${sourceMode === "ai_clip" ? "border-cyan-500 bg-cyan-500/10 text-cyan-300" : "border-zinc-800 bg-zinc-900 text-zinc-400"}`}>
                    <div className="font-semibold">Hasil Klip AI</div><div className="text-[10px] opacity-80">Otomatis Bawaan</div>
                  </button>
                  <button onClick={() => setSourceMode("raw_split")} className={`rounded-lg border p-2.5 text-left ${sourceMode === "raw_split" ? "border-cyan-500 bg-cyan-500/10 text-cyan-300" : "border-zinc-800 bg-zinc-900 text-zinc-400"}`}>
                    <div className="font-semibold">Atur Facecam</div><div className="text-[10px] opacity-80">Split-Cam 35:65 Manual</div>
                  </button>
                </div>

                {/* PENGATUR POSISI & UKURAN FACECAM */}
                <div className="space-y-2.5 rounded-lg border border-cyan-500/30 bg-zinc-900/80 p-2.5">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-cyan-300">Posisi & Ukuran Facecam</span>
                    {sourceMode !== "raw_split" && (
                      <button
                        onClick={() => setSourceMode("raw_split")}
                        className="rounded bg-cyan-500 px-2 py-0.5 text-[10px] font-bold text-zinc-950 hover:bg-cyan-400"
                      >
                        Aktifkan Kontrol
                      </button>
                    )}
                  </div>

                  <div>
                    <label className="mb-1 block text-[11px] text-zinc-400">Susunan Layar</label>
                    <select
                      value={camPosition}
                      onChange={(e) => { setSourceMode("raw_split"); setCamPosition(e.target.value as any); }}
                      className="w-full rounded-lg border border-zinc-700 bg-zinc-950 px-2.5 py-1.5 text-zinc-100"
                    >
                      <option value="top">Facecam Atas (35%) - Gameplay Bawah (65%)</option>
                      <option value="bottom">Gameplay Atas (65%) - Facecam Bawah (35%)</option>
                    </select>
                  </div>

                  <div>
                    <label className="mb-1 block text-[11px] text-zinc-400">Preset Sudut Webcam</label>
                    <div className="grid grid-cols-2 gap-1.5">
                      {[
                        { l: "Kanan Bawah", x: 0.98, y: 0.92 },
                        { l: "Kiri Bawah", x: 0.02, y: 0.92 },
                        { l: "Kanan Atas", x: 0.98, y: 0.08 },
                        { l: "Kiri Atas", x: 0.02, y: 0.08 },
                      ].map((p) => (
                        <button
                          key={p.l}
                          onClick={() => { setSourceMode("raw_split"); setCamX(p.x); setCamY(p.y); }}
                          className="rounded border border-zinc-800 bg-zinc-950 py-1 text-[11px] text-zinc-300 hover:border-cyan-500"
                        >
                          {p.l}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div>
                    <div className="mb-1 flex justify-between text-[11px] text-zinc-300">
                      <span>Ukuran / Lebar Area Facecam</span>
                      <span className="font-mono text-cyan-300">{Math.round(camZoom * 100)}% ({(1 / Math.max(0.25, camZoom)).toFixed(1)}x)</span>
                    </div>
                    <input
                      type="range"
                      min={0.25}
                      max={0.95}
                      step={0.01}
                      value={camZoom}
                      onChange={(e) => { setSourceMode("raw_split"); setCamZoom(Number(e.target.value)); }}
                      className="w-full accent-cyan-400"
                    />
                  </div>

                  <div>
                    <div className="mb-1 flex justify-between text-[11px] text-zinc-300">
                      <span>Geser Kiri / Kanan (X)</span>
                      <span className="font-mono text-cyan-300">{Math.round(camX * 100)}%</span>
                    </div>
                    <input
                      type="range"
                      min={0}
                      max={1}
                      step={0.005}
                      value={camX}
                      onChange={(e) => { setSourceMode("raw_split"); setCamX(Number(e.target.value)); }}
                      className="w-full accent-cyan-400"
                    />
                  </div>

                  <div>
                    <div className="mb-1 flex justify-between text-[11px] text-zinc-300">
                      <span>Geser Atas / Bawah (Y)</span>
                      <span className="font-mono text-cyan-300">{Math.round(camY * 100)}%</span>
                    </div>
                    <input
                      type="range"
                      min={0}
                      max={1}
                      step={0.005}
                      value={camY}
                      onChange={(e) => { setSourceMode("raw_split"); setCamY(Number(e.target.value)); }}
                      className="w-full accent-cyan-400"
                    />
                  </div>
                </div>

                <div className="border-t border-zinc-800 pt-3">
                  <div className="mb-1.5 flex items-center justify-between">
                    <span className="font-semibold text-cyan-300">Tambah Media Gambar / Thumbnail</span>
                    <span className="text-[10px] text-zinc-400">Layer V2</span>
                  </div>
                  <button
                    onClick={() => imageInputRef.current?.click()}
                    className="flex w-full items-center justify-center gap-2 rounded-lg border border-dashed border-cyan-500/60 bg-cyan-500/10 py-2.5 font-semibold text-cyan-200 hover:bg-cyan-500/20"
                  >
                    <Upload className="h-4 w-4 text-cyan-400" />
                    <span>Upload Gambar (PNG / JPG / WEBP)</span>
                  </button>

                  {images.length > 0 && (
                    <div className="mt-2.5 space-y-1.5">
                      {images.map((im) => (
                        <div
                          key={im.id}
                          onClick={() => { handleScrub(im.start + 0.05); setSelectedItem({ kind: "image", id: im.id }); }}
                          className={`flex items-center justify-between rounded-lg border p-2 cursor-pointer ${selectedItem?.id === im.id ? "border-cyan-500 bg-cyan-500/10" : "border-zinc-800 bg-zinc-900"}`}
                        >
                          <div className="flex items-center gap-2 min-w-0">
                            <img src={im.imageUrl} alt={im.name} className="h-8 w-8 rounded object-cover bg-black" />
                            <div className="truncate">
                              <div className="truncate font-medium text-zinc-100">{im.name}</div>
                              <div className="text-[10px] text-zinc-400">{im.start.toFixed(1)}s - {im.end.toFixed(1)}s • {im.fullCover ? "Fullscreen" : `${im.scale}%`}</div>
                            </div>
                          </div>
                          <button onClick={(e) => { e.stopPropagation(); setImages((p) => p.filter((x) => x.id !== im.id)); }} className="text-zinc-400 hover:text-rose-400"><Trash2 className="h-3.5 w-3.5" /></button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </>
            )}

            {activeTab === "voice" && (
              <>
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-cyan-300">Text-to-Speech (Teks ke Suara)</span>
                  <span className="rounded bg-cyan-500/15 px-1.5 py-0.5 text-[10px] text-cyan-300">Neural AI</span>
                </div>
                <div>
                  <label className="mb-1 block text-zinc-400">Teks yang Ingin Diucapkan</label>
                  <textarea
                    rows={3}
                    value={ttsText}
                    onChange={(e) => setTtsText(e.target.value)}
                    placeholder="Contoh: Detik-detik momen paling gokil terjadi..."
                    className="w-full rounded-lg border border-zinc-700 bg-zinc-900 p-2 text-xs text-zinc-100 focus:border-cyan-500 focus:outline-none"
                  />
                  <div className="mt-1.5 flex flex-wrap gap-1">
                    {TTS_PRESETS.map((pr, i) => (
                      <button key={i} onClick={() => setTtsText(pr)} className="rounded bg-zinc-800 px-2 py-0.5 text-[10px] text-zinc-300 hover:bg-zinc-700">
                        + {pr.slice(0, 22)}...
                      </button>
                    ))}
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="mb-1 block text-zinc-400">Karakter Suara</label>
                    <select value={ttsVoice} onChange={(e) => setTtsVoice(e.target.value)} className="w-full rounded-lg border border-zinc-700 bg-zinc-900 px-2 py-1.5 text-[11px] text-zinc-100">
                      {TTS_VOICES.map((v) => <option key={v.id} value={v.id}>{v.label}</option>)}
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-zinc-400">Kecepatan Bicara</label>
                    <select value={ttsRate} onChange={(e) => setTtsRate(e.target.value)} className="w-full rounded-lg border border-zinc-700 bg-zinc-900 px-2 py-1.5 text-[11px] text-zinc-100">
                      <option value="-10%">Pelan (-10%)</option>
                      <option value="+0%">Normal (0%)</option>
                      <option value="+10%">Cepat (+10%)</option>
                      <option value="+22%">Enerjik (+22%)</option>
                    </select>
                  </div>
                </div>
                <div className="rounded-lg border border-zinc-800 bg-zinc-900/70 p-2.5 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-zinc-400">Mulai di Detik ke-</span>
                    <div className="flex items-center gap-1">
                      <input type="number" step={0.1} min={0} max={totalDuration} value={ttsStart} onChange={(e) => setTtsStart(Number(e.target.value))} className="w-16 rounded border border-zinc-700 bg-zinc-950 px-1.5 py-0.5 text-right font-mono text-cyan-300" />
                      <button onClick={() => setTtsStart(0)} className="rounded bg-zinc-800 px-1.5 py-0.5 text-[10px] hover:bg-zinc-700">0.0s</button>
                      <button onClick={() => setTtsStart(Number(playhead.toFixed(1)))} className="rounded bg-zinc-800 px-1.5 py-0.5 text-[10px] hover:bg-zinc-700">Playhead</button>
                    </div>
                  </div>
                  <div>
                    <div className="mb-1 flex justify-between text-zinc-400"><span>Volume Suara AI</span><span>{Math.round(ttsVolume * 100)}%</span></div>
                    <input type="range" min={0.5} max={1.8} step={0.05} value={ttsVolume} onChange={(e) => setTtsVolume(Number(e.target.value))} className="w-full accent-cyan-400" />
                  </div>
                </div>
                <button
                  onClick={handleGenerateTts}
                  disabled={ttsLoading || !ttsText.trim()}
                  className="flex w-full items-center justify-center gap-2 rounded-lg bg-cyan-500 py-2 font-bold text-zinc-950 hover:bg-cyan-400 disabled:opacity-50"
                >
                  <Mic className="h-4 w-4" />
                  <span>{ttsLoading ? "Membuat Suara AI..." : "Buat Suara & Tambah ke Timeline"}</span>
                </button>

                {ttsItems.length > 0 && (
                  <div className="space-y-1.5 border-t border-zinc-800 pt-2.5">
                    <div className="font-semibold text-zinc-300">Daftar Voiceover Aktif ({ttsItems.length})</div>
                    {ttsItems.map((item) => (
                      <div key={item.id} onClick={() => { handleScrub(item.start); setSelectedItem({ kind: "tts", id: item.id }); }} className={`rounded-lg border p-2 cursor-pointer ${selectedItem?.id === item.id ? "border-cyan-400 bg-cyan-500/20" : "border-cyan-500/40 bg-cyan-500/10"}`}>
                        <div className="flex items-center justify-between text-[10px] text-cyan-300">
                          <span>Mulai: {item.start.toFixed(1)}s ({item.duration.toFixed(1)}s)</span>
                          <div className="flex items-center gap-2">
                            <button onClick={(e) => { e.stopPropagation(); const a = new Audio(item.audioUrl); a.play().catch(() => {}); }} className="hover:text-white">Putar</button>
                            <button onClick={(e) => { e.stopPropagation(); setTtsItems((p) => p.filter((x) => x.id !== item.id)); }} className="text-rose-400 hover:text-rose-300"><Trash2 className="h-3 w-3" /></button>
                          </div>
                        </div>
                        <div className="mt-1 truncate text-[11px] text-zinc-100">"{item.text}"</div>
                      </div>
                    ))}
                  </div>
                )}
              </>
            )}

            {activeTab === "thumbnail" && (
              <>
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-cyan-300">Pembuat Thumbnail Viral</span>
                  <button onClick={captureFrameForThumbnail} className="flex items-center gap-1 rounded bg-zinc-800 px-2 py-1 text-[11px] text-cyan-300 hover:bg-zinc-700">
                    <Camera className="h-3 w-3" /> Ambil Frame Video
                  </button>
                </div>
                <div className="flex justify-center rounded-lg border border-zinc-800 bg-zinc-950 p-2">
                  <canvas ref={thumbCanvasRef} className="max-h-[210px] w-auto rounded shadow-lg" />
                </div>
                <div className="grid grid-cols-2 gap-1.5">
                  <button onClick={() => setThumbAspect("9:16")} className={`rounded border py-1 text-[11px] ${thumbAspect === "9:16" ? "border-cyan-500 bg-cyan-500/15 text-cyan-300" : "border-zinc-800 bg-zinc-900 text-zinc-400"}`}>9:16 Cover Shorts/Reels</button>
                  <button onClick={() => setThumbAspect("16:9")} className={`rounded border py-1 text-[11px] ${thumbAspect === "16:9" ? "border-cyan-500 bg-cyan-500/15 text-cyan-300" : "border-zinc-800 bg-zinc-900 text-zinc-400"}`}>16:9 YouTube Thumb</button>
                </div>
                <div>
                  <label className="mb-1 block text-zinc-400">Badge Atas (Strip Merah)</label>
                  <input type="text" value={thumbBadge} onChange={(e) => setThumbBadge(e.target.value)} className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1 text-zinc-100" />
                </div>
                <div>
                  <label className="mb-1 block text-zinc-400">Judul Utama Thumbnail</label>
                  <input type="text" value={thumbHeadline} onChange={(e) => setThumbHeadline(e.target.value)} className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1 text-zinc-100" />
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="mb-1 block text-zinc-400">Warna Judul</label>
                    <div className="flex gap-1.5">
                      {["#FACC15", "#FFFFFF", "#00E5FF", "#FB7185"].map((c) => (
                        <button key={c} onClick={() => setThumbColor(c)} style={{ backgroundColor: c }} className={`h-6 w-6 rounded-full border-2 ${thumbColor === c ? "border-white scale-110" : "border-zinc-700"}`} />
                      ))}
                    </div>
                  </div>
                  <div>
                    <label className="mb-1 block text-zinc-400">Posisi Teks</label>
                    <select value={thumbPos} onChange={(e) => setThumbPos(e.target.value as any)} className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1 text-[11px]">
                      <option value="top">Atas</option>
                      <option value="center">Tengah</option>
                      <option value="bottom">Bawah</option>
                    </select>
                  </div>
                </div>
                <div className="flex items-center justify-between">
                  <select value={thumbSticker} onChange={(e) => setThumbSticker(e.target.value)} className="rounded border border-zinc-700 bg-zinc-900 px-2 py-1 text-[11px]">
                    <option value="NONE">Tanpa Stiker Sudut</option>
                    <option value="😱 OMG!">😱 OMG!</option>
                    <option value="🔥 VIRAL">🔥 VIRAL</option>
                    <option value="💀 PARAH!">💀 PARAH!</option>
                    <option value="⚡ CLUTCH">⚡ CLUTCH</option>
                  </select>
                  <label className="flex items-center gap-1.5 text-[11px] text-zinc-300 cursor-pointer">
                    <input type="checkbox" checked={thumbBoost} onChange={(e) => setThumbBoost(e.target.checked)} className="accent-cyan-400" />
                    Kontras HD
                  </label>
                </div>
                <button onClick={handleDownloadThumbnail} className="flex w-full items-center justify-center gap-1.5 rounded-lg bg-emerald-600 py-2 font-bold text-white hover:bg-emerald-500">
                  <Download className="h-4 w-4" /> Download Thumbnail (PNG)
                </button>
              </>
            )}

            {activeTab === "audio" && (
              <>
                <div className="font-semibold text-zinc-200">Musik Latar / Sound Effect & Volume</div>
                <button onClick={() => audioInputRef.current?.click()} className="flex w-full items-center justify-center gap-2 rounded-lg border border-dashed border-cyan-500/60 bg-cyan-500/10 py-3 font-semibold text-cyan-200 hover:bg-cyan-500/20">
                  <Upload className="h-4 w-4 text-cyan-400" />
                  <span>{hasBgm ? "Ganti File Audio / SFX" : "Upload BGM / Sound Effect (MP3/WAV)"}</span>
                </button>

                {hasBgm && (
                  <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-2.5 space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <div className="min-w-0">
                        <div className="truncate font-semibold text-amber-200">{audioName || "Audio BGM"}</div>
                        <div className="text-[10px] text-amber-300/80">Mulai {bgmStart.toFixed(1)}s — Selesai {bgmEnd.toFixed(1)}s</div>
                      </div>
                      <div className="flex items-center gap-1.5 shrink-0">
                        <button onClick={handleTestPlayBgm} className="rounded bg-amber-500 px-2 py-1 text-[10px] font-bold text-zinc-950 hover:bg-amber-400">
                          Tes Suara
                        </button>
                        <button onClick={handleRemoveBgm} title="Hapus Audio" className="rounded bg-rose-600/80 p-1 text-white hover:bg-rose-500">
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  </div>
                )}

                <div>
                  <div className="mb-1 flex justify-between text-zinc-400"><span>Volume Suara Asli Video</span><span>{Math.round(origVolume * 100)}%</span></div>
                  <input type="range" min={0} max={1.5} step={0.05} value={origVolume} onChange={(e) => setOrigVolume(Number(e.target.value))} className="w-full accent-cyan-400" />
                </div>
                <div>
                  <div className="mb-1 flex justify-between text-zinc-400"><span>Volume Musik Latar / SFX</span><span>{Math.round(musicVolume * 100)}%</span></div>
                  <input type="range" min={0} max={1.5} step={0.05} value={musicVolume} onChange={(e) => setMusicVolume(Number(e.target.value))} className="w-full accent-amber-400" />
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
                <div className="grid grid-cols-2 gap-1.5">
                  <button
                    onClick={handleSelectAllSubtitles}
                    className={`flex items-center justify-center gap-1 rounded py-1.5 text-[11px] font-semibold ${selectedSubIds.length === subtitles.length && subtitles.length > 0 ? "bg-purple-500 text-white" : "bg-zinc-800 text-purple-300 hover:bg-zinc-700"}`}
                  >
                    <CheckSquare className="h-3.5 w-3.5" />
                    <span>{selectedSubIds.length === subtitles.length && subtitles.length > 0 ? "Batal Blok Semua" : "Blok Semua CC"}</span>
                  </button>
                  <button
                    onClick={handleAlignSubtitlesToV1}
                    className="rounded bg-zinc-800 py-1.5 text-[11px] font-semibold text-cyan-300 hover:bg-zinc-700"
                  >
                    Samakan ke V1
                  </button>
                </div>
                <div className="rounded-lg border border-zinc-800 bg-zinc-900/70 p-2">
                  <div className="mb-1 flex justify-between text-[11px] text-zinc-400"><span>Posisi Vertikal Subtitle</span><span>{subY}%</span></div>
                  <input type="range" min={15} max={85} step={1} value={subY} onChange={(e) => setSubY(Number(e.target.value))} className="w-full accent-cyan-400" />
                </div>
                <div className="space-y-2 max-h-[240px] overflow-y-auto pr-1">
                  {subtitles.map((s) => (
                    <div key={s.id} onClick={() => { handleScrub(s.start + 0.05); setSelectedSubIds([s.id]); setSelectedItem({ kind: "subtitle", id: s.id }); }} className={`rounded-lg border p-2 ${selectedSubIds.includes(s.id) ? "border-cyan-500 bg-cyan-500/10" : "border-zinc-800 bg-zinc-900"}`}>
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

        {/* PLAYER TENGAH */}
        <div className="flex min-w-0 flex-1 flex-col bg-[#0a0c0f]">
          <div className="flex h-8 items-center justify-between border-b border-zinc-800/80 px-4 text-[11px] text-zinc-400">
            <span>{sourceMode === "raw_split" ? "Player - Tarik kotak Facecam / Teks / Gambar langsung di layar" : "Player - Geser teks/gambar langsung di layar"}</span>
            <span>9:16 Vertical (1080x1920)</span>
          </div>
          <div className="flex min-h-0 flex-1 items-center justify-center p-2.5">
            <div ref={playerBoxRef} className="relative aspect-[9/16] h-full max-h-[400px] overflow-hidden rounded-xl border border-zinc-700/80 bg-black shadow-2xl">
              <div className={`h-full w-full transition-opacity duration-75 ${activeSegAtPlayhead ? "opacity-100" : "opacity-0"}`}>
                {sourceMode === "raw_split" ? (
                  <div className="flex h-full w-full flex-col">
                    <div
                      onMouseDown={(e) => {
                        if (camPosition === "top") {
                          e.stopPropagation();
                          setCanvasDrag({ kind: "facecam", id: "facecam", startX: e.clientX, startY: e.clientY, origX: camX, origY: camY });
                        }
                      }}
                      title={camPosition === "top" ? "Klik & geser untuk mengatur posisi Facecam" : undefined}
                      className={`group relative w-full overflow-hidden ${camPosition === "top" ? "h-[35%] cursor-move" : "h-[65%]"}`}
                    >
                      <video
                        ref={topVideoRef}
                        src={videoSrc}
                        crossOrigin="anonymous"
                        playsInline
                        preload="auto"
                        onLoadedMetadata={(e) => {
                          const dur = e.currentTarget.duration;
                          if (isFinite(dur) && dur > 0 && clipStart >= dur - 0.5) { setSourceOffset(clipStart); e.currentTarget.currentTime = 0; }
                          else { setSourceOffset(0); e.currentTarget.currentTime = clipStart; }
                        }}
                        style={{ filter: activeFilterCss, transform: camPosition === "top" ? `scale(${(1 / Math.max(0.25, camZoom)).toFixed(2)})` : "scale(1.08)", transformOrigin: camPosition === "top" ? `${Math.round(camX * 100)}% ${Math.round(camY * 100)}%` : "50% 50%" }}
                        className="h-full w-full object-cover"
                      />
                      {camPosition === "top" && (
                        <div className="pointer-events-none absolute right-1.5 top-1.5 flex items-center gap-1 rounded bg-black/65 px-1.5 py-0.5 text-[9px] font-semibold text-cyan-300 opacity-0 transition-opacity group-hover:opacity-100">
                          <Move className="h-2.5 w-2.5" /> Geser Facecam
                        </div>
                      )}
                    </div>
                    <div
                      onMouseDown={(e) => {
                        if (camPosition === "bottom") {
                          e.stopPropagation();
                          setCanvasDrag({ kind: "facecam", id: "facecam", startX: e.clientX, startY: e.clientY, origX: camX, origY: camY });
                        }
                      }}
                      title={camPosition === "bottom" ? "Klik & geser untuk mengatur posisi Facecam" : undefined}
                      className={`group relative w-full overflow-hidden border-t border-white/15 ${camPosition === "top" ? "h-[65%]" : "h-[35%] cursor-move"}`}
                    >
                      <video
                        ref={botVideoRef}
                        src={videoSrc}
                        crossOrigin="anonymous"
                        playsInline
                        muted
                        preload="auto"
                        style={{ filter: activeFilterCss, transform: camPosition === "bottom" ? `scale(${(1 / Math.max(0.25, camZoom)).toFixed(2)})` : "scale(1.08)", transformOrigin: camPosition === "bottom" ? `${Math.round(camX * 100)}% ${Math.round(camY * 100)}%` : "50% 50%" }}
                        className="h-full w-full object-cover"
                      />
                      {camPosition === "bottom" && (
                        <div className="pointer-events-none absolute right-1.5 top-1.5 flex items-center gap-1 rounded bg-black/65 px-1.5 py-0.5 text-[9px] font-semibold text-cyan-300 opacity-0 transition-opacity group-hover:opacity-100">
                          <Move className="h-2.5 w-2.5" /> Geser Facecam
                        </div>
                      )}
                    </div>
                  </div>
                ) : (
                  <video
                    ref={singleVideoRef}
                    src={videoSrc}
                    crossOrigin="anonymous"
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
              </div>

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

              {/* Gambar Overlay */}
              {activeImages.map((im) => (
                <img
                  key={im.id}
                  src={im.imageUrl}
                  alt={im.name}
                  draggable={false}
                  onMouseDown={(e) => {
                    e.stopPropagation();
                    setSelectedItem({ kind: "image", id: im.id });
                    if (!im.fullCover) {
                      setCanvasDrag({ kind: "image", id: im.id, startX: e.clientX, startY: e.clientY, origX: im.x, origY: im.y });
                    }
                  }}
                  style={
                    im.fullCover
                      ? { inset: 0, width: "100%", height: "100%" }
                      : { left: `${im.x}%`, top: `${im.y}%`, width: `${im.scale}%`, maxWidth: "none" }
                  }
                  className={`absolute z-20 ${im.fullCover ? "object-cover" : "-translate-x-1/2 -translate-y-1/2 cursor-move object-contain"} shadow-lg ${selectedItem?.id === im.id ? "ring-2 ring-cyan-400" : ""}`}
                />
              ))}

              {/* Teks Overlay */}
              {activeTexts.map((t) => (
                <div
                  key={t.id}
                  onMouseDown={(e) => {
                    e.stopPropagation();
                    setSelectedItem({ kind: "text", id: t.id });
                    setCanvasDrag({ kind: "text", id: t.id, startX: e.clientX, startY: e.clientY, origX: t.x, origY: t.y });
                  }}
                  style={{ left: `${t.x}%`, top: `${t.y}%`, color: t.color, backgroundColor: t.bg }}
                  className={`absolute z-20 -translate-x-1/2 -translate-y-1/2 cursor-move rounded px-2 py-0.5 text-center text-xs font-extrabold shadow ${selectedItem?.id === t.id ? "ring-2 ring-cyan-400" : ""}`}
                >
                  {t.text}
                </div>
              ))}

              {/* Sticker Overlay */}
              {activeStickers.map((s) => (
                <div
                  key={s.id}
                  onMouseDown={(e) => {
                    e.stopPropagation();
                    setSelectedItem({ kind: "sticker", id: s.id });
                    setCanvasDrag({ kind: "sticker", id: s.id, startX: e.clientX, startY: e.clientY, origX: s.x, origY: s.y });
                  }}
                  style={{ left: `${s.x}%`, top: `${s.y}%` }}
                  className={`absolute z-20 -translate-x-1/2 -translate-y-1/2 cursor-move rounded-full bg-zinc-950/85 px-2.5 py-1 text-xs font-black text-amber-300 ring-1 ring-amber-400/60 shadow-lg ${selectedItem?.id === s.id ? "ring-2 ring-cyan-400" : ""}`}
                >
                  {s.label}
                </div>
              ))}

              {/* Subtitle Karaoke */}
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

          <div className="flex h-9 items-center justify-between border-t border-zinc-800/80 bg-[#12151a] px-4 text-xs">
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

        {/* INSPECTOR KANAN */}
        <div className="hidden w-[280px] shrink-0 flex-col border-l border-zinc-800 bg-[#14171c] lg:flex">
          <div className="flex h-8 items-center border-b border-zinc-800 px-3.5 text-xs font-semibold text-cyan-400">Details & Inspector</div>
          <div className="flex-1 space-y-3 overflow-y-auto p-3.5 text-xs">
            {selectedImageObj ? (
              <div className="space-y-2.5">
                <div className="font-semibold text-cyan-300">Edit Gambar / Thumbnail</div>
                <div className="truncate text-[11px] text-zinc-300">{selectedImageObj.name}</div>
                <div className="grid grid-cols-2 gap-1.5">
                  <button
                    onClick={() => setImages((p) => p.map((x) => (x.id === selectedImageObj.id ? { ...x, x: 50, y: 50, scale: 100, fullCover: true } : x)))}
                    className={`flex items-center justify-center gap-1 rounded py-1.5 font-semibold ${selectedImageObj.fullCover ? "bg-cyan-500 text-zinc-950" : "bg-zinc-800 text-cyan-300 hover:bg-zinc-700"}`}
                  >
                    <Maximize2 className="h-3.5 w-3.5" /> Fullscreen 100%
                  </button>
                  <button
                    onClick={() => setImages((p) => p.map((x) => (x.id === selectedImageObj.id ? { ...x, x: 50, y: 50, scale: 100, fullCover: false } : x)))}
                    className="rounded bg-zinc-800 py-1.5 font-medium text-zinc-200 hover:bg-zinc-700"
                  >
                    Lebar 100%
                  </button>
                </div>
                <div className="grid grid-cols-2 gap-1.5">
                  <div>
                    <label className="text-[10px] text-zinc-400">Mulai (s)</label>
                    <input type="number" step={0.1} min={0} max={totalDuration} value={selectedImageObj.start} onChange={(e) => setImages((p) => p.map((x) => (x.id === selectedImageObj.id ? { ...x, start: Number(e.target.value) } : x)))} className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1" />
                  </div>
                  <div>
                    <label className="text-[10px] text-zinc-400">Selesai (s)</label>
                    <input type="number" step={0.1} min={0} max={totalDuration} value={selectedImageObj.end} onChange={(e) => setImages((p) => p.map((x) => (x.id === selectedImageObj.id ? { ...x, end: Number(e.target.value) } : x)))} className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1" />
                  </div>
                </div>
                <div>
                  <label className="text-[10px] text-zinc-400">Ukuran / Zoom ({selectedImageObj.scale}%)</label>
                  <input type="range" min={10} max={160} value={selectedImageObj.scale} onChange={(e) => setImages((p) => p.map((x) => (x.id === selectedImageObj.id ? { ...x, scale: Number(e.target.value), fullCover: false } : x)))} className="w-full accent-cyan-400" />
                </div>
                <div>
                  <label className="text-[10px] text-zinc-400">Posisi X ({selectedImageObj.x}%)</label>
                  <input type="range" min={0} max={100} value={selectedImageObj.x} onChange={(e) => setImages((p) => p.map((x) => (x.id === selectedImageObj.id ? { ...x, x: Number(e.target.value), fullCover: false } : x)))} className="w-full accent-cyan-400" />
                </div>
                <div>
                  <label className="text-[10px] text-zinc-400">Posisi Y ({selectedImageObj.y}%)</label>
                  <input type="range" min={0} max={100} value={selectedImageObj.y} onChange={(e) => setImages((p) => p.map((x) => (x.id === selectedImageObj.id ? { ...x, y: Number(e.target.value), fullCover: false } : x)))} className="w-full accent-cyan-400" />
                </div>
                <button onClick={() => { setImages((p) => p.filter((x) => x.id !== selectedImageObj.id)); setSelectedItem(null); }} className="w-full rounded bg-rose-600/20 py-1.5 text-rose-400 hover:bg-rose-600/30">Hapus Gambar</button>
              </div>
            ) : selectedSubIds.length > 1 ? (
              <div className="space-y-2.5">
                <div className="font-semibold text-purple-300">Grup Subtitle Terblok ({selectedSubIds.length} baris)</div>
                <p className="text-[11px] text-zinc-400">Tarik blok mana saja di track <b>CC - SUBTITLE</b> untuk menggeser semuanya serentak, atau gunakan tombol di bawah:</p>
                <div className="grid grid-cols-4 gap-1">
                  <button onClick={() => handleShiftSelectedSubtitles(-0.5)} className="rounded bg-zinc-800 py-1.5 text-[11px] hover:bg-zinc-700">-0.5s</button>
                  <button onClick={() => handleShiftSelectedSubtitles(-0.1)} className="rounded bg-zinc-800 py-1.5 text-[11px] hover:bg-zinc-700">-0.1s</button>
                  <button onClick={() => handleShiftSelectedSubtitles(0.1)} className="rounded bg-zinc-800 py-1.5 text-[11px] hover:bg-zinc-700">+0.1s</button>
                  <button onClick={() => handleShiftSelectedSubtitles(0.5)} className="rounded bg-zinc-800 py-1.5 text-[11px] hover:bg-zinc-700">+0.5s</button>
                </div>
                <button onClick={handleAlignSubtitlesToV1} className="w-full rounded bg-cyan-500 py-1.5 font-bold text-zinc-950 hover:bg-cyan-400">
                  Samakan Awal Subtitle dengan V1
                </button>
                <button onClick={() => { setSelectedSubIds([]); setSelectedItem(null); }} className="w-full rounded bg-zinc-800 py-1.5 text-zinc-300 hover:bg-zinc-700">
                  Lepas Blok Semua
                </button>
              </div>
            ) : selectedSegObj ? (
              <div className="space-y-2.5">
                <div className="font-semibold text-cyan-300">Edit Potongan Video (V1)</div>
                <div>
                  <label className="text-[10px] text-zinc-400">Mulai di Timeline (detik)</label>
                  <input type="number" step={0.1} min={0} value={selectedSegObj.timelineStart} onChange={(e) => setSegments((p) => p.map((x) => (x.id === selectedSegObj.id ? { ...x, timelineStart: Math.max(0, Number(e.target.value)) } : x)))} className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1" />
                </div>
                <div className="grid grid-cols-2 gap-1.5">
                  <div>
                    <label className="text-[10px] text-zinc-400">In Sumber (s)</label>
                    <input type="number" step={0.1} min={clipStart} max={selectedSegObj.end - 0.2} value={selectedSegObj.start} onChange={(e) => setSegments((p) => p.map((x) => (x.id === selectedSegObj.id ? { ...x, start: Number(e.target.value) } : x)))} className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1" />
                  </div>
                  <div>
                    <label className="text-[10px] text-zinc-400">Out Sumber (s)</label>
                    <input type="number" step={0.1} min={selectedSegObj.start + 0.2} max={clipEnd} value={selectedSegObj.end} onChange={(e) => setSegments((p) => p.map((x) => (x.id === selectedSegObj.id ? { ...x, end: Number(e.target.value) } : x)))} className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1" />
                  </div>
                </div>
                <button onClick={() => setSegments((p) => p.map((x) => (x.id === selectedSegObj.id ? { ...x, timelineStart: 0 } : x)))} className="w-full rounded bg-zinc-800 py-1.5 text-zinc-200 hover:bg-zinc-700">Kembalikan ke 0.0s</button>
              </div>
            ) : selectedItem?.kind === "orig-audio" ? (
              <div className="space-y-2.5">
                <div className="font-semibold text-teal-300">Edit Audio Klip (A1)</div>
                <div className="grid grid-cols-2 gap-1.5">
                  <div>
                    <label className="text-[10px] text-zinc-400">Mulai (s)</label>
                    <input type="number" step={0.1} min={0} value={origAudioStart} onChange={(e) => setOrigAudioStart(Math.max(0, Number(e.target.value)))} className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1" />
                  </div>
                  <div>
                    <label className="text-[10px] text-zinc-400">Selesai (s)</label>
                    <input type="number" step={0.1} min={origAudioStart + 0.2} value={origAudioEnd} onChange={(e) => setOrigAudioEnd(Number(e.target.value))} className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1" />
                  </div>
                </div>
                <div>
                  <label className="text-[10px] text-zinc-400">Volume Suara Asli ({Math.round(origVolume * 100)}%)</label>
                  <input type="range" min={0} max={1.5} step={0.05} value={origVolume} onChange={(e) => setOrigVolume(Number(e.target.value))} className="w-full accent-teal-400" />
                </div>
              </div>
            ) : selectedItem?.kind === "bgm-audio" ? (
              <div className="space-y-2.5">
                <div className="font-semibold text-amber-300">Edit Musik Latar / SFX</div>
                <div className="truncate text-[11px] text-zinc-300">{audioName}</div>
                <button onClick={handleTestPlayBgm} className="w-full rounded bg-amber-500/20 py-1.5 font-semibold text-amber-200 hover:bg-amber-500/30">
                  Putar Tes Audio
                </button>
                <div className="grid grid-cols-2 gap-1.5">
                  <div>
                    <label className="text-[10px] text-zinc-400">Mulai (s)</label>
                    <input type="number" step={0.1} min={0} value={bgmStart} onChange={(e) => setBgmStart(Math.max(0, Number(e.target.value)))} className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1" />
                  </div>
                  <div>
                    <label className="text-[10px] text-zinc-400">Selesai (s)</label>
                    <input type="number" step={0.1} min={bgmStart + 0.2} value={bgmEnd} onChange={(e) => setBgmEnd(Number(e.target.value))} className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1" />
                  </div>
                </div>
                <div>
                  <label className="text-[10px] text-zinc-400">Volume BGM / SFX ({Math.round(musicVolume * 100)}%)</label>
                  <input type="range" min={0} max={1.5} step={0.05} value={musicVolume} onChange={(e) => setMusicVolume(Number(e.target.value))} className="w-full accent-amber-400" />
                </div>
                <button onClick={handleRemoveBgm} className="w-full rounded bg-rose-600/25 py-1.5 font-semibold text-rose-300 hover:bg-rose-600/40">
                  Hapus Audio / BGM
                </button>
              </div>
            ) : selectedTextObj ? (
              <div className="space-y-2.5">
                <div className="font-semibold text-zinc-200">Edit Teks Terpilih</div>
                <input type="text" value={selectedTextObj.text} onChange={(e) => setTexts((p) => p.map((t) => (t.id === selectedTextObj.id ? { ...t, text: e.target.value } : t)))} className="w-full rounded border border-zinc-700 bg-zinc-900 px-2.5 py-1.5" />
                <div className="grid grid-cols-2 gap-1.5">
                  <div>
                    <label className="text-[10px] text-zinc-400">Mulai (s)</label>
                    <input type="number" step={0.1} value={selectedTextObj.start} onChange={(e) => setTexts((p) => p.map((t) => (t.id === selectedTextObj.id ? { ...t, start: Number(e.target.value) } : t)))} className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1" />
                  </div>
                  <div>
                    <label className="text-[10px] text-zinc-400">Selesai (s)</label>
                    <input type="number" step={0.1} value={selectedTextObj.end} onChange={(e) => setTexts((p) => p.map((t) => (t.id === selectedTextObj.id ? { ...t, end: Number(e.target.value) } : t)))} className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1" />
                  </div>
                </div>
                <div>
                  <label className="text-[10px] text-zinc-400">Posisi X ({selectedTextObj.x}%)</label>
                  <input type="range" min={10} max={90} value={selectedTextObj.x} onChange={(e) => setTexts((p) => p.map((t) => (t.id === selectedTextObj.id ? { ...t, x: Number(e.target.value) } : t)))} className="w-full accent-cyan-400" />
                </div>
                <div>
                  <label className="text-[10px] text-zinc-400">Posisi Y ({selectedTextObj.y}%)</label>
                  <input type="range" min={8} max={92} value={selectedTextObj.y} onChange={(e) => setTexts((p) => p.map((t) => (t.id === selectedTextObj.id ? { ...t, y: Number(e.target.value) } : t)))} className="w-full accent-cyan-400" />
                </div>
                <button onClick={() => { setTexts((p) => p.filter((t) => t.id !== selectedTextObj.id)); setSelectedItem(null); }} className="w-full rounded bg-rose-600/20 py-1.5 text-rose-400">Hapus Teks</button>
              </div>
            ) : selectedStickerObj ? (
              <div className="space-y-2.5">
                <div className="font-semibold text-zinc-200">Edit Sticker ({selectedStickerObj.label})</div>
                <div className="grid grid-cols-2 gap-1.5">
                  <div>
                    <label className="text-[10px] text-zinc-400">Mulai (s)</label>
                    <input type="number" step={0.1} value={selectedStickerObj.start} onChange={(e) => setStickers((p) => p.map((s) => (s.id === selectedStickerObj.id ? { ...s, start: Number(e.target.value) } : s)))} className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1" />
                  </div>
                  <div>
                    <label className="text-[10px] text-zinc-400">Selesai (s)</label>
                    <input type="number" step={0.1} value={selectedStickerObj.end} onChange={(e) => setStickers((p) => p.map((s) => (s.id === selectedStickerObj.id ? { ...s, end: Number(e.target.value) } : s)))} className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1" />
                  </div>
                </div>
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
              <div className="space-y-2.5">
                <div className="font-semibold text-zinc-200">Edit Baris Subtitle</div>
                <textarea rows={3} value={selectedSubObj.text} onChange={(e) => setSubtitles((p) => p.map((s) => (s.id === selectedSubObj.id ? { ...s, text: e.target.value } : s)))} className="w-full rounded border border-zinc-700 bg-zinc-900 p-2" />
                <div className="grid grid-cols-2 gap-1.5">
                  <div>
                    <label className="text-[10px] text-zinc-400">Mulai (s)</label>
                    <input type="number" step={0.1} value={selectedSubObj.start} onChange={(e) => setSubtitles((p) => p.map((s) => (s.id === selectedSubObj.id ? { ...s, start: Number(e.target.value) } : s)))} className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1" />
                  </div>
                  <div>
                    <label className="text-[10px] text-zinc-400">Selesai (s)</label>
                    <input type="number" step={0.1} value={selectedSubObj.end} onChange={(e) => setSubtitles((p) => p.map((s) => (s.id === selectedSubObj.id ? { ...s, end: Number(e.target.value) } : s)))} className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1" />
                  </div>
                </div>
                <button onClick={handleSelectAllSubtitles} className="w-full rounded bg-purple-500/25 py-1.5 font-semibold text-purple-200 hover:bg-purple-500/35">
                  Blok Semua Subtitle ({subtitles.length})
                </button>
                <button onClick={() => { setSubtitles((p) => p.filter((s) => s.id !== selectedSubObj.id)); setSelectedItem(null); }} className="w-full rounded bg-rose-600/20 py-1.5 text-rose-400">Hapus Subtitle</button>
              </div>
            ) : selectedTtsObj ? (
              <div className="space-y-2.5">
                <div className="font-semibold text-cyan-300">Edit Voice AI (TTS)</div>
                <div className="rounded bg-zinc-900 p-2 text-[11px] text-zinc-200">"{selectedTtsObj.text}"</div>
                <div>
                  <label className="text-[10px] text-zinc-400">Mulai di Detik ({selectedTtsObj.start}s)</label>
                  <input type="number" step={0.1} min={0} max={totalDuration} value={selectedTtsObj.start} onChange={(e) => setTtsItems((p) => p.map((x) => (x.id === selectedTtsObj.id ? { ...x, start: Number(e.target.value) } : x)))} className="w-full rounded border border-zinc-700 bg-zinc-900 px-2 py-1" />
                </div>
                <div>
                  <label className="text-[10px] text-zinc-400">Volume ({Math.round(selectedTtsObj.volume * 100)}%)</label>
                  <input type="range" min={0.4} max={1.8} step={0.05} value={selectedTtsObj.volume} onChange={(e) => setTtsItems((p) => p.map((x) => (x.id === selectedTtsObj.id ? { ...x, volume: Number(e.target.value) } : x)))} className="w-full accent-cyan-400" />
                </div>
                <button onClick={() => { setTtsItems((p) => p.filter((x) => x.id !== selectedTtsObj.id)); setSelectedItem(null); }} className="w-full rounded bg-rose-600/20 py-1.5 text-rose-400">Hapus Suara AI</button>
              </div>
            ) : (
              <div className="space-y-2 text-zinc-400">
                <div className="flex justify-between"><span>Nama Klip</span><span className="font-medium text-zinc-200 truncate max-w-[140px]">{activeClip?.title || `Klip #${selectedClipIndex + 1}`}</span></div>
                <div className="flex justify-between"><span>Segmen Video</span><span className="text-zinc-200">{segments.length} segmen</span></div>
                <div className="flex justify-between"><span>Gambar Overlay</span><span className="text-cyan-300">{images.length} gambar</span></div>
                <div className="flex justify-between"><span>Voice AI (TTS)</span><span className="text-cyan-300">{ttsItems.length} suara</span></div>
                <div className="flex justify-between"><span>Durasi Total</span><span className="text-zinc-200">{totalDuration.toFixed(1)} detik</span></div>

                {/* QUICK FACECAM ADJUSTER DI INSPECTOR */}
                <div className="mt-2 space-y-2 rounded-lg border border-zinc-800 bg-zinc-900/80 p-2.5">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-cyan-300">Facecam Framing</span>
                    <button
                      onClick={() => setSourceMode(sourceMode === "raw_split" ? "ai_clip" : "raw_split")}
                      className="rounded bg-zinc-800 px-1.5 py-0.5 text-[10px] text-cyan-300 hover:bg-zinc-700"
                    >
                      {sourceMode === "raw_split" ? "Manual Aktif" : "Ubah Manual"}
                    </button>
                  </div>
                  <div>
                    <div className="flex justify-between text-[10px]"><span>Zoom Facecam</span><span>{Math.round(camZoom * 100)}%</span></div>
                    <input type="range" min={0.25} max={0.95} step={0.01} value={camZoom} onChange={(e) => { setSourceMode("raw_split"); setCamZoom(Number(e.target.value)); }} className="w-full accent-cyan-400" />
                  </div>
                  <div className="grid grid-cols-2 gap-1.5">
                    <div>
                      <div className="text-[10px]">Posisi X ({Math.round(camX * 100)}%)</div>
                      <input type="range" min={0} max={1} step={0.005} value={camX} onChange={(e) => { setSourceMode("raw_split"); setCamX(Number(e.target.value)); }} className="w-full accent-cyan-400" />
                    </div>
                    <div>
                      <div className="text-[10px]">Posisi Y ({Math.round(camY * 100)}%)</div>
                      <input type="range" min={0} max={1} step={0.005} value={camY} onChange={(e) => { setSourceMode("raw_split"); setCamY(Number(e.target.value)); }} className="w-full accent-cyan-400" />
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* TIMELINE MULTI-TRACK DRAGGABLE */}
      <div className="flex h-[270px] shrink-0 flex-col border-t border-zinc-800 bg-[#12151a]">
        <div className="flex h-9 shrink-0 items-center justify-between border-b border-zinc-800 px-3 text-xs">
          <div className="flex items-center gap-1.5">
            <button onClick={handleSplitAtPlayhead} className="flex items-center gap-1 rounded bg-zinc-800 px-2.5 py-1 font-medium text-zinc-100 hover:bg-cyan-500 hover:text-zinc-950"><Scissors className="h-3.5 w-3.5" /> Potong (Split)</button>
            <button onClick={handleDeleteSelected} disabled={!canDeleteSelected} className="flex items-center gap-1 rounded bg-zinc-800 px-2.5 py-1 text-zinc-200 hover:bg-rose-600 disabled:opacity-40"><Trash2 className="h-3.5 w-3.5" /> Hapus</button>
            <button
              onClick={handleSelectAllSubtitles}
              className={`flex items-center gap-1 rounded px-2 py-1 font-semibold ${selectedSubIds.length === subtitles.length && subtitles.length > 0 ? "bg-purple-500 text-white ring-1 ring-purple-300" : "bg-zinc-800/90 text-purple-300 hover:bg-zinc-700"}`}
            >
              <CheckSquare className="h-3.5 w-3.5" />
              <span>{selectedSubIds.length > 1 ? `Terblok (${selectedSubIds.length} CC)` : "Blok Semua CC"}</span>
            </button>
            <button onClick={handleAlignSubtitlesToV1} title="Geser semua subtitle agar sejajar dengan awal V1" className="rounded bg-zinc-800/90 px-2 py-1 text-purple-200 hover:bg-zinc-700">
              Samakan CC → V1
            </button>
            <button onClick={() => imageInputRef.current?.click()} className="flex items-center gap-1 rounded bg-zinc-800/90 px-2 py-1 text-emerald-300 hover:bg-zinc-700"><ImageIcon className="h-3.5 w-3.5" /> + Gambar</button>
            <button onClick={() => { setTtsStart(Number(playhead.toFixed(1))); setActiveTab("voice"); }} className="flex items-center gap-1 rounded bg-zinc-800/90 px-2 py-1 text-cyan-300 hover:bg-zinc-700"><Mic className="h-3.5 w-3.5" /> + Voice AI</button>
            <button onClick={() => audioInputRef.current?.click()} className="flex items-center gap-1 rounded bg-zinc-800/90 px-2 py-1 text-amber-300 hover:bg-zinc-700"><Music className="h-3.5 w-3.5" /> + Audio</button>
            <button
              onClick={() => {
                setSegments([{ id: "seg-1", start: clipStart, end: clipEnd, timelineStart: 0 }]);
                setSelectedSegId("seg-1");
                setSelectedSubIds([]);
                setOrigAudioStart(0);
                setOrigAudioEnd(baseDuration);
                setBgmStart(0);
                setBgmEnd(baseDuration);
                handleScrub(0);
              }}
              className="flex items-center gap-1 rounded bg-zinc-800/80 px-2 py-1 text-zinc-400 hover:text-white"
            >
              <RotateCcw className="h-3 w-3" /> Reset
            </button>
          </div>
          <div className="flex items-center gap-2 text-[11px] text-zinc-400">
            <span>Zoom</span>
            <input type="range" min={8} max={36} value={zoomPx} onChange={(e) => setZoomPx(Number(e.target.value))} className="w-24 accent-cyan-400" />
          </div>
        </div>

        <div className="flex min-h-0 flex-1 overflow-x-auto overflow-y-hidden">
          {/* KOLOM LABEL TRACK KIRI (STICKY) */}
          <div className="sticky left-0 z-30 flex w-28 shrink-0 flex-col justify-between border-r border-zinc-800 bg-[#14171c] px-2 py-1.5 text-[9px] font-bold tracking-wide">
            <div className="h-4 text-zinc-500">WAKTU</div>
            <div className="flex h-6 items-center text-emerald-400">V2 - GAMBAR</div>
            <div className="flex h-6 items-center text-amber-400">T - TEKS/STIKER</div>
            <div className="flex h-6 items-center justify-between text-purple-400">
              <span>CC - SUBTITLE</span>
              <button onClick={handleSelectAllSubtitles} title="Blok semua subtitle" className="rounded bg-purple-500/20 px-1 text-[8px] text-purple-200 hover:bg-purple-500/40">ALL</button>
            </div>
            <div className="flex h-7 items-center text-cyan-400">V1 - VIDEO</div>
            <div className="flex h-6 items-center text-sky-400">VOICE AI (TTS)</div>
            <div className="flex h-11 items-center text-teal-400">A1 - AUDIO/BGM</div>
          </div>

          {/* AREA TRACK DRAGGABLE */}
          <div style={{ width: `${Math.max(820, totalDuration * zoomPx + 160)}px` }} className="relative flex flex-col justify-between px-3 py-1.5">
            {/* Ruler Waktu */}
            <div onClick={(e) => { const r = e.currentTarget.getBoundingClientRect(); handleScrub((e.clientX - r.left) / zoomPx); }} className="relative h-4 cursor-pointer border-b border-zinc-800 text-[10px] text-zinc-500">
              {Array.from({ length: Math.ceil(totalDuration) + 1 }).map((_, sec) => (
                <div key={sec} style={{ left: `${sec * zoomPx}px` }} className="absolute top-0 flex flex-col items-start">
                  <div className="h-1.5 w-px bg-zinc-700" />{sec % 2 === 0 && <span>{sec}s</span>}
                </div>
              ))}
            </div>

            {/* Track V2: Gambar Overlay */}
            <div className="relative h-6 rounded bg-zinc-900/70">
              {images.map((im) => (
                <div
                  key={im.id}
                  title={`Geser atau tarik tepi: ${im.name}`}
                  onMouseDown={(e) => {
                    e.stopPropagation();
                    setSelectedItem({ kind: "image", id: im.id });
                    setTimelineDrag({ kind: "image", id: im.id, mode: "move", startX: e.clientX, origStart: im.start, origEnd: im.end });
                  }}
                  style={{ left: `${im.start * zoomPx}px`, width: `${Math.max(26, (im.end - im.start) * zoomPx)}px` }}
                  className={`group absolute top-0.5 flex h-5 cursor-grab active:cursor-grabbing items-center rounded border px-1.5 text-[10px] font-semibold ${selectedItem?.id === im.id ? "border-emerald-300 bg-emerald-500/45 text-white ring-1 ring-emerald-300" : "border-emerald-500/60 bg-emerald-500/25 text-emerald-200"}`}
                >
                  <div onMouseDown={(e) => { e.stopPropagation(); setSelectedItem({ kind: "image", id: im.id }); setTimelineDrag({ kind: "image", id: im.id, mode: "trim-left", startX: e.clientX, origStart: im.start, origEnd: im.end }); }} className="absolute bottom-0 left-0 top-0 w-1.5 cursor-ew-resize bg-emerald-300/60 opacity-0 group-hover:opacity-100" />
                  <span className="truncate">{im.name}</span>
                  <div onMouseDown={(e) => { e.stopPropagation(); setSelectedItem({ kind: "image", id: im.id }); setTimelineDrag({ kind: "image", id: im.id, mode: "trim-right", startX: e.clientX, origStart: im.start, origEnd: im.end }); }} className="absolute bottom-0 right-0 top-0 w-1.5 cursor-ew-resize bg-emerald-300/60 opacity-0 group-hover:opacity-100" />
                </div>
              ))}
            </div>

            {/* Track T: Teks & Sticker */}
            <div className="relative h-6 rounded bg-zinc-900/70">
              {texts.map((t) => (
                <div
                  key={t.id}
                  title={`Geser atau tarik tepi: ${t.text}`}
                  onMouseDown={(e) => {
                    e.stopPropagation();
                    setSelectedItem({ kind: "text", id: t.id });
                    setTimelineDrag({ kind: "text", id: t.id, mode: "move", startX: e.clientX, origStart: t.start, origEnd: t.end });
                  }}
                  style={{ left: `${t.start * zoomPx}px`, width: `${Math.max(24, (t.end - t.start) * zoomPx)}px` }}
                  className={`group absolute top-0.5 flex h-5 cursor-grab active:cursor-grabbing items-center rounded border px-1.5 text-[10px] font-semibold ${selectedItem?.id === t.id ? "border-amber-300 bg-amber-500/45 text-white ring-1 ring-amber-300" : "border-amber-500/60 bg-amber-500/30 text-amber-200"}`}
                >
                  <div onMouseDown={(e) => { e.stopPropagation(); setTimelineDrag({ kind: "text", id: t.id, mode: "trim-left", startX: e.clientX, origStart: t.start, origEnd: t.end }); }} className="absolute bottom-0 left-0 top-0 w-1.5 cursor-ew-resize bg-amber-300/60 opacity-0 group-hover:opacity-100" />
                  <span className="truncate">{t.text}</span>
                  <div onMouseDown={(e) => { e.stopPropagation(); setTimelineDrag({ kind: "text", id: t.id, mode: "trim-right", startX: e.clientX, origStart: t.start, origEnd: t.end }); }} className="absolute bottom-0 right-0 top-0 w-1.5 cursor-ew-resize bg-amber-300/60 opacity-0 group-hover:opacity-100" />
                </div>
              ))}
              {stickers.map((s) => (
                <div
                  key={s.id}
                  title={`Geser atau tarik tepi: ${s.label}`}
                  onMouseDown={(e) => {
                    e.stopPropagation();
                    setSelectedItem({ kind: "sticker", id: s.id });
                    setTimelineDrag({ kind: "sticker", id: s.id, mode: "move", startX: e.clientX, origStart: s.start, origEnd: s.end });
                  }}
                  style={{ left: `${s.start * zoomPx}px`, width: `${Math.max(24, (s.end - s.start) * zoomPx)}px` }}
                  className={`group absolute top-0.5 flex h-5 cursor-grab active:cursor-grabbing items-center rounded border px-1.5 text-[10px] font-semibold ${selectedItem?.id === s.id ? "border-pink-300 bg-pink-500/45 text-white ring-1 ring-pink-300" : "border-pink-500/60 bg-pink-500/30 text-pink-200"}`}
                >
                  <div onMouseDown={(e) => { e.stopPropagation(); setTimelineDrag({ kind: "sticker", id: s.id, mode: "trim-left", startX: e.clientX, origStart: s.start, origEnd: s.end }); }} className="absolute bottom-0 left-0 top-0 w-1.5 cursor-ew-resize bg-pink-300/60 opacity-0 group-hover:opacity-100" />
                  <span className="truncate">{s.label}</span>
                  <div onMouseDown={(e) => { e.stopPropagation(); setTimelineDrag({ kind: "sticker", id: s.id, mode: "trim-right", startX: e.clientX, origStart: s.start, origEnd: s.end }); }} className="absolute bottom-0 right-0 top-0 w-1.5 cursor-ew-resize bg-pink-300/60 opacity-0 group-hover:opacity-100" />
                </div>
              ))}
            </div>

            {/* Track CC: Subtitle */}
            <div className="relative h-6 rounded bg-zinc-900/70">
              {showSubtitles && subtitles.map((s) => {
                const isSubSelected = selectedSubIds.includes(s.id) || selectedItem?.id === s.id;
                return (
                  <div
                    key={s.id}
                    title={selectedSubIds.length > 1 ? `Geser ${selectedSubIds.length} subtitle serentak` : `Geser subtitle (Shift+Klik untuk multi-blok): ${s.text}`}
                    onMouseDown={(e) => {
                      e.stopPropagation();
                      if (e.shiftKey || e.ctrlKey || e.metaKey) {
                        setSelectedSubIds((prev) => (prev.includes(s.id) ? prev.filter((id) => id !== s.id) : [...prev, s.id]));
                        setSelectedItem({ kind: "subtitle", id: s.id });
                        return;
                      }
                      const activeGroupIds = selectedSubIds.includes(s.id) && selectedSubIds.length > 1 ? selectedSubIds : [s.id];
                      if (!selectedSubIds.includes(s.id)) {
                        setSelectedSubIds([s.id]);
                        handleScrub(s.start + 0.05);
                      }
                      setSelectedItem({ kind: "subtitle", id: s.id });
                      const snapshot = subtitles
                        .filter((item) => activeGroupIds.includes(item.id))
                        .map((item) => ({ id: item.id, start: item.start, end: item.end }));
                      setTimelineDrag({
                        kind: "subtitle",
                        id: s.id,
                        mode: "move",
                        startX: e.clientX,
                        origStart: s.start,
                        origEnd: s.end,
                        origSubsSnapshot: snapshot,
                      });
                    }}
                    style={{ left: `${s.start * zoomPx}px`, width: `${Math.max(14, (s.end - s.start) * zoomPx)}px` }}
                    className={`group absolute top-0.5 flex h-5 cursor-grab active:cursor-grabbing items-center rounded border px-1 text-[10px] ${isSubSelected ? "border-cyan-300 bg-purple-500/65 text-white ring-1 ring-cyan-300" : "border-purple-500/45 bg-purple-500/25 text-purple-200"}`}
                  >
                    <div onMouseDown={(e) => { e.stopPropagation(); setSelectedSubIds([s.id]); setTimelineDrag({ kind: "subtitle", id: s.id, mode: "trim-left", startX: e.clientX, origStart: s.start, origEnd: s.end }); }} className="absolute bottom-0 left-0 top-0 w-1 cursor-ew-resize bg-purple-300/70 opacity-0 group-hover:opacity-100" />
                    <span className="truncate">{s.text}</span>
                    <div onMouseDown={(e) => { e.stopPropagation(); setSelectedSubIds([s.id]); setTimelineDrag({ kind: "subtitle", id: s.id, mode: "trim-right", startX: e.clientX, origStart: s.start, origEnd: s.end }); }} className="absolute bottom-0 right-0 top-0 w-1 cursor-ew-resize bg-purple-300/70 opacity-0 group-hover:opacity-100" />
                  </div>
                );
              })}
            </div>

            {/* Track V1: Segmen Video */}
            <div className="relative h-7 rounded bg-zinc-900/90">
              {segments.map((seg, idx) => {
                const dur = Math.max(0.2, seg.end - seg.start);
                return (
                  <div
                    key={seg.id}
                    title={`Geser posisi V${idx + 1} di timeline atau tarik tepi untuk potong`}
                    onMouseDown={(e) => {
                      e.stopPropagation();
                      setSelectedSegId(seg.id);
                      setSelectedItem({ kind: "segment", id: seg.id });
                      setTimelineDrag({
                        kind: "segment",
                        id: seg.id,
                        mode: "move",
                        startX: e.clientX,
                        origStart: seg.start,
                        origEnd: seg.end,
                        origTimelineStart: seg.timelineStart,
                      });
                    }}
                    style={{ left: `${seg.timelineStart * zoomPx}px`, width: `${Math.max(24, dur * zoomPx)}px` }}
                    className={`group absolute top-0.5 flex h-6 cursor-grab active:cursor-grabbing items-center rounded border px-2 text-[11px] font-semibold ${seg.id === selectedSegId ? "border-cyan-400 bg-cyan-500/30 text-cyan-100 ring-1 ring-cyan-400/60" : "border-zinc-700 bg-zinc-800 text-zinc-300"}`}
                  >
                    <div
                      onMouseDown={(e) => {
                        e.stopPropagation();
                        setSelectedSegId(seg.id);
                        setSelectedItem({ kind: "segment", id: seg.id });
                        setTimelineDrag({ kind: "segment", id: seg.id, mode: "trim-left", startX: e.clientX, origStart: seg.start, origEnd: seg.end, origTimelineStart: seg.timelineStart });
                      }}
                      className="absolute bottom-0 left-0 top-0 w-1.5 cursor-ew-resize bg-cyan-400/80 opacity-0 group-hover:opacity-100"
                    />
                    <span className="truncate">V{idx + 1} ({dur.toFixed(1)}s @ {seg.timelineStart.toFixed(1)}s)</span>
                    <div
                      onMouseDown={(e) => {
                        e.stopPropagation();
                        setSelectedSegId(seg.id);
                        setSelectedItem({ kind: "segment", id: seg.id });
                        setTimelineDrag({ kind: "segment", id: seg.id, mode: "trim-right", startX: e.clientX, origStart: seg.start, origEnd: seg.end, origTimelineStart: seg.timelineStart });
                      }}
                      className="absolute bottom-0 right-0 top-0 w-1.5 cursor-ew-resize bg-cyan-400/80 opacity-0 group-hover:opacity-100"
                    />
                  </div>
                );
              })}
            </div>

            {/* Track Khusus Voice AI (TTS) */}
            <div className="relative h-6 rounded bg-zinc-900/70">
              {ttsItems.map((t) => (
                <div
                  key={t.id}
                  title={`Geser waktu suara AI: ${t.text}`}
                  onMouseDown={(e) => {
                    e.stopPropagation();
                    setSelectedItem({ kind: "tts", id: t.id });
                    setTimelineDrag({ kind: "tts", id: t.id, mode: "move", startX: e.clientX, origStart: t.start, origEnd: t.start + t.duration });
                  }}
                  style={{ left: `${t.start * zoomPx}px`, width: `${Math.max(28, t.duration * zoomPx)}px` }}
                  className={`absolute top-0.5 flex h-5 cursor-grab active:cursor-grabbing items-center gap-1 truncate rounded border px-1.5 text-[10px] font-bold shadow ${selectedItem?.id === t.id ? "border-sky-300 bg-sky-500/50 text-white ring-1 ring-sky-300" : "border-sky-400/70 bg-sky-500/30 text-sky-100"}`}
                >
                  <Mic className="h-2.5 w-2.5 shrink-0" />
                  <span className="truncate">{t.text}</span>
                </div>
              ))}
            </div>

            {/* Track A1: Audio Asli & BGM/SFX (2 Lajur Terpisah agar Tidak Saling Menutupi & Ada Tombol Hapus) */}
            <div className="relative h-11 rounded bg-zinc-900/70">
              <div
                title="Geser posisi Audio Klip atau tarik tepinya"
                onMouseDown={(e) => {
                  e.stopPropagation();
                  setSelectedItem({ kind: "orig-audio", id: "orig-audio" });
                  setTimelineDrag({ kind: "orig-audio", id: "orig-audio", mode: "move", startX: e.clientX, origStart: origAudioStart, origEnd: origAudioEnd });
                }}
                style={{ left: `${origAudioStart * zoomPx}px`, width: `${Math.max(28, (origAudioEnd - origAudioStart) * zoomPx)}px` }}
                className={`group absolute top-0.5 flex h-4.5 cursor-grab active:cursor-grabbing items-center gap-1.5 rounded border px-2 text-[9px] ${selectedItem?.kind === "orig-audio" ? "border-teal-300 bg-teal-500/40 text-white ring-1 ring-teal-300" : "border-teal-500/50 bg-teal-500/20 text-teal-200"}`}
              >
                <div onMouseDown={(e) => { e.stopPropagation(); setSelectedItem({ kind: "orig-audio", id: "orig-audio" }); setTimelineDrag({ kind: "orig-audio", id: "orig-audio", mode: "trim-left", startX: e.clientX, origStart: origAudioStart, origEnd: origAudioEnd }); }} className="absolute bottom-0 left-0 top-0 w-1.5 cursor-ew-resize bg-teal-300/70 opacity-0 group-hover:opacity-100" />
                <Volume2 className="h-2.5 w-2.5 shrink-0" />
                <span className="truncate">Audio Klip ({Math.round(origVolume * 100)}% @ {origAudioStart.toFixed(1)}s)</span>
                <div onMouseDown={(e) => { e.stopPropagation(); setSelectedItem({ kind: "orig-audio", id: "orig-audio" }); setTimelineDrag({ kind: "orig-audio", id: "orig-audio", mode: "trim-right", startX: e.clientX, origStart: origAudioStart, origEnd: origAudioEnd }); }} className="absolute bottom-0 right-0 top-0 w-1.5 cursor-ew-resize bg-teal-300/70 opacity-0 group-hover:opacity-100" />
              </div>

              {hasBgm && (
                <div
                  title={`Geser posisi BGM/SFX: ${audioName}`}
                  onMouseDown={(e) => {
                    e.stopPropagation();
                    setSelectedItem({ kind: "bgm-audio", id: "bgm-audio" });
                    setTimelineDrag({ kind: "bgm-audio", id: "bgm-audio", mode: "move", startX: e.clientX, origStart: bgmStart, origEnd: bgmEnd });
                  }}
                  style={{ left: `${bgmStart * zoomPx}px`, width: `${Math.max(42, (bgmEnd - bgmStart) * zoomPx)}px` }}
                  className={`group absolute bottom-0.5 flex h-5 cursor-grab active:cursor-grabbing items-center justify-between gap-1 rounded border px-2 text-[10px] font-semibold ${selectedItem?.kind === "bgm-audio" ? "border-amber-300 bg-amber-500/55 text-white ring-1 ring-amber-300" : "border-amber-400/70 bg-amber-500/35 text-amber-100"}`}
                >
                  <div onMouseDown={(e) => { e.stopPropagation(); setSelectedItem({ kind: "bgm-audio", id: "bgm-audio" }); setTimelineDrag({ kind: "bgm-audio", id: "bgm-audio", mode: "trim-left", startX: e.clientX, origStart: bgmStart, origEnd: bgmEnd }); }} className="absolute bottom-0 left-0 top-0 w-1.5 cursor-ew-resize bg-amber-300/70 opacity-0 group-hover:opacity-100" />
                  <div className="flex min-w-0 items-center gap-1">
                    <Music className="h-2.5 w-2.5 shrink-0" />
                    <span className="truncate">BGM: {audioName}</span>
                  </div>
                  <button
                    onMouseDown={(e) => e.stopPropagation()}
                    onClick={(e) => { e.stopPropagation(); handleRemoveBgm(); }}
                    title="Hapus Audio"
                    className="ml-1 shrink-0 rounded bg-rose-600/80 px-1 text-[9px] text-white hover:bg-rose-500"
                  >
                    ✕
                  </button>
                  <div onMouseDown={(e) => { e.stopPropagation(); setSelectedItem({ kind: "bgm-audio", id: "bgm-audio" }); setTimelineDrag({ kind: "bgm-audio", id: "bgm-audio", mode: "trim-right", startX: e.clientX, origStart: bgmStart, origEnd: bgmEnd }); }} className="absolute bottom-0 right-0 top-0 w-1.5 cursor-ew-resize bg-amber-300/70 opacity-0 group-hover:opacity-100" />
                </div>
              )}
            </div>

            {/* Garis Playhead */}
            <div style={{ left: `${playhead * zoomPx + 12}px` }} className="pointer-events-none absolute bottom-0 top-0 z-30 w-0.5 bg-cyan-400 shadow-[0_0_8px_#22d3ee]">
              <div className="-ml-1.5 h-3 w-3.5 rounded-b bg-cyan-400" />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
