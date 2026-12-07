# CLIPFORGE Local AI Backend (Windows)

Backend lokal FastAPI untuk PC Windows + RAM 16 GB + NVIDIA RTX 3050 6 GB.

## Fitur API
- `GET /health` — status backend dan deteksi FFmpeg/FFprobe di PATH.
- `POST /media/metadata` — unggah video dan baca durasi/resolusi dengan FFprobe.
- `POST /transcribe` — faster-whisper, default `small`, CUDA `int8_float16`, VAD aktif, beam size 5.
- `POST /analyze` — transkripsi lalu kandidat klip berbasis heuristik teks.
- `POST /export` — potong dan render MP4 H.264 + AAC dengan FFmpeg.

Swagger UI: http://127.0.0.1:8000/docs

## Prasyarat
1. Python 3.11 64-bit.
2. NVIDIA driver yang mendukung CUDA 12.
3. FFmpeg Windows build; tambahkan folder `bin` ke PATH sehingga `ffmpeg` dan `ffprobe` bisa dipanggil dari Command Prompt.
4. Untuk GPU faster-whisper/CTranslate2: runtime CUDA 12 cuBLAS dan cuDNN 9 yang cocok dengan versi CTranslate2. Ikuti dokumentasi resmi faster-whisper; jangan menganggap memasang CUDA Toolkit saja otomatis memasang semua runtime yang dibutuhkan.

## Menjalankan
Jalankan `start-windows.bat`. Pertama kali, pip memasang dependensi dan model Whisper diunduh saat transkripsi pertama kali. Model default `small` membutuhkan ruang disk dan VRAM; jika inisialisasi GPU gagal, backend otomatis mencoba `base` di CPU `int8`.

Konfigurasi dapat diubah melalui environment variables; lihat `.env.example`. Backend bind hanya ke localhost (127.0.0.1), bukan jaringan publik.

## Catatan integrasi
Ini adalah backend API awal yang ditambahkan ke proyek Next.js. UI frontend saat ini belum memanggil endpoint `/transcribe`, `/analyze`, atau `/export`; integrasi kontrol frontend masih merupakan langkah berikutnya. Endpoint menerima unggahan file lokal, bukan URL YouTube. Gunakan media yang Anda miliki atau berizin untuk diproses.

Analisis kandidat klip masih berdasarkan transkrip dan heuristik kata/tanda baca/kepadatan dialog. Ini bukan model pemahaman adegan visual. Proses ekspor saat ini memakai encoding CPU FFmpeg (`libx264`); CUDA dipakai untuk transkripsi Whisper.
