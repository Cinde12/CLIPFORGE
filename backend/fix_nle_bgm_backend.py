import os, py_compile, re, subprocess, tempfile
from pathlib import Path

main_path = Path(r"D:\CLIP\backend\app\main.py")
m_code = main_path.read_text(encoding="utf-8")

# Pastikan endpoint upload-audio mengembalikan audio_url agar bisa diputar langsung jika dibutuhkan
if '"/api/nle/media-file/' not in m_code:
    serve_audio_ep = '''
@app.get("/api/nle/audio-file/{audio_id}")
async def nle_get_audio_file(audio_id: str):
    from fastapi.responses import FileResponse
    safe_stem = Path(audio_id).stem
    for folder_name in ["clipforge_nle_audio", "clipforge_nle_media"]:
        d = Path(tempfile.gettempdir()) / folder_name
        if d.exists():
            matches = list(d.glob(f"{safe_stem}.*"))
            if matches and matches[0].exists():
                return FileResponse(str(matches[0]))
    raise HTTPException(status_code=404, detail="File audio tidak ditemukan")
'''
    m_code += "\n" + serve_audio_ep

# Perbarui pencampuran BGM saat export agar menghormati bgm_start & bgm_end dari timeline
old_bgm_pattern = r'if req\.audio_id:[\s\S]*?(?=\n[ \t]*(?:if getattr\(req, "tts_tracks"|_nle_mix_tts|_nle_apply_track_offsets|_nle_overlay_images|return \{))'
new_bgm_block = '''if req.audio_id:
        safe_aid = Path(str(req.audio_id)).stem
        bgm_file = None
        for folder_name in ["clipforge_nle_audio", "clipforge_nle_media"]:
            d = Path(tempfile.gettempdir()) / folder_name
            if d.exists():
                m_files = list(d.glob(f"{safe_aid}.*"))
                if m_files and m_files[0].exists():
                    bgm_file = str(m_files[0])
                    break
        if bgm_file and os.path.exists(str(out_path)):
            b_start = max(0.0, float(getattr(req, "bgm_start", 0.0) or 0.0))
            b_end = float(getattr(req, "bgm_end", 0.0) or 0.0)
            b_vol = max(0.0, min(2.0, float(getattr(req, "music_volume", 0.35) or 0.35)))
            o_vol = max(0.0, min(2.0, float(getattr(req, "orig_volume", 1.0) or 1.0)))
            b_dur = max(0.2, b_end - b_start) if b_end > b_start + 0.1 else 0.0
            delay_ms = int(round(b_start * 1000))
            probe_a = subprocess.run(
                ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", str(out_path)],
                capture_output=True, text=True
            )
            has_vid_a = bool(probe_a.stdout.strip())
            bgm_in = ["-stream_loop", "-1", "-i", bgm_file] if b_dur > 0 else ["-i", bgm_file]
            a_bgm = f"[1:a]aresample=44100,volume={b_vol:.2f}"
            if b_dur > 0:
                a_bgm += f",atrim=0:{b_dur:.2f},asetpts=PTS-STARTPTS"
            if delay_ms > 0:
                a_bgm += f",adelay={delay_ms}|{delay_ms}"
            a_bgm += "[abgm]"
            tmp_bgm = f"{out_path}.bgm.mp4"
            if has_vid_a:
                fc = f"[0:a]aresample=44100,volume={o_vol:.2f}[aorig];{a_bgm};[aorig][abgm]amix=inputs=2:duration=first:dropout_transition=2[aout]"
            else:
                fc = f"{a_bgm};[abgm]anull[aout]"
            cmd_bgm = ["ffmpeg", "-y", "-i", str(out_path), *bgm_in, "-filter_complex", fc, "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", tmp_bgm]
            res_bgm = subprocess.run(cmd_bgm, capture_output=True, text=True)
            if res_bgm.returncode == 0 and os.path.exists(tmp_bgm):
                os.replace(tmp_bgm, str(out_path))
            elif os.path.exists(tmp_bgm):
                os.remove(tmp_bgm)
'''

if re.search(old_bgm_pattern, m_code):
    m_code = re.sub(old_bgm_pattern, new_bgm_block, m_code, count=1)

main_path.write_text(m_code, encoding="utf-8")
py_compile.compile(str(main_path), doraise=True)
print("[OK 1/2] Backend audio & BGM timing diperbarui!")
