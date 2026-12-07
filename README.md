# CLIPFORGE Creator Studio

Dashboard UI inspired by the workflow patterns described on Klipers: paste a video URL or upload a source, choose Quick Process / Manual Setup / Split-Cam / Overlay Content, configure clip duration and quantity, scan a timestamped SRT/VTT transcript for candidate moments, manage templates/brand settings, and edit a selected segment.

## Run locally

```bash
npm install
npm run dev
```

Open http://localhost:3000.

## Current implementation status

- YouTube metadata lookup: implemented via the YouTube oEmbed endpoint.
- Local video upload and browser preview: implemented.
- Automatic local transcription and transcript-based clip candidates: wired to the FastAPI `/analyze` endpoint using faster-whisper.
- FFmpeg MP4 export: wired to the FastAPI `/export` endpoint; downloads the rendered file in the browser.
- Dashboard navigation, mode selection, templates, brand kit, settings, and editor controls: implemented as client-side UI.
- YouTube URLs provide metadata/preview only. For transcription and export, upload a local source video that you own or are authorized to process.
- Visual scene understanding, face tracking, burned-in styled captions, cloud storage, authentication, credits, and publishing are not implemented.

For production export, add an authorized media-ingest service, transcription/LLM + vision pipeline, background job queue, and FFmpeg renderer that returns a downloadable MP4 URL.


## Local AI backend (Windows)

See [backend/README.md](backend/README.md). Run `backend/start-windows.bat` to start the FastAPI service on http://127.0.0.1:8000. The frontend checks `/health`, sends local uploads to `/media/metadata`, invokes `/analyze` for transcription and candidate clips, and calls `/export` to download an MP4.

## Frontend/backend integration

Run the backend in one terminal using `backend/start-windows.bat`, then run the frontend in another terminal:

```bash
npm install
npm run dev
```

Open http://localhost:3000. The status indicator in the header reports whether the local backend is reachable. The API base URL defaults to `http://127.0.0.1:8000`; override it with `NEXT_PUBLIC_CLIPFORGE_API` if needed.

Workflow: upload a local video → Run AI Scan → choose a suggested clip → adjust start/end and aspect ratio in Editor → Export clip. Whisper model download happens on first analysis. CUDA/cuBLAS/cuDNN compatibility must be installed on the target Windows PC and verified there.
