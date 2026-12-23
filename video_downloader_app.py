#!/usr/bin/env python3
"""
Web interface for downloading videos from social media sites (via yt-dlp).

Setup:
    pip install -U flask yt-dlp
    pip install -r requirements.txt   (includes ffmpeg and Deno)

Run:
    python video_downloader_app.py          # this computer only
    python video_downloader_app.py --lan    # also phones etc. on your network
Then open http://127.0.0.1:5000, paste a link and press Download.

Only download content you own, that is freely licensed, or that you have
permission to save. Respect each site's terms of service.
"""
import argparse
import ipaddress
import os
import subprocess
import sys
import threading
import uuid
import webbrowser
from pathlib import Path
from urllib.parse import urlparse

from flask import Flask, jsonify, render_template_string, request, send_file

try:
    import yt_dlp
except ImportError:
    raise SystemExit("yt-dlp is not installed. Run:  pip install -r requirements.txt")

from video_downloader import find_ffmpeg

DOWNLOAD_DIR = Path("downloads").resolve()
DOWNLOAD_DIR.mkdir(exist_ok=True)

app = Flask(__name__)
jobs = {}  # job_id -> dict(status, percent, title, file, error)
LAN_MODE = False


def is_local():
    return request.remote_addr in ("127.0.0.1", "::1")


@app.before_request
def block_other_sites():
    """Stop other websites from driving this server through your browser."""
    host = urlparse(f"//{request.host}").hostname or ""
    if host != "localhost":
        # Only plain IP addresses are accepted, which blocks DNS rebinding.
        try:
            ip = ipaddress.ip_address(host)
        except ValueError:
            return "Forbidden", 403
        if not (ip.is_loopback or LAN_MODE):
            return "Forbidden", 403
    origin = request.headers.get("Origin")
    if request.method == "POST" and origin and origin != request.host_url.rstrip("/"):
        return "Forbidden", 403

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Video Downloader</title>
<style>
  :root { --bg:#0f1115; --card:#181b22; --text:#e8eaf0; --muted:#8b92a5; --accent:#4f8cff; --ok:#3ecf8e; --err:#ff6b6b; }
  * { box-sizing: border-box; }
  body { margin:0; min-height:100vh; display:flex; align-items:center; justify-content:center;
         background:var(--bg); color:var(--text); font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; padding:16px; }
  .card { position:relative; width:100%; max-width:560px; background:var(--card); border-radius:16px; padding:28px; box-shadow:0 10px 40px rgba(0,0,0,.4); }
  #close { position:absolute; top:12px; right:12px; width:34px; height:34px; margin:0; padding:0; border-radius:50%;
           background:transparent; color:var(--muted); font-size:1.4rem; line-height:1; }
  #close:hover { background:#ff6b6b; color:#fff; }
  #bye { display:none; text-align:center; color:var(--muted); }
  h1 { margin:0 0 4px; font-size:1.4rem; }
  p.sub { margin:0 0 20px; color:var(--muted); font-size:.9rem; }
  input[type=text], select { width:100%; padding:12px 14px; border-radius:10px; border:1px solid #2a2f3a;
         background:#10131a; color:var(--text); font-size:1rem; }
  .row { display:flex; gap:10px; margin-top:10px; }
  .row > * { flex:1; }
  button { width:100%; margin-top:14px; padding:13px; border:0; border-radius:10px; background:var(--accent);
           color:#fff; font-size:1rem; font-weight:600; cursor:pointer; }
  button:disabled { opacity:.5; cursor:wait; }
  .job { margin-top:16px; padding:12px 14px; background:#10131a; border-radius:10px; font-size:.9rem; }
  .title { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
  .bar { height:6px; background:#2a2f3a; border-radius:3px; margin-top:8px; overflow:hidden; }
  .bar > div { height:100%; width:0; background:var(--accent); transition:width .3s; }
  .ok { color:var(--ok); } .err { color:var(--err); }
  a.dl { display:inline-block; margin-top:8px; color:var(--ok); font-weight:600; }
  .note { margin-top:18px; color:var(--muted); font-size:.75rem; }
</style>
</head>
<body>
<div class="card" id="bye"><h1>Closed</h1><p class="sub">The downloader has stopped. You can close this tab.</p></div>
<div class="card" id="main">
  <button type="button" id="close" title="Close" aria-label="Close">&times;</button>
  <h1>Video Downloader</h1>
  <p class="sub">Paste a link from YouTube, TikTok, Instagram, Facebook, X, Reddit, Vimeo and more.</p>
  <form id="f">
    <input type="text" id="url" placeholder="https://..." required autofocus>
    <div class="row">
      <input type="text" id="folder" placeholder="Save to folder (blank = 'downloads')" style="flex:3">
      <button type="button" id="browse" style="flex:1;margin-top:0;background:#2a2f3a">Browse…</button>
    </div>
    <div class="row">
      <select id="kind">
        <option value="video">Video (MP4)</option>
        <option value="audio">Audio only (MP3)</option>
      </select>
      <select id="quality">
        <option value="">Best quality</option>
        <option value="1080">Up to 1080p</option>
        <option value="720">Up to 720p</option>
        <option value="480">Up to 480p</option>
        <option value="360">Up to 360p</option>
      </select>
    </div>
    <button id="go" type="submit">Download</button>
  </form>
  <div id="jobs"></div>
  <p class="note">Only download content you own or have permission to save.</p>
</div>
<script>
const f = document.getElementById('f'), jobsEl = document.getElementById('jobs'), go = document.getElementById('go');
const kind = document.getElementById('kind'), quality = document.getElementById('quality');
kind.onchange = () => quality.disabled = kind.value === 'audio';
const folder = document.getElementById('folder');
try { folder.value = localStorage.getItem('saveFolder') || ''; } catch (e) {}

document.getElementById('close').onclick = async () => {
  const busy = [...document.querySelectorAll('.job .state')].some(s => /Downloading|Processing|Starting/.test(s.textContent));
  if (busy && !confirm('A download is still running. Close and stop it?')) return;
  try { await fetch('/api/shutdown', {method: 'POST'}); } catch (e) {}
  window.close();  // works only if the browser allows it; otherwise show a message
  document.getElementById('main').style.display = 'none';
  document.getElementById('bye').style.display = 'block';
};

document.getElementById('browse').onclick = async () => {
  const r = await fetch('/api/browse', {method: 'POST'});
  const d = await r.json();
  if (d.folder) folder.value = d.folder;
  else if (d.error) alert(d.error);
};

f.addEventListener('submit', async e => {
  e.preventDefault();
  go.disabled = true;
  try { localStorage.setItem('saveFolder', folder.value.trim()); } catch (e) {}
  try {
    const r = await fetch('/api/download', {method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({url: document.getElementById('url').value.trim(), kind: kind.value,
                            quality: quality.value, folder: folder.value.trim()})});
    const d = await r.json();
    if (!r.ok) { alert(d.error || 'Something went wrong'); return; }
    addJob(d.id, document.getElementById('url').value.trim());
    document.getElementById('url').value = '';
  } finally { go.disabled = false; }
});

function addJob(id, url) {
  const el = document.createElement('div');
  el.className = 'job';
  el.innerHTML = '<div class="title"></div><div class="state">Starting…</div><div class="bar"><div></div></div>';
  el.querySelector('.title').textContent = url;
  jobsEl.prepend(el);
  const t = setInterval(async () => {
    const j = await (await fetch('/api/status/' + id)).json();
    if (j.title) el.querySelector('.title').textContent = j.title;
    el.querySelector('.bar > div').style.width = (j.percent || 0) + '%';
    const s = el.querySelector('.state');
    if (j.status === 'downloading') s.textContent = 'Downloading… ' + Math.round(j.percent || 0) + '%';
    else if (j.status === 'processing') s.textContent = 'Processing…';
    else if (j.status === 'done') {
      clearInterval(t); s.innerHTML = '<span class="ok">Done.</span> Saved to <span class="p"></span><br><a class="dl" href="/api/file/' + id + '">Download copy</a>';
      s.querySelector('.p').textContent = j.file || '';
      el.querySelector('.bar > div').style.width = '100%';
    } else if (j.status === 'error') {
      clearInterval(t); s.innerHTML = '<span class="err"></span>'; s.firstChild.textContent = j.error || 'Failed';
    }
  }, 1000);
}
</script>
</body>
</html>"""


def run_job(job_id, url, kind, quality, job_dir):
    job = jobs[job_id]

    def hook(d):
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            if total:
                job["percent"] = d["downloaded_bytes"] / total * 100
            job["status"] = "downloading"
        elif d["status"] == "finished":
            job["status"] = "processing"

    opts = {
        "outtmpl": str(job_dir / "%(title).80B [%(id)s].%(ext)s"),
        "noplaylist": True,
        "progress_hooks": [hook],
        "retries": 5,
        "fragment_retries": 5,
        "windowsfilenames": True,
        "quiet": True,
        "no_warnings": True,
    }
    if kind == "audio":
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}]
    else:
        h = f"[height<={quality}]" if quality else ""
        opts["format"] = f"bestvideo{h}+bestaudio/best{h}/best"
        opts["merge_output_format"] = "mp4"

    ffmpeg = find_ffmpeg()
    if ffmpeg:
        opts["ffmpeg_location"] = ffmpeg

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
            job["title"] = info.get("title", url)
            path = info["requested_downloads"][0]["filepath"]
        job["file"] = path
        job["status"] = "done"
        job["percent"] = 100
    except Exception as exc:  # report any failure to the UI
        job["status"] = "error"
        job["error"] = str(exc).replace("ERROR: ", "")[:300]


@app.get("/")
def index():
    return render_template_string(PAGE)


@app.post("/api/download")
def api_download():
    data = request.get_json(silent=True) or {}
    url = (data.get("url") or "").strip()
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return jsonify(error="Please enter a valid http(s) link."), 400
    kind = "audio" if data.get("kind") == "audio" else "video"
    q = data.get("quality") or ""
    quality = q if q.isdigit() else ""

    folder = (data.get("folder") or "").strip().strip('"')
    if not is_local():
        folder = ""  # other devices may not choose where files land on this computer
    job_dir = Path(folder).expanduser() if folder else DOWNLOAD_DIR
    try:
        job_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return jsonify(error=f"Can't use that folder: {exc}"), 400

    job_id = uuid.uuid4().hex[:12]
    jobs[job_id] = {"status": "queued", "percent": 0, "title": "", "file": None, "error": None}
    threading.Thread(target=run_job, args=(job_id, url, kind, quality, job_dir), daemon=True).start()
    return jsonify(id=job_id)


@app.post("/api/shutdown")
def api_shutdown():
    """Stop the app when the X is pressed. Only honoured from this computer."""
    if not is_local():
        return jsonify(error="Only the computer running the app can close it."), 403
    threading.Timer(0.5, lambda: os._exit(0)).start()
    return jsonify(ok=True)


@app.post("/api/browse")
def api_browse():
    """Open a native folder-picker on the machine running the app (local use)."""
    if not is_local():
        return jsonify(error="Folders can only be picked on the computer running the app."), 403
    code = (
        "import tkinter as tk\n"
        "from tkinter import filedialog\n"
        "r = tk.Tk(); r.withdraw(); r.attributes('-topmost', True)\n"
        "print(filedialog.askdirectory(title='Choose where to save'))\n"
    )
    try:
        out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300)
    except Exception:
        return jsonify(error="Folder window isn't available. Type the folder path instead."), 500
    if out.returncode != 0:
        return jsonify(error="Folder window isn't available. Type the folder path instead."), 500
    return jsonify(folder=out.stdout.strip())


@app.get("/api/status/<job_id>")
def api_status(job_id):
    job = jobs.get(job_id)
    if not job:
        return jsonify(status="error", error="Unknown job"), 404
    return jsonify({k: job[k] for k in ("status", "percent", "title", "error", "file")})


@app.get("/api/file/<job_id>")
def api_file(job_id):
    job = jobs.get(job_id)
    if not job or job["status"] != "done" or not job["file"]:
        return "Not ready", 404
    return send_file(job["file"], as_attachment=True)


def main():
    global LAN_MODE
    p = argparse.ArgumentParser(description="Video Downloader web page.")
    p.add_argument("--lan", action="store_true",
                   help="Allow other devices on your network (no password!)")
    p.add_argument("--port", type=int, default=5000)
    p.add_argument("--no-browser", action="store_true", help="Don't open the browser")
    args = p.parse_args()
    LAN_MODE = args.lan

    url = f"http://127.0.0.1:{args.port}"
    print(f"Video Downloader running at {url}")
    if args.lan:
        print(f"Other devices: http://<this computer's IP address>:{args.port}")
    if not args.no_browser:
        threading.Timer(1.0, webbrowser.open, args=(url,)).start()
    app.run(host="0.0.0.0" if args.lan else "127.0.0.1", port=args.port, threaded=True)


if __name__ == "__main__":
    main()
