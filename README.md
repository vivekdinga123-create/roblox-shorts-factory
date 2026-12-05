# Roblox Shorts Factory — Cloud Blender Worker

A Railway-ready CPU rendering worker. Blender is downloaded into the container image during build; no desktop computer or local Blender installation is required.

## API
- `GET /health` — confirms the worker and Blender binary are available.
- `POST /jobs` — accepts `{ "title": "...", "story": "...", "duration_seconds": 15 }` and returns a job ID.
- `GET /jobs/{job_id}` — returns job status and a download path when complete.
- `GET /files/{filename}` — serves the rendered MP4.

## Railway deployment
1. Create a Railway service from this GitHub repository; Railway detects the `Dockerfile`.
2. Set a public domain and healthcheck path `/health`.
3. Start with at least 4 GB RAM and 2 vCPU; rendering performance depends on CPU allocation.
4. Check `/health`; it should return `ok: true` and a Blender version.

## Current limitations
This is a render-worker foundation, not the complete Shorts Factory dashboard. The demo scene uses a block avatar and simple looping motion. Story-aware multi-scene acting, AI narration, lip-sync, subtitles, music and persistent job storage are follow-on integrations. Jobs and outputs currently use in-memory state and the container filesystem; attach durable storage before production use. CPU rendering only; no GPU assumed.
