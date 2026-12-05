import os, re, uuid, subprocess, threading
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

APP_DIR = Path(__file__).resolve().parent.parent
OUT = Path(os.getenv('OUTPUT_DIR', str(APP_DIR / 'outputs')))
OUT.mkdir(parents=True, exist_ok=True)
BLENDER = os.getenv('BLENDER_BIN', '/opt/blender/blender')
SCRIPT = APP_DIR / 'blender' / 'make_short.py'
JOBS = {}
LOCK = threading.Lock()
app = FastAPI(title='Roblox Shorts Blender Worker', version='0.1.0')

class RenderRequest(BaseModel):
    title: str = Field(default='Roblox Story', max_length=80)
    story: str = Field(default='A brave blocky hero saves the day.', max_length=1200)
    duration_seconds: int = Field(default=15, ge=5, le=30)
    width: int = Field(default=720, ge=360, le=1080)
    height: int = Field(default=1280, ge=640, le=1920)
    fps: int = Field(default=24, ge=12, le=30)

@app.get('/health')
def health():
    try:
        p = subprocess.run([BLENDER, '--version'], capture_output=True, text=True, timeout=20)
        version = (p.stdout.splitlines() or ['unknown'])[0]
        ok = p.returncode == 0
    except Exception as e:
        version, ok = str(e), False
    return {'ok': ok, 'blender': version}

@app.post('/jobs', status_code=202)
def create_job(req: RenderRequest):
    job_id = uuid.uuid4().hex[:12]
    with LOCK: JOBS[job_id] = {'status': 'queued', 'progress': 0, 'error': None, 'file': None}
    threading.Thread(target=render_job, args=(job_id, req), daemon=True).start()
    return {'job_id': job_id, 'status': 'queued'}

def render_job(job_id, req):
    safe = re.sub(r'[^a-zA-Z0-9_-]+', '-', req.title).strip('-')[:40] or 'roblox-short'
    out = OUT / f'{safe}-{job_id}.mp4'
    payload = OUT / f'{job_id}.txt'
    payload.write_text(req.story, encoding='utf-8')
    cmd = [BLENDER, '-b', '-t', str(max(1, os.cpu_count() or 2)), '--python', str(SCRIPT), '--',
           '--output', str(out), '--story-file', str(payload), '--title', req.title,
           '--duration', str(req.duration_seconds), '--width', str(req.width), '--height', str(req.height), '--fps', str(req.fps)]
    with LOCK: JOBS[job_id]['status'] = 'rendering'
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=int(os.getenv('RENDER_TIMEOUT', '1800')))
        if p.returncode != 0 or not out.exists():
            raise RuntimeError((p.stderr or p.stdout)[-5000:] or 'Blender render failed')
        with LOCK: JOBS[job_id].update(status='completed', progress=100, file=out.name)
    except Exception as e:
        with LOCK: JOBS[job_id].update(status='failed', error=str(e)[-5000:])
    finally:
        payload.unlink(missing_ok=True)

@app.get('/jobs/{job_id}')
def get_job(job_id: str):
    with LOCK: item = JOBS.get(job_id)
    if not item: raise HTTPException(404, 'Job not found')
    result = dict(item)
    if result.get('file'): result['download_url'] = f'/files/{result["file"]}'
    return {'job_id': job_id, **result}

@app.get('/files/{filename}')
def get_file(filename: str):
    path = (OUT / filename).resolve()
    if path.parent != OUT.resolve() or not path.is_file(): raise HTTPException(404, 'File not found')
    return FileResponse(path, media_type='video/mp4', filename=path.name)

@app.get('/')
def home():
    return {
        'app': 'Roblox Shorts Factory',
        'status': 'online',
        'health': '/health',
        'create_demo_short': '/demo',
        'api_docs': '/docs'
    }

@app.get('/demo', status_code=202)
def create_demo():
    req = RenderRequest(
        title='The Noob Who Became a Legend',
        story='A clueless blocky noob enters the arena. Everyone laughs at his tiny wooden sword. Then a giant boss appears. The noob trips, accidentally dodges the attack, and bonks the boss with his sword. The whole server goes silent. The noob says: I meant to do that.',
        duration_seconds=8,
        width=360,
        height=640,
        fps=12
    )
    return create_job(req)
