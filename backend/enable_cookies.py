from pathlib import Path

path = Path(r"D:\CLIP\backend\app\services.py")
code = path.read_text(encoding="utf-8")

old_block = '''    if ffmpeg_bin:
        ydl_opts["merge_output_format"] = "mp4"
        ydl_opts["ffmpeg_location"] = ffmpeg_bin

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.extract_info(clean_url, download=True)'''

new_block = '''    if ffmpeg_bin:
        ydl_opts["merge_output_format"] = "mp4"
        ydl_opts["ffmpeg_location"] = ffmpeg_bin

    cookie_file = Path(__file__).resolve().parent.parent / "cookies.txt"
    if cookie_file.exists() and cookie_file.stat().st_size > 0:
        ydl_opts["cookiefile"] = str(cookie_file)

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.extract_info(clean_url, download=True)
    except Exception as e:
        if "confirm your age" in str(e).lower():
            raise RuntimeError(
                "Video dibatasi usia (18+). Simpan cookies YouTube ke D:\\CLIP\\backend\\cookies.txt lalu coba lagi."
            )
        raise'''

assert old_block in code, "Blok target tidak ditemukan di services.py"
path.write_text(code.replace(old_block, new_block, 1), encoding="utf-8")
print("Dukungan cookies YouTube berhasil ditambahkan ke services.py!")
