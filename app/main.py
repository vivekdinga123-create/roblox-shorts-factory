import json
import os
import re
import sqlite3
import subprocess
import threading
import uuid
import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

APP_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("DATA_DIR", "/data" if Path("/data").exists() else str(APP_DIR / "data")))
OUT = DATA_DIR / "outputs"
OUT.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "jobs.sqlite3"
BLENDER = os.getenv("BLENDER_BIN", "/opt/blender/blender")
SCRIPT = APP_DIR / "blender" / "make_short.py"
LOCK = threading.Lock()
app = FastAPI(title="Roblox Shorts Factory", version="0.3.0")


def db():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                job_id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                progress INTEGER NOT NULL DEFAULT 0,
                error TEXT,
                file TEXT,
                request_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            UPDATE jobs
            SET status='failed',
                error='Worker restarted during render. Please submit this job again.',
                updated_at=CURRENT_TIMESTAMP
            WHERE status IN ('queued', 'rendering')
        """)


init_db()


class RenderRequest(BaseModel):
    title: str = Field(default="Roblox Story", max_length=80)
    story: str = Field(default="A brave blocky hero saves the day.", max_length=1200)
    duration_seconds: int = Field(default=15, ge=5, le=30)
    width: int = Field(default=720, ge=360, le=1080)
    height: int = Field(default=1280, ge=640, le=1920)
    fps: int = Field(default=24, ge=12, le=30)
    voice: str = Field(default="en-US-GuyNeural", max_length=64)


def update_job(job_id, **fields):
    allowed = {"status", "progress", "error", "file"}
    fields = {key: value for key, value in fields.items() if key in allowed}
    if not fields:
        return
    assignments = ", ".join(f"{key}=?" for key in fields)
    values = list(fields.values()) + [job_id]
    with db() as conn:
        conn.execute(
            f"UPDATE jobs SET {assignments}, updated_at=CURRENT_TIMESTAMP WHERE job_id=?",
            values,
        )


def job_record(job_id):
    with db() as conn:
        row = conn.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
    if row is None:
        return None
    item = dict(row)
    item.pop("request_json", None)
    return item


def timestamp(seconds):
    ms = max(0, int(seconds * 1000))
    hours, ms = divmod(ms, 3_600_000)
    minutes, ms = divmod(ms, 60_000)
    secs, ms = divmod(ms, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{ms:03}"


def make_subtitles(text, duration, path):
    # Bold one-word captions follow the punchy subtitle treatment in the reference.
    words = text.split() or [""]
    weights = [max(2, len(re.sub(r"[^A-Za-z0-9']", "", word))) for word in words]
    total = sum(weights)
    cursor = 0.0
    entries = []
    for index, (word, weight) in enumerate(zip(words, weights), 1):
        end = duration if index == len(words) else cursor + duration * weight / total
        entries.append(f"{index}\n{timestamp(cursor)} --> {timestamp(end)}\n{word}\n")
        cursor = end
    path.write_text("\n".join(entries), encoding="utf-8")


def probe_duration(path):
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True, timeout=30,
    )
    return max(0.5, float(result.stdout.strip()))


def render_job(job_id, req):
    safe = re.sub(r"[^a-zA-Z0-9_-]+", "-", req.title).strip("-")[:40] or "roblox-short"
    out = OUT / f"{safe}-{job_id}.mp4"
    silent = OUT / f"{job_id}-silent.mp4"
    audio = OUT / f"{job_id}-voice.mp3"
    captions = OUT / f"{job_id}.srt"
    payload = OUT / f"{job_id}.txt"
    payload.write_text(req.story, encoding="utf-8")
    update_job(job_id, status="rendering", progress=1, error=None)
    try:
        # Generate expressive neural narration before rendering the scene.
        tts_cmd = [
            sys.executable, "-m", "edge_tts", "--voice", req.voice,
            "--rate=+8%", "--text", req.story, "--write-media", str(audio),
        ]
        subprocess.run(tts_cmd, capture_output=True, text=True, check=True, timeout=180)
        voice_duration = min(probe_duration(audio), float(req.duration_seconds))
        make_subtitles(req.story, voice_duration, captions)

        cmd = [
            BLENDER, "-b", "-t", str(max(1, os.cpu_count() or 2)), "--python", str(SCRIPT), "--",
            "--output", str(silent), "--story-file", str(payload), "--title", req.title,
            "--duration", str(req.duration_seconds), "--width", str(req.width),
            "--height", str(req.height), "--fps", str(req.fps),
        ]
        p = subprocess.run(
            cmd, capture_output=True, text=True,
            timeout=int(os.getenv("RENDER_TIMEOUT", "1800")),
        )
        if p.returncode != 0 or not silent.is_file():
            raise RuntimeError((p.stderr or p.stdout)[-5000:] or "Blender render failed")
        update_job(job_id, progress=80)

        subtitle_filter = (
            f"subtitles=filename='{captions}':"
            "force_style='FontName=DejaVu Sans,FontSize=30,"
            "PrimaryColour=&H00FFFFFF,OutlineColour=&H00101010,"
            "BorderStyle=1,Outline=4,Shadow=1,Bold=1,Alignment=2,MarginV=160'"
        )
        mux_cmd = [
            "ffmpeg", "-y", "-i", str(silent), "-i", str(audio),
            "-vf", subtitle_filter, "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
            "-c:a", "aac", "-b:a", "128k", "-af", "apad",
            "-t", str(req.duration_seconds), "-movflags", "+faststart", str(out),
        ]
        mux = subprocess.run(mux_cmd, capture_output=True, text=True, timeout=300)
        if mux.returncode != 0 or not out.is_file():
            raise RuntimeError((mux.stderr or mux.stdout)[-5000:] or "Audio/subtitle mux failed")
        update_job(job_id, status="completed", progress=100, file=out.name, error=None)
    except Exception as e:
        update_job(job_id, status="failed", error=str(e)[-5000:])
    finally:
        for temp in (payload, silent, audio, captions):
            temp.unlink(missing_ok=True)


@app.on_event("startup")
def startup():
    init_db()


@app.get("/health")
def health():
    try:
        p = subprocess.run([BLENDER, "--version"], capture_output=True, text=True, timeout=20)
        version = (p.stdout.splitlines() or ["unknown"])[0]
        ok = p.returncode == 0
    except Exception as e:
        version, ok = str(e), False
    try:
        with db() as conn:
            conn.execute("SELECT 1")
        storage_ok = True
    except Exception:
        storage_ok = False
    return {"ok": ok and storage_ok, "blender": version, "persistent_storage": storage_ok,
            "narration": "Edge TTS", "subtitles": "burned-in"}


@app.post("/jobs", status_code=202)
def create_job(req: RenderRequest):
    job_id = uuid.uuid4().hex[:12]
    with db() as conn:
        conn.execute(
            "INSERT INTO jobs (job_id, status, progress, request_json) VALUES (?, 'queued', 0, ?)",
            (job_id, req.model_dump_json()),
        )
    threading.Thread(target=render_job, args=(job_id, req), daemon=True).start()
    return {"job_id": job_id, "status": "queued", "status_url": f"/jobs/{job_id}"}


@app.get("/jobs/{job_id}")
def get_job(job_id: str):
    item = job_record(job_id)
    if item is None:
        raise HTTPException(404, "Job not found")
    if item.get("file"):
        item["download_url"] = f"/files/{item['file']}"
    return {"job_id": job_id, **item}


@app.get("/files/{filename}")
def get_file(filename: str):
    path = (OUT / filename).resolve()
    if path.parent != OUT.resolve() or not path.is_file():
        raise HTTPException(404, "File not found")
    return FileResponse(path, media_type="video/mp4", filename=path.name)


@app.get("/")
def home():
    return {
        "app": "Roblox Shorts Factory",
        "status": "online",
        "health": "/health",
        "create_job": "/jobs",
        "api_docs": "/docs",
        "features": ["Blender animation", "neural male narration", "burned-in subtitles"],
        "storage": "persistent SQLite job database and output directory",
    }


@app.get("/demo", status_code=202)
def create_demo():
    req = RenderRequest(
        title="The Noob Who Became a Legend",
        story=(
            "A clueless blocky noob enters the arena. Everyone laughs at his tiny "
            "wooden sword. Then a giant boss appears. The noob trips, accidentally "
            "dodges the attack, and bonks the boss with his sword. The whole server "
            "goes silent. The noob says: I meant to do that."
        ),
        duration_seconds=8,
        width=360,
        height=640,
        fps=12,
    )
    return create_job(req)
