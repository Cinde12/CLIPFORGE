from pathlib import Path

comp_dir = Path(r"D:\CLIP\app\components")
comp_dir.mkdir(parents=True, exist_ok=True)
out_tsx = comp_dir / "NleVideoEditor.tsx"

part1 = r'''"use client";
import React, { useEffect, useMemo, useRef, useState } from "react";

export interface NleClipCandidate { id?: string | number; title?: string; start: number; end: number; hook?: string; }
export interface NleSubtitleItem { id: string; start: number; end: number; text: string; }
export interface NleVideoSegment { id: string; start: number; end: number; }
export interface NleTextLayer {
  id: string; text: string; start: number; end: number;
  x: number; y: number; fontSize: number; color: string; bgStyle: "none" | "dark" | "pill";
}

interface NleVideoEditorProps {
  apiBase: string; videoId: string; clips: NleClipCandidate[];
  selectedClipIndex: number; onSelectClipIndex: (idx: number) => void;
  initialSubtitles?: Array<{ start: number; end: number; text: string }>;
  onBack: () => void; onNewProject: () => void;
}

const EFFECTS = [
  { id: "none", label: "Normal", css: "none", badge: "Asli" },
  { id: "vivid", label: "HD Vivid", css: "contrast(1.14) saturate(1.32) brightness(1.02)", badge: "Tajam" },
  { id: "cinematic", label: "Cinematic", css: "contrast(1.22) saturate(0.86) brightness(0.97)", badge: "Film" },
  { id: "warm", label: "Warm Gaming", css: "sepia(0.18) saturate(1.2) brightness(1.03)", badge: "Hangat" },
  { id: "vintage", label: "Retro VHS", css: "sepia(0.35) contrast(1.08) saturate(0.85)", badge: "Retro" },
  { id: "bw", label: "Noir B&W", css: "grayscale(1) contrast(1.24)", badge: "Hitam Putih" },
];

function fmtTime(sec: number): string {
  const s = Math.max(0, sec);
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(Math.floor(s % 60)).padStart(2, "0")}.${Math.floor((s - Math.floor(s)) * 10)}`;
}

export default function NleVideoEditor({
  apiBase, videoId, clips, selectedClipIndex, onSelectClipIndex, initialSubtitles = [], onBack, onNewProject,
}: NleVideoEditorProps) {
  const activeClip = clips[selectedClipIndex] || { start: 0, end: 45, title: "Klip Terpilih", hook: "" };
  const clipStart = Number(activeClip.start || 0);
  const clipEnd = Math.max(clipStart + 1, Number(activeClip.end || clipStart + 45));
  const rawDuration = Math.max(1, clipEnd - clipStart);

  const [dockTab, setDockTab] = useState<"media" | "audio" | "text" | "captions" | "effects">("media");
  const [inspectorTarget, setInspectorTarget] = useState<"video" | "text" | "audio" | "captions">("video");
  const [segments, setSegments] = useState<NleVideoSegment[]>([{ id: "seg-init", start: 0, end: rawDuration }]);
  const [selectedSegId, setSelectedSegId] = useState<string>("seg-init");

  const [layout, setLayout] = useState<"split" | "standard">("split");
  const [camPosition, setCamPosition] = useState<"top" | "bottom">("top");
  const [camX, setCamX] = useState<number>(0.99);
  const [camY, setCamY] = useState<number>(0.99);
  const [camZoom, setCamZoom] = useState<number>(0.35);
  const [effect, setEffect] = useState<string>("none");

  const [hookText, setHookText] = useState<string>(activeClip.hook || "");
  const [watermark, setWatermark] = useState<string>("@clipforge");
  const [textLayers, setTextLayers] = useState<NleTextLayer[]>([]);
  const [selectedTextId, setSelectedTextId] = useState<string | null>(null);

  const [subtitles, setSubtitles] = useState<NleSubtitleItem[]>([]);
  const [subColor, setSubColor] = useState<string>("#38BDF8");
  const [subY, setSubY] = useState<number>(52);

  const [audioId, setAudioId] = useState<string | null>(null);
  const [audioName, setAudioName] = useState<string>("");
  const [audioPreviewUrl, setAudioPreviewUrl] = useState<string>("");
  const [musicVolume, setMusicVolume] = useState<number>(0.35);
  const [voiceVolume, setVoiceVolume] = useState<number>(1.0);
  const [uploadingAudio, setUploadingAudio] = useState<boolean>(false);

  const [playhead, setPlayhead] = useState<number>(0);
  const [isPlaying, setIsPlaying] = useState<boolean>(false);
  const [timelineZoom, setTimelineZoom] = useState<number>(1);
  const [isExporting, setIsExporting] = useState<boolean>(false);
  const [exportUrl, setExportUrl] = useState<string>("");
  const [exportError, setExportError] = useState<string>("");

  const topVideoRef = useRef<HTMLVideoElement | null>(null);
  const botVideoRef = useRef<HTMLVideoElement | null>(null);
  const musicAudioRef = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    const dur = Math.max(1, Number(activeClip.end || 45) - Number(activeClip.start || 0));
    const initId = `seg-${Date.now()}`;
    setSegments([{ id: initId, start: 0, end: dur }]);
    setSelectedSegId(initId);
    setPlayhead(0);
    setIsPlaying(false);
    setHookText(activeClip.hook || "");
    setExportUrl("");
    setSubtitles(
      initialSubtitles
        .filter((s) => s.end > clipStart && s.start < clipEnd)
        .map((s, i) => ({ id: `sub-${i}`, start: Math.max(0, s.start - clipStart), end: Math.min(dur, s.end - clipStart), text: s.text }))
    );
  }, [selectedClipIndex, clipStart, clipEnd]);

  const totalDuration = useMemo(() => Math.max(0.5, segments.reduce((a, s) => a + (s.end - s.start), 0)), [segments]);

  const virtualToClipOffset = (vTime: number): number => {
    let acc = 0;
    for (const seg of segments) {
      const len = seg.end - seg.start;
      if (vTime <= acc + len) return seg.start + Math.max(0, vTime - acc);
      acc += len;
    }
    return segments[segments.length - 1]?.end || 0;
  };

  useEffect(() => {
    const vTop = topVideoRef.current, vBot = botVideoRef.current, aud = musicAudioRef.current;
    if (vTop) vTop.volume = Math.min(1, voiceVolume);
    if (vBot) vBot.muted = true;
    if (aud) aud.volume = Math.min(1, musicVolume);
    if (!isPlaying) { vTop?.pause(); vBot?.pause(); aud?.pause(); return; }
    vTop?.play().catch(() => {}); vBot?.play().catch(() => {});
    if (aud && audioPreviewUrl) aud.play().catch(() => {});

    let lastTs = performance.now(), rafId = 0;
    const tick = (now: number) => {
      const dt = (now - lastTs) / 1000;
      lastTs = now;
      setPlayhead((prev) => {
        const next = prev + dt;
        if (next >= totalDuration) { setIsPlaying(false); return 0; }
        const srcT = clipStart + virtualToClipOffset(next);
        if (vTop && Math.abs(vTop.currentTime - srcT) > 0.35) vTop.currentTime = srcT;
        if (vBot && Math.abs(vBot.currentTime - srcT) > 0.35) vBot.currentTime = srcT;
        return next;
      });
      rafId = requestAnimationFrame(tick);
    };
    rafId = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(rafId);
  }, [isPlaying, totalDuration, segments, clipStart, voiceVolume, musicVolume, audioPreviewUrl]);

  const seekTo = (vTime: number) => {
    const clamped = Math.max(0, Math.min(totalDuration, vTime));
    setPlayhead(clamped);
    const srcTime = clipStart + virtualToClipOffset(clamped);
    if (topVideoRef.current) topVideoRef.current.currentTime = srcTime;
    if (botVideoRef.current) botVideoRef.current.currentTime = srcTime;
    if (musicAudioRef.current && audioPreviewUrl) musicAudioRef.current.currentTime = clamped % Math.max(1, musicAudioRef.current.duration || 60);
  };

  const handleSplitAtPlayhead = () => {
    let acc = 0, did = false;
    const nextSegs: NleVideoSegment[] = [];
    for (const seg of segments) {
      const len = seg.end - seg.start;
      if (!did && playhead > acc + 0.25 && playhead < acc + len - 0.25) {
        const sp = seg.start + (playhead - acc);
        const s1 = { id: `seg-${Date.now()}-a`, start: seg.start, end: sp };
        const s2 = { id: `seg-${Date.now()}-b`, start: sp, end: seg.end };
        nextSegs.push(s1, s2); setSelectedSegId(s2.id); did = true;
      } else nextSegs.push(seg);
      acc += len;
    }
    if (did) setSegments(nextSegs);
  };

  const handleDeleteSegment = () => {
    if (segments.length <= 1) return;
    const f = segments.filter((s) => s.id !== selectedSegId);
    if (f.length > 0) { setSegments(f); setSelectedSegId(f[0].id); setPlayhead(0); }
  };

  const handleResetSegments = () => {
    const id = `seg-${Date.now()}`;
    setSegments([{ id, start: 0, end: rawDuration }]); setSelectedSegId(id); setPlayhead(0);
  };

  const handleAddTextLayer = () => {
    const nl: NleTextLayer = {
      id: `txt-${Date.now()}`, text: "TEKS BARU", start: Number(playhead.toFixed(1)),
      end: Math.min(totalDuration, Number((playhead + 5).toFixed(1))), x: 50, y: 24, fontSize: 38, color: "#FFFFFF", bgStyle: "pill",
    };
    setTextLayers((p) => [...p, nl]); setSelectedTextId(nl.id); setDockTab("text"); setInspectorTarget("text");
  };

  const handleUploadSoundtrack = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadingAudio(true);
    try {
      const form = new FormData(); form.append("file", file);
      const res = await fetch(`${apiBase}/api/nle/upload-audio`, { method: "POST", body: form });
      if (!res.ok) throw new Error("Gagal mengunggah soundtrack.");
      const data = await res.json();
      setAudioId(data.audio_id); setAudioName(data.filename || file.name); setAudioPreviewUrl(`${apiBase}${data.url}`); setInspectorTarget("audio");
    } catch (err: any) { alert(err?.message || "Gagal mengunggah audio."); }
    finally { setUploadingAudio(false); }
  };

  const handleExportMp4 = async () => {
    setIsExporting(true); setExportError(""); setExportUrl("");
    try {
      const res = await fetch(`${apiBase}/api/nle/export`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          video_id: videoId, clip_start: clipStart, clip_end: clipEnd,
          segments: segments.map((s) => ({ start: s.start, end: s.end })),
          layout, cam_position: camPosition, cam_x: camX, cam_y: camY, cam_zoom: camZoom,
          effect, hook_text: hookText, watermark, text_layers: textLayers, subtitles,
          sub_color: subColor, sub_y: subY, audio_id: audioId, music_volume: musicVolume, voice_volume: voiceVolume,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Gagal render video.");
      setExportUrl(`${apiBase}${data.download_url}`);
    } catch (err: any) { setExportError(err?.message || "Error saat ekspor MP4."); }
    finally { setIsExporting(false); }
  };

  const currentClipOffset = virtualToClipOffset(playhead);
  const activeSub = subtitles.find((s) => currentClipOffset >= s.start && currentClipOffset <= s.end);
  const activeTexts = textLayers.filter((t) => playhead >= t.start && playhead <= t.end);
  const selectedTextLayer = textLayers.find((t) => t.id === selectedTextId) || null;
  const activeEffectCss = EFFECTS.find((e) => e.id === effect)?.css || "none";
  const videoSrc = `${apiBase}/source-video/${videoId}`;
'''
out_tsx.write_text(part1, encoding="utf-8")
print("[OK 2/4] Bagian 1 NleVideoEditor.tsx tersimpan!")
