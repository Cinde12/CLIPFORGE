from pathlib import Path

path = Path(r"D:\CLIP\backend\app\services.py")
code = path.read_text(encoding="utf-8")

old_block = '''    ffmpeg_bin = shutil.which(FFMPEG)
    ydl_opts = {
        "format": (
            "bestvideo[vcodec^=avc1][ext=mp4]+bestaudio[ext=m4a]/"
            "bestvideo[vcodec!=none][ext=mp4]+bestaudio[ext=m4a]/"
            "best[vcodec!=none][ext=mp4]/best[vcodec!=none]"
        ) if ffmpeg_bin else "best[vcodec!=none][ext=mp4]/best[vcodec!=none]",
        "outtmpl": out_tmpl,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "max_filesize": MAX_UPLOAD_MB * 1024 * 1024,
    }'''

new_block = '''    ffmpeg_bin = shutil.which(FFMPEG) or (FFMPEG if Path(FFMPEG).exists() else None)
    ydl_opts = {
        "format": (
            "bestvideo[height<=1080][vcodec!=none][ext!=mhtml]+bestaudio/"
            "best[height<=1080][vcodec!=none][ext!=mhtml]/"
            "bestvideo[vcodec!=none][ext!=mhtml]+bestaudio/"
            "best[vcodec!=none][ext!=mhtml]"
        ) if ffmpeg_bin else "best[height<=1080][vcodec!=none][ext!=mhtml]/best[vcodec!=none][ext!=mhtml]",
        "outtmpl": out_tmpl,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
    }'''

assert old_block in code, "Blok target tidak ditemukan di services.py"
path.write_text(code.replace(old_block, new_block, 1), encoding="utf-8")
print("yt-dlp diperbarui & format video YouTube di services.py berhasil diperbaiki!")
