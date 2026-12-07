import py_compile
import re
from pathlib import Path

# ==============================================================================
# 1. BACKEND: Tambah endpoint upload soundtrack & render multi-track NLE (FFmpeg)
# ==============================================================================
main_path = Path(r"D:\CLIP\backend\app\main.py")
m_code = main_path.read_text(encoding="utf-8")

nle_marker = "# === NLE_STUDIO_ENDPOINTS ==="
if nle_marker not in m_code:
    nle_backend_code = '''

# === NLE_STUDIO_ENDPOINTS ===
import json as _nle_json
import math as _nle_math
import shutil as _nle_shutil
import subprocess as _nle_subprocess
import uuid as _nle_uuid
from fastapi import File as _NleFile, UploadFile as _NleUploadFile, HTTPException as _NleHTTPException
from fastapi.responses import FileResponse as _NleFileResponse
from pydantic import BaseModel as _NleBaseModel
from typing import List as _NleList, Optional as _NleOptional

_NLE_BASE_DIR = Path(__file__).resolve().parent.parent
_NLE_AUDIO_DIR = _NLE_BASE_DIR / "storage" / "nle_audio"
_NLE_EXPORT_DIR = _NLE_BASE_DIR / "storage" / "nle_exports"
_NLE_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
_NLE_EXPORT_DIR.mkdir(parents=True, exist_ok=True)
_NLE_FFMPEG = _nle_shutil.which("ffmpeg") or "ffmpeg"

def _nle_find_source_video(video_id: str) -> Path:
    exts = (".mp4", ".mkv", ".webm", ".mov")
    candidates = []
    for p in _NLE_BASE_DIR.rglob(f"*{video_id}*"):
        if p.is_file() and p.suffix.lower() in exts and "nle_exports" not in str(p):
            candidates.append(p)
    if not candidates:
        raise _NleHTTPException(status_code=404, detail=f"Video sumber untuk ID '{video_id}' tidak ditemukan.")
    # Prioritaskan file sumber asli (bukan hasil render potongan kecil)
    candidates.sort(key=lambda x: (0 if "clip" not in x.name.lower() and "render" not in x.name.lower() else 1, -x.stat().st_size))
    return candidates[0]

def _nle_ass_time(sec: float) -> str:
    sec = max(0.0, float(sec))
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = int(round((sec - int(sec)) * 100))
    if cs >= 100:
        s += 1
        cs = 0
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

def _nle_hex_to_ass(hex_color: str) -> str:
    c = (hex_color or "#FFFFFF").strip().lstrip("#")
    if len(c) != 6:
        return "&H00FFFFFF"
    r, g, b = c[0:2], c[2:4], c[4:6]
    return f"&H00{b}{g}{r}".upper()

class _NleSegment( _NleBaseModel ):
    start: float
    end: float

class _NleTextLayer( _NleBaseModel ):
    text: str
    start: float
    end: float
    x: float = 50.0
    y: float = 22.0
    fontSize: int = 38
    color: str = "#FFFFFF"
    bgStyle: str = "dark"

class _NleSubtitleItem( _NleBaseModel ):
    start: float
    end: float
    text: str

class _NleExportRequest( _NleBaseModel ):
    video_id: str
    clip_start: float = 0.0
    clip_end: float = 30.0
    segments: _NleList[_NleSegment] = []
    layout: str = "split"
    cam_position: str = "top"
    cam_x: float = 0.99
    cam_y: float = 0.99
    cam_zoom: float = 0.35
    effect: str = "none"
    hook_text: str = ""
    watermark: str = "@clipforge"
    text_layers: _NleList[_NleTextLayer] = []
    subtitles: _NleList[_NleSubtitleItem] = []
    sub_color: str = "#38BDF8"
    sub_y: float = 52.0
    audio_id: _NleOptional[str] = None
    music_volume: float = 0.35
    voice_volume: float = 1.0

@app.post("/api/nle/upload-audio")
async def nle_upload_audio(file: _NleUploadFile = _NleFile(...)):
    ext = Path(file.filename or "soundtrack.mp3").suffix.lower()
    if ext not in (".mp3", ".wav", ".m4a", ".aac", ".ogg"):
        ext = ".mp3"
    audio_id = _nle_uuid.uuid4().hex[:12]
    dest = _NLE_AUDIO_DIR / f"{audio_id}{ext}"
    with dest.open("wb") as out:
        _nle_shutil.copyfileobj(file.file, out)
    return {
        "audio_id": audio_id,
        "filename": file.filename or dest.name,
        "url": f"/api/nle/audio/{audio_id}",
    }

@app.get("/api/nle/audio/{audio_id}")
async def nle_get_audio(audio_id: str):
    matches = list(_NLE_AUDIO_DIR.glob(f"{audio_id}.*"))
    if not matches:
        raise _NleHTTPException(status_code=404, detail="Berkas soundtrack tidak ditemukan.")
    return _NleFileResponse(matches[0])

@app.get("/api/nle/download/{filename}")
async def nle_download_export(filename: str):
    target = (_NLE_EXPORT_DIR / Path(filename).name).resolve()
    if not target.exists():
        raise _NleHTTPException(status_code=404, detail="Berkas hasil ekspor tidak ditemukan.")
    return _NleFileResponse(target, media_type="video/mp4", filename=target.name)

@app.post("/api/nle/export")
async def nle_export_video(req: _NleExportRequest):
    src_video = _nle_find_source_video(req.video_id)
    segs = req.segments if req.segments else [_NleSegment(start=0.0, end=max(1.0, req.clip_end - req.clip_start))]
    valid_segs = [s for s in segs if (s.end - s.start) > 0.15]
    if not valid_segs:
        raise _NleHTTPException(status_code=400, detail="Minimal harus ada satu segmen video berdurasi > 0.15 detik.")

    job_id = _nle_uuid.uuid4().hex[:10]
    ass_path = _NLE_EXPORT_DIR / f"overlay_{job_id}.ass"
    out_path = _NLE_EXPORT_DIR / f"clipforge-edit-{job_id}.mp4"

    # Bangun file ASS untuk Subtitle, Hook Banner, Watermark, dan Custom Text Layers
    sub_primary = _nle_hex_to_ass(req.sub_color)
    sub_pos_y = int(max(120, min(1800, (req.sub_y / 100.0) * 1920)))
    ass_lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 1080",
        "PlayResY: 1920",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: ViralSub,Arial,62,{sub_primary},&H00FFFFFF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,4,2,5,40,40,40,1",
        "Style: HookBanner,Arial,52,&H00FFFFFF,&H00FFFFFF,&H00000000,&HC8000000,-1,0,0,0,100,100,0,0,3,14,0,5,50,50,40,1",
        "Style: Watermark,Arial,30,&H88FFFFFF,&H88FFFFFF,&H66000000,&H00000000,-1,0,0,0,100,100,0,0,1,2,0,7,36,36,36,1",
        "Style: CustomText,Arial,48,&H00FFFFFF,&H00FFFFFF,&H00000000,&HB4000000,-1,0,0,0,100,100,0,0,1,3,2,5,30,30,30,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    total_dur = sum(s.end - s.start for s in valid_segs)
    if req.watermark.strip():
        wm_txt = req.watermark.strip().replace("\n", " ")
        ass_lines.append(f"Dialogue: 2,0:00:00.00,{_nle_ass_time(total_dur)},Watermark,,0,0,0,,{{\\pos(44,48)}}{wm_txt}")

    if req.hook_text.strip():
        hk_txt = req.hook_text.strip().upper().replace("\n", "\\N")
        hk_y = 1045 if req.layout == "split" else 340
        ass_lines.append(f"Dialogue: 3,0:00:00.00,{_nle_ass_time(total_dur)},HookBanner,,0,0,0,,{{\\pos(540,{hk_y})}}{hk_txt}")

    for tl in req.text_layers:
        if not tl.text.strip() or tl.end <= tl.start:
            continue
        tx = int(max(40, min(1040, (tl.x / 100.0) * 1080)))
        ty = int(max(40, min(1880, (tl.y / 100.0) * 1920)))
        tc = _nle_hex_to_ass(tl.color)
        bstyle = "\\bord12\\3c&H000000&" if tl.bgStyle == "pill" else ("\\bord4\\shad2" if tl.bgStyle == "dark" else "\\bord2\\shad0")
        clean_t = tl.text.strip().replace("\n", "\\N")
        ass_lines.append(
            f"Dialogue: 4,{_nle_ass_time(tl.start)},{_nle_ass_time(tl.end)},CustomText,,0,0,0,,{{\\pos({tx},{ty})\\fs{tl.fontSize}\\c{tc}{bstyle}}}{clean_t}"
        )

    # Remap subtitle timestamps sesuai segmen video yang dipertahankan (tidak dihapus)
    acc_time = 0.0
    for seg in valid_segs:
        seg_len = seg.end - seg.start
        for sub in req.subtitles:
            ov_start = max(seg.start, sub.start)
            ov_end = min(seg.end, sub.end)
            if ov_end - ov_start > 0.08 and sub.text.strip():
                out_s = acc_time + (ov_start - seg.start)
                out_e = acc_time + (ov_end - seg.start)
                stxt = sub.text.strip().upper().replace("\n", "\\N")
                ass_lines.append(
                    f"Dialogue: 5,{_nle_ass_time(out_s)},{_nle_ass_time(out_e)},ViralSub,,0,0,0,,{{\\pos(540,{sub_pos_y})}}{stxt}"
                )
        acc_time += seg_len

    ass_path.write_text("\n".join(ass_lines) + "\n", encoding="utf-8")

    # Susun filter_complex FFmpeg untuk multi-segmen potong + Split-Cam + Efek + Subtitle + Soundtrack
    fc_parts = []
    concat_inputs = []
    for idx, seg in enumerate(valid_segs):
        abs_s = max(0.0, req.clip_start + seg.start)
        abs_e = max(abs_s + 0.15, req.clip_start + seg.end)
        fc_parts.append(f"[0:v]trim=start={abs_s:.3f}:end={abs_e:.3f},setpts=PTS-STARTPTS[vseg{idx}]")
        fc_parts.append(f"[0:a]atrim=start={abs_s:.3f}:end={abs_e:.3f},asetpts=PTS-STARTPTS[aseg{idx}]")
        concat_inputs.append(f"[vseg{idx}][aseg{idx}]")

    if len(valid_segs) > 1:
        fc_parts.append(f"{''.join(concat_inputs)}concat=n={len(valid_segs)}:v=1:a=1[vcat][acat]")
        v_cur, a_cur = "[vcat]", "[acat]"
    else:
        v_cur, a_cur = "[vseg0]", "[aseg0]"

    # Tata letak Split-Cam (Full Facecam + Gameplay) atau Standard 9:16
    if req.layout == "split":
        cz = max(0.25, min(0.75, float(req.cam_zoom)))
        cx = max(0.0, min(1.0, float(req.cam_x)))
        cy = max(0.0, min(1.0, float(req.cam_y)))
        fc_parts.append(f"{v_cur}split=2[vtop_in][vbot_in]")
        cam_crop = (
            f"crop=w='min(iw,ih*{cz:.3f}*(1080/960))':h='ih*{cz:.3f}':"
            f"x='(iw-ow)*{cx:.3f}':y='(ih-oh)*{cy:.3f}',scale=1080:960:flags=lanczos,setsar=1"
        )
        game_crop = "crop=w='min(iw,ih*(1080/960))':h='ih':x='(iw-ow)/2':y=0,scale=1080:960:flags=lanczos,setsar=1"
        if req.cam_position == "bottom":
            fc_parts.append(f"[vtop_in]{game_crop}[v1]")
            fc_parts.append(f"[vbot_in]{cam_crop}[v2]")
        else:
            fc_parts.append(f"[vtop_in]{cam_crop}[v1]")
            fc_parts.append(f"[vbot_in]{game_crop}[v2]")
        fc_parts.append("[v1][v2]vstack=inputs=2[vlayout]")
        v_cur = "[vlayout]"
    else:
        fc_parts.append(f"{v_cur}crop=w='min(iw,ih*(9/16))':h='ih':x='(iw-ow)/2':y=0,scale=1080:1920:flags=lanczos,setsar=1[vlayout]")
        v_cur = "[vlayout]"

    # Efek / Filter visual
    effect_map = {
        "vivid": "eq=contrast=1.14:saturation=1.32:brightness=0.02",
        "cinematic": "eq=contrast=1.22:saturation=0.86:brightness=-0.03",
        "warm": "colorbalance=rs=0.08:gs=0.02:bs=-0.08,eq=saturation=1.15",
        "vintage": "curves=vintage,eq=saturation=0.85",
        "bw": "hue=s=0,eq=contrast=1.24",
    }
    if req.effect in effect_map:
        fc_parts.append(f"{v_cur}{effect_map[req.effect]}[vefx]")
        v_cur = "[vefx]"

    # Burn-in ASS (Subtitle, Hook Banner, Watermark, Custom Text)
    ass_escaped = str(ass_path).replace("\\", "/").replace(":", "\\:")
    fc_parts.append(f"{v_cur}ass='{ass_escaped}'[vout]")

    # Audio mixing dengan Soundtrack jika dipilih
    cmd = [_NLE_FFMPEG, "-y", "-i", str(src_video)]
    audio_matches = list(_NLE_AUDIO_DIR.glob(f"{req.audio_id}.*")) if req.audio_id else []
    if audio_matches:
        cmd += ["-stream_loop", "-1", "-i", str(audio_matches[0])]
        vv = max(0.0, min(2.0, float(req.voice_volume)))
        mv = max(0.0, min(1.5, float(req.music_volume)))
        fc_parts.append(f"{a_cur}volume={vv:.2f}[avoice]")
        fc_parts.append(f"[1:a]atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,volume={mv:.2f}[amusic]")
        fc_parts.append("[avoice][amusic]amix=inputs=2:duration=first:dropout_transition=2[aout]")
    else:
        vv = max(0.0, min(2.0, float(req.voice_volume)))
        fc_parts.append(f"{a_cur}volume={vv:.2f}[aout]")

    cmd += [
        "-filter_complex", ";".join(fc_parts),
        "-map", "[vout]",
        "-map", "[aout]",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "20",
        "-c:a", "aac",
        "-b:a", "192k",
        "-movflags", "+faststart",
        str(out_path),
    ]

    proc = _nle_subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not out_path.exists():
        raise _NleHTTPException(status_code=500, detail=f"Gagal merender video: {proc.stderr[-400:]}")

    return {
        "status": "ok",
        "filename": out_path.name,
        "download_url": f"/api/nle/download/{out_path.name}",
    }
'''
    main_path.write_text(m_code + nle_backend_code, encoding="utf-8")

# ==============================================================================
# 2. FRONTEND: Buat komponen NleVideoEditor.tsx bergaya CapCut / NLE Studio
# ==============================================================================
comp_dir = Path(r"D:\CLIP\app\components")
comp_dir.mkdir(parents=True, exist_ok=True)
nle_tsx_path = comp_dir / "NleVideoEditor.tsx"

nle_tsx = '''"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";

export interface NleClipCandidate {
  id?: string | number;
  title?: string;
  start: number;
  end: number;
  score?: number;
  hook?: string;
}

export interface NleSubtitleItem {
  id: string;
  start: number;
  end: number;
  text: string;
}

export interface NleVideoSegment {
  id: string;
  start: number;
  end: number;
}

export interface NleTextLayer {
  id: string;
  text: string;
  start: number;
  end: number;
  x: number;
  y: number;
  fontSize: number;
  color: string;
  bgStyle: "none" | "dark" | "pill";
}

interface NleVideoEditorProps {
  apiBase: string;
  videoId: string;
  clips: NleClipCandidate[];
  selectedClipIndex: number;
  onSelectClipIndex: (idx: number) => void;
  initialSubtitles?: Array<{ start: number; end: number; text: string }>;
  onBack: () => void;
  onNewProject: () => void;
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
  const mins = Math.floor(s / 60);
  const secs = Math.floor(s % 60);
  const tenths = Math.floor((s - Math.floor(s)) * 10);
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}.${tenths}`;
}

export default function NleVideoEditor({
  apiBase,
  videoId,
  clips,
  selectedClipIndex,
  onSelectClipIndex,
  initialSubtitles = [],
  onBack,
  onNewProject,
}: NleVideoEditorProps) {
  const activeClip = clips[selectedClipIndex] || { start: 0, end: 45, title: "Klip Terpilih", hook: "" };
  const clipStart = Number(activeClip.start || 0);
  const clipEnd = Math.max(clipStart + 1, Number(activeClip.end || clipStart + 45));
  const rawDuration = Math.max(1, clipEnd - clipStart);

  // Tool Dock Tab (kiri atas seperti CapCut)
  const [dockTab, setDockTab] = useState<"media" | "audio" | "text" | "captions" | "effects">("media");
  const [inspectorTarget, setInspectorTarget] = useState<"video" | "text" | "audio" | "captions">("video");

  // Multi-track Video Segments (untuk fitur potong-potong / split & hapus bagian)
  const [segments, setSegments] = useState<NleVideoSegment[]>([
    { id: "seg-init", start: 0, end: rawDuration },
  ]);
  const [selectedSegId, setSelectedSegId] = useState<string>("seg-init");

  // Split-Cam & Layout
  const [layout, setLayout] = useState<"split" | "standard">("split");
  const [camPosition, setCamPosition] = useState<"top" | "bottom">("top");
  const [camX, setCamX] = useState<number>(0.99);
  const [camY, setCamY] = useState<number>(0.99);
  const [camZoom, setCamZoom] = useState<number>(0.35);
  const [effect, setEffect] = useState<string>("none");

  // Hook, Watermark & Custom Text Layers
  const [hookText, setHookText] = useState<string>(activeClip.hook || "");
  const [watermark, setWatermark] = useState<string>("@clipforge");
  const [textLayers, setTextLayers] = useState<NleTextLayer[]>([]);
  const [selectedTextId, setSelectedTextId] = useState<string | null>(null);

  // Subtitles
  const [subtitles, setSubtitles] = useState<NleSubtitleItem[]>([]);
  const [subColor, setSubColor] = useState<string>("#38BDF8");
  const [subY, setSubY] = useState<number>(52);

  // Soundtrack / Audio
  const [audioId, setAudioId] = useState<string | null>(null);
  const [audioName, setAudioName] = useState<string>("");
  const [audioPreviewUrl, setAudioPreviewUrl] = useState<string>("");
  const [musicVolume, setMusicVolume] = useState<number>(0.35);
  const [voiceVolume, setVoiceVolume] = useState<number>(1.0);
  const [uploadingAudio, setUploadingAudio] = useState<boolean>(false);

  // Player & Timeline Playhead
  const [playhead, setPlayhead] = useState<number>(0);
  const [isPlaying, setIsPlaying] = useState<boolean>(false);
  const [timelineZoom, setTimelineZoom] = useState<number>(1);
  const [isExporting, setIsExporting] = useState<boolean>(false);
  const [exportUrl, setExportUrl] = useState<string>("");
  const [exportError, setExportError] = useState<string>("");

  const topVideoRef = useRef<HTMLVideoElement | null>(null);
  const botVideoRef = useRef<HTMLVideoElement | null>(null);
  const musicAudioRef = useRef<HTMLAudioElement | null>(null);
  const timelineRef = useRef<HTMLDivElement | null>(null);

  // Reset saat kandidat klip diganti
  useEffect(() => {
    const dur = Math.max(1, Number(activeClip.end || 45) - Number(activeClip.start || 0));
    const initId = `seg-${Date.now()}`;
    setSegments([{ id: initId, start: 0, end: dur }]);
    setSelectedSegId(initId);
    setPlayhead(0);
    setIsPlaying(false);
    setHookText(activeClip.hook || "");
    setExportUrl("");

    const mappedSubs: NleSubtitleItem[] = initialSubtitles
      .filter((s) => s.end > clipStart && s.start < clipEnd)
      .map((s, i) => ({
        id: `sub-${i}`,
        start: Math.max(0, s.start - clipStart),
        end: Math.min(dur, s.end - clipStart),
        text: s.text,
      }));
    setSubtitles(mappedSubs);
  }, [selectedClipIndex, clipStart, clipEnd]);

  const totalDuration = useMemo(
    () => Math.max(0.5, segments.reduce((acc, s) => acc + (s.end - s.start), 0)),
    [segments]
  );

  // Petakan playhead virtual (0..totalDuration) ke waktu relatif klip sebelum dipotong
  const virtualToClipOffset = (vTime: number): number => {
    let acc = 0;
    for (const seg of segments) {
      const len = seg.end - seg.start;
      if (vTime <= acc + len) {
        return seg.start + Math.max(0, vTime - acc);
      }
      acc += len;
    }
    const last = segments[segments.length - 1];
    return last ? last.end : 0;
  };

  // Sinkronisasi pemutaran video + soundtrack
  useEffect(() => {
    const vTop = topVideoRef.current;
    const vBot = botVideoRef.current;
    const aud = musicAudioRef.current;

    if (vTop) vTop.volume = Math.min(1, voiceVolume);
    if (vBot) vBot.muted = true;
    if (aud) aud.volume = Math.min(1, musicVolume);

    if (!isPlaying) {
      vTop?.pause();
      vBot?.pause();
      aud?.pause();
      return;
    }

    vTop?.play().catch(() => {});
    vBot?.play().catch(() => {});
    if (aud && audioPreviewUrl) {
      aud.play().catch(() => {});
    }

    let lastTs = performance.now();
    let rafId = 0;

    const tick = (now: number) => {
      const dt = (now - lastTs) / 1000;
      lastTs = now;
      setPlayhead((prev) => {
        const next = prev + dt;
        if (next >= totalDuration) {
          setIsPlaying(false);
          return 0;
        }
        const targetSrcTime = clipStart + virtualToClipOffset(next);
        if (vTop && Math.abs(vTop.currentTime - targetSrcTime) > 0.35) {
          vTop.currentTime = targetSrcTime;
        }
        if (vBot && Math.abs(vBot.currentTime - targetSrcTime) > 0.35) {
          vBot.currentTime = targetSrcTime;
        }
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
    if (musicAudioRef.current && audioPreviewUrl) {
      musicAudioRef.current.currentTime = clamped % Math.max(1, musicAudioRef.current.duration || 60);
    }
  };

  // Aksi Potong Video di Playhead (Split)
  const handleSplitAtPlayhead = () => {
    let acc = 0;
    const nextSegs: NleVideoSegment[] = [];
    let didSplit = false;

    for (const seg of segments) {
      const len = seg.end - seg.start;
      if (!didSplit && playhead > acc + 0.25 && playhead < acc + len - 0.25) {
        const splitPoint = seg.start + (playhead - acc);
        const s1: NleVideoSegment = { id: `seg-${Date.now()}-a`, start: seg.start, end: splitPoint };
        const s2: NleVideoSegment = { id: `seg-${Date.now()}-b`, start: splitPoint, end: seg.end };
        nextSegs.push(s1, s2);
        setSelectedSegId(s2.id);
        didSplit = true;
      } else {
        nextSegs.push(seg);
      }
      acc += len;
    }

    if (didSplit) {
      setSegments(nextSegs);
    }
  };

  const handleDeleteSegment = () => {
    if (segments.length <= 1) return;
    const filtered = segments.filter((s) => s.id !== selectedSegId);
    if (filtered.length > 0) {
      setSegments(filtered);
      setSelectedSegId(filtered[0].id);
      setPlayhead(0);
    }
  };

  const handleResetSegments = () => {
    const id = `seg-${Date.now()}`;
    setSegments([{ id, start: 0, end: rawDuration }]);
    setSelectedSegId(id);
    setPlayhead(0);
  };

  // Tambah Custom Text Layer
  const handleAddTextLayer = () => {
    const newLayer: NleTextLayer = {
      id: `txt-${Date.now()}`,
      text: "TEKS BARU",
      start: Math.max(0, Number(playhead.toFixed(1))),
      end: Math.min(totalDuration, Number((playhead + 5).toFixed(1))),
      x: 50,
      y: 24,
      fontSize: 38,
      color: "#FFFFFF",
      bgStyle: "pill",
    };
    setTextLayers((prev) => [...prev, newLayer]);
    setSelectedTextId(newLayer.id);
    setDockTab("text");
    setInspectorTarget("text");
  };

  // Upload Soundtrack Audio
  const handleUploadSoundtrack = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadingAudio(true);
    try {
      const form = new FormData();
      form.append("file", file);
      const res = await fetch(`${apiBase}/api/nle/upload-audio`, {
        method: "POST",
        body: form,
      });
      if (!res.ok) throw new Error("Gagal mengunggah audio soundtrack.");
      const data = await res.json();
      setAudioId(data.audio_id);
      setAudioName(data.filename || file.name);
      setAudioPreviewUrl(`${apiBase}${data.url}`);
      setInspectorTarget("audio");
    } catch (err: any) {
      alert(err?.message || "Gagal mengunggah berkas audio.");
    } finally {
      setUploadingAudio(false);
    }
  };

  // Export Multi-Track MP4
  const handleExportMp4 = async () => {
    setIsExporting(true);
    setExportError("");
    setExportUrl("");
    try {
      const res = await fetch(`${apiBase}/api/nle/export`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          video_id: videoId,
          clip_start: clipStart,
          clip_end: clipEnd,
          segments: segments.map((s) => ({ start: s.start, end: s.end })),
          layout,
          cam_position: camPosition,
          cam_x: camX,
          cam_y: camY,
          cam_zoom: camZoom,
          effect,
          hook_text: hookText,
          watermark,
          text_layers: textLayers,
          subtitles,
          sub_color: subColor,
          sub_y: subY,
          audio_id: audioId,
          music_volume: musicVolume,
          voice_volume: voiceVolume,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || "Gagal merender video MP4.");
      }
      setExportUrl(`${apiBase}${data.download_url}`);
    } catch (err: any) {
      setExportError(err?.message || "Terjadi kesalahan saat ekspor MP4.");
    } finally {
      setIsExporting(false);
    }
  };

  const currentClipOffset = virtualToClipOffset(playhead);
  const activeSub = subtitles.find((s) => currentClipOffset >= s.start && currentClipOffset <= s.end);
  const activeTexts = textLayers.filter((t) => playhead >= t.start && playhead <= t.end);
  const selectedTextLayer = textLayers.find((t) => t.id === selectedTextId) || null;
  const activeEffectCss = EFFECTS.find((e) => e.id === effect)?.css || "none";
  const videoSrc = `${apiBase}/source-video/${videoId}`;

  return (
    <div className="flex flex-col gap-3 select-none">
      {audioPreviewUrl && <audio ref={musicAudioRef} src={audioPreviewUrl} loop preload="auto" />}

      {/* ================= TOP STUDIO TOOLBAR & BACK BUTTON ================= */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-zinc-200 bg-white px-4 py-2.5 shadow-sm">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={onBack}
            className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-300 bg-zinc-50 px-3 py-1.5 text-xs font-semibold text-zinc-800 transition hover:bg-zinc-100"
          >
            <span>←</span>
            <span>Kembali</span>
          </button>

          <div className="h-5 w-px bg-zinc-200" />

          <div>
            <div className="flex items-center gap-2">
              <span className="text-sm font-bold text-zinc-900">Studio Editor Video</span>
              <span className="rounded-md bg-zinc-100 px-2 py-0.5 text-[11px] font-medium text-zinc-600">
                9:16 Vertical
              </span>
            </div>
            <p className="text-[11px] text-zinc-500">
              Potong segmen, tambah soundtrack, teks, efek, dan ekspor MP4
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {clips.length > 0 && (
            <select
              value={selectedClipIndex}
              onChange={(e) => onSelectClipIndex(Number(e.target.value))}
              className="rounded-lg border border-zinc-200 bg-zinc-50 px-2.5 py-1.5 text-xs font-medium text-zinc-800"
            >
              {clips.map((c, idx) => (
                <option key={idx} value={idx}>
                  #{idx + 1} • {fmtTime(c.start)}–{fmtTime(c.end)} {c.title ? `(${c.title.slice(0, 26)})` : ""}
                </option>
              ))}
            </select>
          )}

          <button
            type="button"
            onClick={onNewProject}
            className="rounded-lg border border-zinc-200 bg-white px-3 py-1.5 text-xs font-semibold text-zinc-700 hover:bg-zinc-50"
          >
            + Proyek Baru
          </button>

          <button
            type="button"
            onClick={handleExportMp4}
            disabled={isExporting}
            className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-900 px-4 py-1.5 text-xs font-semibold text-white shadow-sm transition hover:bg-zinc-800 disabled:opacity-50"
          >
            <span>{isExporting ? "Merender MP4..." : "Export MP4"}</span>
          </button>
        </div>
      </div>

      {exportError && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-xs text-red-700">
          {exportError}
        </div>
      )}

      {exportUrl && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs text-emerald-900">
          <span className="font-semibold">Render selesai! Video hasil edit siap diunduh.</span>
          <a
            href={exportUrl}
            download
            className="rounded-lg bg-emerald-600 px-3.5 py-1.5 font-semibold text-white hover:bg-emerald-700"
          >
            Unduh MP4 Sekarang
          </a>
        </div>
      )}

      {/* ================= UPPER 3-PANE STUDIO WORKSPACE ================= */}
      <div className="grid grid-cols-1 gap-3 lg:grid-cols-12">
        {/* PANE 1 (KIRI): RESOURCE & TOOL DOCK */}
        <div className="flex flex-col overflow-hidden rounded-xl border border-zinc-200 bg-white shadow-sm lg:col-span-4">
          <div className="grid grid-cols-5 border-b border-zinc-200 bg-zinc-50 text-[11px] font-semibold">
            {[
              { id: "media", label: "Layout" },
              { id: "audio", label: "Audio" },
              { id: "text", label: "Teks" },
              { id: "captions", label: "Subtitle" },
              { id: "effects", label: "Efek" },
            ].map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => {
                  setDockTab(t.id as any);
                  if (t.id === "audio") setInspectorTarget("audio");
                  else if (t.id === "text") setInspectorTarget("text");
                  else if (t.id === "captions") setInspectorTarget("captions");
                  else setInspectorTarget("video");
                }}
                className={`py-2.5 text-center transition ${
                  dockTab === t.id
                    ? "border-b-2 border-zinc-900 bg-white text-zinc-900"
                    : "text-zinc-500 hover:text-zinc-800"
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>

          <div className="max-h-[430px] flex-1 space-y-3 overflow-y-auto p-3.5 text-xs">
            {dockTab === "media" && (
              <>
                <div>
                  <label className="mb-1.5 block font-semibold text-zinc-800">Mode Tata Letak Video</label>
                  <div className="grid grid-cols-2 gap-2">
                    <button
                      type="button"
                      onClick={() => setLayout("split")}
                      className={`rounded-lg border px-3 py-2 font-semibold ${
                        layout === "split"
                          ? "border-zinc-900 bg-zinc-900 text-white"
                          : "border-zinc-200 bg-white text-zinc-700"
                      }`}
                    >
                      Split-Cam 9:16
                    </button>
                    <button
                      type="button"
                      onClick={() => setLayout("standard")}
                      className={`rounded-lg border px-3 py-2 font-semibold ${
                        layout === "standard"
                          ? "border-zinc-900 bg-zinc-900 text-white"
                          : "border-zinc-200 bg-white text-zinc-700"
                      }`}
                    >
                      Full Frame 9:16
                    </button>
                  </div>
                </div>

                <div>
                  <label className="mb-1 block font-semibold text-zinc-800">Banner Hook Tengah</label>
                  <input
                    type="text"
                    value={hookText}
                    onChange={(e) => setHookText(e.target.value)}
                    placeholder="Contoh: DETIK-DETIK MENEGANGKAN!"
                    className="w-full rounded-lg border border-zinc-200 px-3 py-2 text-xs"
                  />
                </div>

                <div>
                  <label className="mb-1 block font-semibold text-zinc-800">Watermark Channel</label>
                  <input
                    type="text"
                    value={watermark}
                    onChange={(e) => setWatermark(e.target.value)}
                    placeholder="@clipforge"
                    className="w-full rounded-lg border border-zinc-200 px-3 py-2 text-xs"
                  />
                </div>
              </>
            )}

            {dockTab === "audio" && (
              <div className="space-y-3">
                <div className="rounded-lg border border-dashed border-zinc-300 bg-zinc-50 p-3 text-center">
                  <p className="mb-2 font-semibold text-zinc-800">Tambah Soundtrack / Backsound</p>
                  <label className="inline-block cursor-pointer rounded-lg bg-zinc-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-zinc-800">
                    {uploadingAudio ? "Mengunggah..." : "+ Pilih File MP3 / WAV"}
                    <input
                      type="file"
                      accept="audio/*"
                      onChange={handleUploadSoundtrack}
                      className="hidden"
                    />
                  </label>
                  {audioName && (
                    <div className="mt-2 flex items-center justify-between rounded-md bg-white px-2.5 py-1.5 text-[11px] font-medium text-emerald-700 border border-emerald-200">
                      <span className="truncate">{audioName}</span>
                      <button
                        type="button"
                        onClick={() => {
                          setAudioId(null);
                          setAudioName("");
                          setAudioPreviewUrl("");
                        }}
                        className="ml-2 text-red-600 hover:underline"
                      >
                        Hapus
                      </button>
                    </div>
                  )}
                </div>

                <div>
                  <div className="mb-1 flex justify-between font-medium text-zinc-700">
                    <span>Volume Suara Utama (Streamer)</span>
                    <span>{Math.round(voiceVolume * 100)}%</span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={1.5}
                    step={0.05}
                    value={voiceVolume}
                    onChange={(e) => setVoiceVolume(Number(e.target.value))}
                    className="w-full accent-zinc-900"
                  />
                </div>

                <div>
                  <div className="mb-1 flex justify-between font-medium text-zinc-700">
                    <span>Volume Soundtrack Musik</span>
                    <span>{Math.round(musicVolume * 100)}%</span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={1}
                    step={0.05}
                    value={musicVolume}
                    onChange={(e) => setMusicVolume(Number(e.target.value))}
                    className="w-full accent-zinc-900"
                  />
                </div>
              </div>
            )}

            {dockTab === "text" && (
              <div className="space-y-2.5">
                <button
                  type="button"
                  onClick={handleAddTextLayer}
                  className="w-full rounded-lg bg-zinc-900 py-2 font-semibold text-white hover:bg-zinc-800"
                >
                  + Tambah Lapisan Teks Baru
                </button>

                {textLayers.length === 0 ? (
                  <p className="py-4 text-center text-zinc-400">
                    Belum ada teks tambahan. Klik tombol di atas untuk menambahkan judul atau catatan di layar.
                  </p>
                ) : (
                  textLayers.map((tl, idx) => (
                    <div
                      key={tl.id}
                      onClick={() => {
                        setSelectedTextId(tl.id);
                        setInspectorTarget("text");
                      }}
                      className={`cursor-pointer rounded-lg border p-2.5 transition ${
                        selectedTextId === tl.id
                          ? "border-zinc-900 bg-zinc-50"
                          : "border-zinc-200 hover:bg-zinc-50"
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-zinc-800">
                          Teks #{idx + 1}: {tl.text}
                        </span>
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            setTextLayers((prev) => prev.filter((item) => item.id !== tl.id));
                          }}
                          className="text-[11px] text-red-600 hover:underline"
                        >
                          Hapus
                        </button>
                      </div>
                      <div className="mt-1 text-[11px] text-zinc-500">
                        Tampil: {fmtTime(tl.start)} – {fmtTime(tl.end)}
                      </div>
                    </div>
                  ))
                )}
              </div>
            )}

            {dockTab === "captions" && (
              <div className="space-y-2.5">
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="mb-1 block font-medium text-zinc-700">Warna Highlight</label>
                    <input
                      type="color"
                      value={subColor}
                      onChange={(e) => setSubColor(e.target.value)}
                      className="h-8 w-full cursor-pointer rounded border border-zinc-200"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block font-medium text-zinc-700">Posisi Tinggi ({subY}%)</label>
                    <input
                      type="range"
                      min={15}
                      max={88}
                      value={subY}
                      onChange={(e) => setSubY(Number(e.target.value))}
                      className="mt-2 w-full accent-zinc-900"
                    />
                  </div>
                </div>

                <div className="space-y-1.5 pt-1">
                  <p className="font-semibold text-zinc-800">Edit Teks Subtitle ({subtitles.length} baris)</p>
                  {subtitles.map((sub) => (
                    <div key={sub.id} className="rounded-lg border border-zinc-200 p-2">
                      <div className="mb-1 flex justify-between text-[10px] text-zinc-400">
                        <span>{fmtTime(sub.start)} → {fmtTime(sub.end)}</span>
                        <button
                          type="button"
                          onClick={() => seekTo(sub.start)}
                          className="text-zinc-700 hover:underline"
                        >
                          Lompat
                        </button>
                      </div>
                      <input
                        type="text"
                        value={sub.text}
                        onChange={(e) =>
                          setSubtitles((prev) =>
                            prev.map((item) => (item.id === sub.id ? { ...item, text: e.target.value } : item))
                          )
                        }
                        className="w-full rounded border border-zinc-200 px-2 py-1 text-xs font-medium text-zinc-900"
                      />
                    </div>
                  ))}
                </div>
              </div>
            )}

            {dockTab === "effects" && (
              <div className="grid grid-cols-2 gap-2">
                {EFFECTS.map((ef) => (
                  <button
                    key={ef.id}
                    type="button"
                    onClick={() => setEffect(ef.id)}
                    className={`rounded-lg border p-2.5 text-left transition ${
                      effect === ef.id
                        ? "border-zinc-900 bg-zinc-900 text-white"
                        : "border-zinc-200 bg-white text-zinc-800 hover:bg-zinc-50"
                    }`}
                  >
                    <div className="font-semibold">{ef.label}</div>
                    <div className={`text-[10px] ${effect === ef.id ? "text-zinc-300" : "text-zinc-400"}`}>
                      {ef.badge}
                    </div>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* PANE 2 (TENGAH): LIVE CANVAS PLAYER */}
        <div className="flex flex-col items-center justify-between rounded-xl border border-zinc-200 bg-zinc-950 p-3 text-white shadow-sm lg:col-span-4">
          <div className="relative aspect-[9/16] h-[380px] overflow-hidden rounded-lg bg-black shadow-lg ring-1 ring-white/15">
            {layout === "split" ? (
              <div className="flex h-full w-full flex-col">
                <div className="relative h-1/2 w-full overflow-hidden">
                  <video
                    ref={topVideoRef}
                    src={videoSrc}
                    playsInline
                    preload="auto"
                    style={{
                      filter: activeEffectCss,
                      transform:
                        camPosition === "top"
                          ? `scale(${(1 / Math.max(0.25, camZoom)).toFixed(2)})`
                          : "scale(1.3)",
                      transformOrigin:
                        camPosition === "top"
                          ? `${Math.round(camX * 100)}% ${Math.round(camY * 100)}%`
                          : "50% 50%",
                    }}
                    className="h-full w-full object-cover"
                  />
                </div>
                <div className="relative h-1/2 w-full overflow-hidden border-t border-white/15">
                  <video
                    ref={botVideoRef}
                    src={videoSrc}
                    playsInline
                    muted
                    preload="auto"
                    style={{
                      filter: activeEffectCss,
                      transform:
                        camPosition === "bottom"
                          ? `scale(${(1 / Math.max(0.25, camZoom)).toFixed(2)})`
                          : "scale(1.3)",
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
                ref={topVideoRef}
                src={videoSrc}
                playsInline
                preload="auto"
                style={{ filter: activeEffectCss }}
                className="h-full w-full object-cover"
              />
            )}

            {/* Watermark Preview */}
            {watermark.trim() && (
              <div className="pointer-events-none absolute left-2.5 top-2.5 rounded bg-black/40 px-1.5 py-0.5 text-[10px] font-bold text-white/85">
                {watermark}
              </div>
            )}

            {/* Hook Banner Preview */}
            {hookText.trim() && (
              <div
                style={{ top: layout === "split" ? "49%" : "16%" }}
                className="pointer-events-none absolute left-1/2 w-[88%] -translate-x-1/2 -translate-y-1/2 rounded bg-black/80 px-2.5 py-1 text-center text-[11px] font-extrabold uppercase tracking-wide text-white shadow"
              >
                {hookText}
              </div>
            )}

            {/* Custom Text Layers Preview */}
            {activeTexts.map((tl) => (
              <div
                key={tl.id}
                onClick={() => {
                  setSelectedTextId(tl.id);
                  setInspectorTarget("text");
                }}
                style={{
                  left: `${tl.x}%`,
                  top: `${tl.y}%`,
                  color: tl.color,
                  fontSize: `${Math.max(11, Math.round(tl.fontSize * 0.34))}px`,
                }}
                className={`absolute -translate-x-1/2 -translate-y-1/2 cursor-pointer px-2 py-0.5 text-center font-extrabold uppercase drop-shadow ${
                  tl.bgStyle === "pill" ? "rounded-md bg-black/75" : ""
                }`}
              >
                {tl.text}
              </div>
            ))}

            {/* Live Subtitle Preview */}
            {activeSub && (
              <div
                style={{ top: `${subY}%`, color: subColor }}
                className="pointer-events-none absolute left-1/2 w-[90%] -translate-x-1/2 -translate-y-1/2 text-center text-xs font-black uppercase tracking-wide drop-shadow-[0_2px_4px_rgba(0,0,0,0.95)]"
              >
                {activeSub.text}
              </div>
            )}
          </div>

          {/* Player Controls */}
          <div className="mt-2.5 flex w-full items-center justify-between rounded-lg bg-zinc-900 px-3 py-1.5 text-xs">
            <span className="font-mono text-[11px] text-zinc-300">
              {fmtTime(playhead)} / {fmtTime(totalDuration)}
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => seekTo(playhead - 1)}
                className="rounded px-2 py-0.5 text-zinc-300 hover:bg-zinc-800"
              >
                -1d
              </button>
              <button
                type="button"
                onClick={() => setIsPlaying((p) => !p)}
                className="rounded-md bg-white px-3 py-1 font-bold text-zinc-900 hover:bg-zinc-200"
              >
                {isPlaying ? "Pause" : "Play"}
              </button>
              <button
                type="button"
                onClick={() => seekTo(playhead + 1)}
                className="rounded px-2 py-0.5 text-zinc-300 hover:bg-zinc-800"
              >
                +1d
              </button>
            </div>
          </div>
        </div>

        {/* PANE 3 (KANAN): INSPECTOR / PROPERTI */}
        <div className="flex flex-col rounded-xl border border-zinc-200 bg-white p-3.5 shadow-sm lg:col-span-4">
          <div className="mb-3 flex items-center justify-between border-b border-zinc-100 pb-2">
            <span className="text-xs font-bold text-zinc-900">
              {inspectorTarget === "text" && selectedTextLayer
                ? "Properti Teks Terpilih"
                : inspectorTarget === "audio"
                ? "Properti Audio & Soundtrack"
                : "Properti Kamera & Framing"}
            </span>
            <span className="rounded bg-zinc-100 px-2 py-0.5 text-[10px] font-semibold text-zinc-600">
              Inspector
            </span>
          </div>

          {inspectorTarget === "text" && selectedTextLayer ? (
            <div className="space-y-3 text-xs">
              <div>
                <label className="mb-1 block font-medium text-zinc-700">Isi Teks</label>
                <input
                  type="text"
                  value={selectedTextLayer.text}
                  onChange={(e) =>
                    setTextLayers((prev) =>
                      prev.map((t) => (t.id === selectedTextLayer.id ? { ...t, text: e.target.value } : t))
                    )
                  }
                  className="w-full rounded-lg border border-zinc-200 px-2.5 py-1.5"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="mb-1 block font-medium text-zinc-700">Mulai (detik)</label>
                  <input
                    type="number"
                    step={0.1}
                    min={0}
                    max={totalDuration}
                    value={selectedTextLayer.start}
                    onChange={(e) =>
                      setTextLayers((prev) =>
                        prev.map((t) =>
                          t.id === selectedTextLayer.id ? { ...t, start: Number(e.target.value) } : t
                        )
                      )
                    }
                    className="w-full rounded-lg border border-zinc-200 px-2 py-1"
                  />
                </div>
                <div>
                  <label className="mb-1 block font-medium text-zinc-700">Selesai (detik)</label>
                  <input
                    type="number"
                    step={0.1}
                    min={0}
                    max={totalDuration}
                    value={selectedTextLayer.end}
                    onChange={(e) =>
                      setTextLayers((prev) =>
                        prev.map((t) =>
                          t.id === selectedTextLayer.id ? { ...t, end: Number(e.target.value) } : t
                        )
                      )
                    }
                    className="w-full rounded-lg border border-zinc-200 px-2 py-1"
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="mb-1 block font-medium text-zinc-700">Posisi X ({selectedTextLayer.x}%)</label>
                  <input
                    type="range"
                    min={5}
                    max={95}
                    value={selectedTextLayer.x}
                    onChange={(e) =>
                      setTextLayers((prev) =>
                        prev.map((t) => (t.id === selectedTextLayer.id ? { ...t, x: Number(e.target.value) } : t))
                      )
                    }
                    className="w-full accent-zinc-900"
                  />
                </div>
                <div>
                  <label className="mb-1 block font-medium text-zinc-700">Posisi Y ({selectedTextLayer.y}%)</label>
                  <input
                    type="range"
                    min={5}
                    max={95}
                    value={selectedTextLayer.y}
                    onChange={(e) =>
                      setTextLayers((prev) =>
                        prev.map((t) => (t.id === selectedTextLayer.id ? { ...t, y: Number(e.target.value) } : t))
                      )
                    }
                    className="w-full accent-zinc-900"
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="mb-1 block font-medium text-zinc-700">Warna Teks</label>
                  <input
                    type="color"
                    value={selectedTextLayer.color}
                    onChange={(e) =>
                      setTextLayers((prev) =>
                        prev.map((t) =>
                          t.id === selectedTextLayer.id ? { ...t, color: e.target.value } : t
                        )
                      )
                    }
                    className="h-8 w-full rounded border border-zinc-200"
                  />
                </div>
                <div>
                  <label className="mb-1 block font-medium text-zinc-700">Latar Teks</label>
                  <select
                    value={selectedTextLayer.bgStyle}
                    onChange={(e) =>
                      setTextLayers((prev) =>
                        prev.map((t) =>
                          t.id === selectedTextLayer.id ? { ...t, bgStyle: e.target.value as any } : t
                        )
                      )
                    }
                    className="w-full rounded-lg border border-zinc-200 px-2 py-1.5"
                  >
                    <option value="pill">Kotak Gelap</option>
                    <option value="dark">Outline Saja</option>
                    <option value="none">Polos</option>
                  </select>
                </div>
              </div>
            </div>
          ) : (
            <div className="space-y-3 text-xs">
              <div>
                <label className="mb-1 block font-medium text-zinc-700">Susunan Facecam</label>
                <select
                  value={camPosition}
                  onChange={(e) => setCamPosition(e.target.value as "top" | "bottom")}
                  className="w-full rounded-lg border border-zinc-200 px-2.5 py-1.5"
                >
                  <option value="top">Facecam Atas • Gameplay Bawah</option>
                  <option value="bottom">Gameplay Atas • Facecam Bawah</option>
                </select>
              </div>

              <div>
                <label className="mb-1 block font-medium text-zinc-700">Preset Sudut Kamera</label>
                <div className="grid grid-cols-4 gap-1.5">
                  {[
                    { label: "Kanan Bawah", x: 0.99, y: 0.99 },
                    { label: "Kiri Bawah", x: 0.01, y: 0.99 },
                    { label: "Kanan Atas", x: 0.99, y: 0.01 },
                    { label: "Kiri Atas", x: 0.01, y: 0.01 },
                  ].map((preset) => (
                    <button
                      key={preset.label}
                      type="button"
                      onClick={() => {
                        setCamX(preset.x);
                        setCamY(preset.y);
                      }}
                      className="rounded border border-zinc-200 px-1.5 py-1 text-[10px] font-medium hover:bg-zinc-100"
                    >
                      {preset.label}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <div className="mb-1 flex justify-between font-medium text-zinc-700">
                  <span>Geser X</span>
                  <span>{Math.round(camX * 100)}%</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={1}
                  step={0.01}
                  value={camX}
                  onChange={(e) => setCamX(Number(e.target.value))}
                  className="w-full accent-zinc-900"
                />
              </div>

              <div>
                <div className="mb-1 flex justify-between font-medium text-zinc-700">
                  <span>Geser Y</span>
                  <span>{Math.round(camY * 100)}%</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={1}
                  step={0.01}
                  value={camY}
                  onChange={(e) => setCamY(Number(e.target.value))}
                  className="w-full accent-zinc-900"
                />
              </div>

              <div>
                <div className="mb-1 flex justify-between font-medium text-zinc-700">
                  <span>Zoom Wajah</span>
                  <span>{(1 / Math.max(0.25, camZoom)).toFixed(1)}x</span>
                </div>
                <input
                  type="range"
                  min={0.25}
                  max={0.65}
                  step={0.01}
                  value={camZoom}
                  onChange={(e) => setCamZoom(Number(e.target.value))}
                  className="w-full accent-zinc-900"
                />
              </div>
            </div>
          )}
        </div>
      </div>

      {/* ================= BOTTOM FULL-WIDTH MULTI-TRACK TIMELINE ================= */}
      <div className="rounded-xl border border-zinc-200 bg-zinc-900 p-3 text-white shadow-sm">
        {/* Timeline Action Toolbar */}
        <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2 border-b border-zinc-800 pb-2 text-xs">
          <div className="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              onClick={handleSplitAtPlayhead}
              className="inline-flex items-center gap-1 rounded-md bg-zinc-800 px-2.5 py-1.5 font-semibold text-white transition hover:bg-zinc-700"
              title="Potong video tepat di garis playhead"
            >
              <span>✂️ Potong (Split)</span>
            </button>
            <button
              type="button"
              onClick={handleDeleteSegment}
              disabled={segments.length <= 1}
              className="inline-flex items-center gap-1 rounded-md bg-zinc-800 px-2.5 py-1.5 font-semibold text-red-400 transition hover:bg-zinc-700 disabled:opacity-40"
            >
              <span>🗑️ Hapus Potongan</span>
            </button>
            <button
              type="button"
              onClick={handleResetSegments}
              className="rounded-md bg-zinc-800 px-2.5 py-1.5 text-zinc-300 hover:bg-zinc-700"
            >
              ↺ Reset Potongan
            </button>
            <div className="mx-1 h-4 w-px bg-zinc-700" />
            <button
              type="button"
              onClick={handleAddTextLayer}
              className="rounded-md bg-zinc-800 px-2.5 py-1.5 font-medium text-amber-300 hover:bg-zinc-700"
            >
              + Teks
            </button>
            <button
              type="button"
              onClick={() => setDockTab("audio")}
              className="rounded-md bg-zinc-800 px-2.5 py-1.5 font-medium text-emerald-300 hover:bg-zinc-700"
            >
              + Soundtrack
            </button>
          </div>

          <div className="flex items-center gap-2 text-[11px] text-zinc-400">
            <span>Zoom Timeline</span>
            <input
              type="range"
              min={1}
              max={3}
              step={0.25}
              value={timelineZoom}
              onChange={(e) => setTimelineZoom(Number(e.target.value))}
              className="w-24 accent-sky-400"
            />
          </div>
        </div>

        {/* Scrollable Multi-Track Canvas */}
        <div className="overflow-x-auto pb-1">
          <div
            ref={timelineRef}
            onClick={(e) => {
              const rect = e.currentTarget.getBoundingClientRect();
              const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
              seekTo(ratio * totalDuration);
            }}
            style={{ width: `${timelineZoom * 100}%`, minWidth: "100%" }}
            className="relative cursor-pointer space-y-2 rounded-lg bg-zinc-950 p-2.5"
          >
            {/* Playhead Vertical Line */}
            <div
              style={{ left: `${(playhead / totalDuration) * 100}%` }}
              className="pointer-events-none absolute bottom-0 top-0 z-20 w-0.5 bg-sky-400"
            >
              <div className=" -ml-1.5 h-3 w-3 rounded-full bg-sky-400 shadow" />
            </div>

            {/* TRACK 1: VIDEO SEGMENTS (POTONG-POTONG VIDEO) */}
            <div>
              <div className="mb-1 flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-zinc-400">
                <span>Track V1 • Video & Potongan ({segments.length} segmen)</span>
                <span>Klik segmen lalu tekan Potong / Hapus</span>
              </div>
              <div className="flex h-11 w-full gap-1 rounded-md bg-zinc-900 p-1">
                {segments.map((seg, idx) => {
                  const widthPct = ((seg.end - seg.start) / totalDuration) * 100;
                  const isSel = seg.id === selectedSegId;
                  return (
                    <div
                      key={seg.id}
                      onClick={(e) => {
                        e.stopPropagation();
                        setSelectedSegId(seg.id);
                        setInspectorTarget("video");
                      }}
                      style={{ width: `${widthPct}%` }}
                      className={`flex h-full items-center justify-between overflow-hidden rounded px-2 text-[11px] font-semibold transition ${
                        isSel
                          ? "bg-sky-600 text-white ring-2 ring-white"
                          : "bg-zinc-700 text-zinc-200 hover:bg-zinc-600"
                      }`}
                    >
                      <span className="truncate">Segmen {idx + 1}</span>
                      <span className="ml-1 font-mono text-[10px] opacity-80">
                        {(seg.end - seg.start).toFixed(1)}d
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* TRACK 2: TEXT & SUBTITLE OVERLAYS */}
            <div>
              <div className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-zinc-400">
                Track T1 • Teks Tambahan & Subtitle ({textLayers.length} teks, {subtitles.length} subtitle)
              </div>
              <div className="relative h-8 w-full overflow-hidden rounded-md bg-zinc-900">
                {subtitles.map((sub) => {
                  const leftPct = (sub.start / totalDuration) * 100;
                  const wPct = Math.max(1.5, ((sub.end - sub.start) / totalDuration) * 100);
                  return (
                    <div
                      key={sub.id}
                      style={{ left: `${leftPct}%`, width: `${wPct}%` }}
                      className="absolute bottom-0.5 top-0.5 truncate rounded bg-indigo-500/50 px-1 text-[9px] leading-6 text-indigo-100"
                    >
                      {sub.text}
                    </div>
                  );
                })}
                {textLayers.map((tl) => {
                  const leftPct = (tl.start / totalDuration) * 100;
                  const wPct = Math.max(3, ((tl.end - tl.start) / totalDuration) * 100);
                  return (
                    <div
                      key={tl.id}
                      onClick={(e) => {
                        e.stopPropagation();
                        setSelectedTextId(tl.id);
                        setInspectorTarget("text");
                      }}
                      style={{ left: `${leftPct}%`, width: `${wPct}%` }}
                      className="absolute bottom-0.5 top-0.5 z-10 truncate rounded bg-amber-500 px-1.5 text-[10px] font-bold leading-6 text-zinc-950 shadow"
                    >
                      T: {tl.text}
                    </div>
                  );
                })}
              </div>
            </div>

            {/* TRACK 3: SOUNDTRACK / AUDIO */}
            <div>
              <div className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-zinc-400">
                Track A1 • Audio & Soundtrack
              </div>
              <div className="flex h-8 w-full items-center rounded-md bg-zinc-900 px-2 text-[11px]">
                {audioName ? (
                  <div className="flex h-6 w-full items-center justify-between rounded bg-emerald-600/80 px-2.5 font-semibold text-white">
                    <span className="truncate">🎵 Soundtrack: {audioName}</span>
                    <span>Vol {Math.round(musicVolume * 100)}%</span>
                  </div>
                ) : (
                  <span className="text-zinc-500">
                    Audio asli video aktif (klik "+ Soundtrack" untuk menambahkan musik latar)
                  </span>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
'''
nle_tsx_path.write_text(nle_tsx, encoding="utf-8")

# ==============================================================================
# 3. HUBUNGKAN NleVideoEditor KE D:\CLIP\app\page.tsx
# ==============================================================================
page_path = Path(r"D:\CLIP\app\page.tsx")
p_code = page_path.read_text(encoding="utf-8")

# Buat cadangan page.tsx sebelum modifikasi
backup_path = Path(r"D:\CLIP\app\page.tsx.bak")
if not backup_path.exists():
    backup_path.write_text(p_code, encoding="utf-8")

if "NleVideoEditor" not in p_code:
    p_code = 'import NleVideoEditor from "./components/NleVideoEditor";\n' + p_code

    # Deteksi nama state umum di page.tsx agar integrasi mulus
    api_var = "API_BASE" if "API_BASE" in p_code else '"http://localhost:8000"'
    vid_var = "videoId" if "videoId" in p_code else '""'
    clips_var = "clips" if re.search(r"\bclips\b", p_code) else "[]"
    sel_idx_var = "selectedClipIndex" if "selectedClipIndex" in p_code else ("selectedIndex" if "selectedIndex" in p_code else "0")
    set_sel_idx = f"set{sel_idx_var[0].upper() + sel_idx_var[1:]}" if sel_idx_var != "0" else "(() => {})"

    # Deteksi fungsi kembali ke halaman sebelumnya
    if "setActiveTab" in p_code:
        back_expr = f'() => setActiveTab({clips_var}.length > 0 ? "clips" : "new")'
        new_expr = '() => setActiveTab("new")'
    elif "setView" in p_code:
        back_expr = f'() => setView({clips_var}.length > 0 ? "clips" : "new")'
        new_expr = '() => setView("new")'
    elif "setStep" in p_code:
        back_expr = f'() => setStep({clips_var}.length > 0 ? "clips" : "new")'
        new_expr = '() => setStep("new")'
    else:
        back_expr = "() => window.history.back()"
        new_expr = "() => window.location.reload()"

    subs_var = "segments" if re.search(r"\bsegments\b", p_code) else ("transcript" if re.search(r"\btranscript\b", p_code) else "[]")

    # Ganti blok konten utama Editor Klip dengan NleVideoEditor
    editor_heading_idx = p_code.find("Editor Klip")
    if editor_heading_idx != -1:
        # Cari pembuka tag container editor tepat sebelum "Editor Klip"
        start_div = p_code.rfind("<div", 0, editor_heading_idx)
        # Cari penutup view editor sebelum akhir komponen atau cabang tab berikutnya
        kembali_idx = p_code.find("Kembali ke proyek", editor_heading_idx)
        if start_div != -1 and kembali_idx != -1:
            # Cari akhir blok JSX editor dengan menghitung keseimbangan kurung kurawal { }
            brace_start = p_code.rfind("{", 0, start_div)
            if brace_start != -1:
                depth = 0
                end_brace = -1
                for pos in range(brace_start, len(p_code)):
                    ch = p_code[pos]
                    if ch == "{":
                        depth += 1
                    elif ch == "}":
                        depth -= 1
                        if depth == 0:
                            end_brace = pos
                            break
                if end_brace != -1:
                    replacement_jsx = f'''{{
            <NleVideoEditor
              apiBase={{{api_var}}}
              videoId={{{vid_var}}}
              clips={{{clips_var}}}
              selectedClipIndex={{{sel_idx_var}}}
              onSelectClipIndex={{{set_sel_idx}}}
              initialSubtitles={{{subs_var}}}
              onBack={{{back_expr}}}
              onNewProject={{{new_expr}}}
            />
          }}'''
                    p_code = p_code[:brace_start] + replacement_jsx + p_code[end_brace + 1:]

    page_path.write_text(p_code, encoding="utf-8")

py_compile.compile(str(main_path), doraise=True)
print("[OK] Backend NLE & Frontend NleVideoEditor.tsx berhasil dipasang!")
