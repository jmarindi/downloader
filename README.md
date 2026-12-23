# Video Downloader

A small web page and command-line tool for saving video or audio from YouTube, TikTok,
Instagram, Facebook, X, Reddit, Vimeo and many other sites, built on
[yt-dlp](https://github.com/yt-dlp/yt-dlp). Only download content you own or have
permission to save, and follow each site's terms.

## Quick start

1. Install [Python](https://www.python.org/downloads/) (a current version). On Windows,
   tick **Add Python to PATH**.
2. On this GitHub page, click **Code > Download ZIP**, then unzip it.
3. Start it:
   - **Windows:** double-click `start.bat`
   - **macOS / Linux:** run `bash start.sh` in the folder

The first run installs everything it needs (including ffmpeg and Deno) into a local
`.venv` folder. Your browser then opens http://127.0.0.1:5000.

## Using the web page

- Paste a link, choose Video (MP4) or Audio (MP3) and a maximum quality, click **Download**.
- Pick the save folder with **Browse...** or type a path (blank = `downloads`).
- The X in the top-right corner stops the app.

## Command line

Run the launcher once, then activate the environment
(`.venv\Scripts\activate` on Windows, `. .venv/bin/activate` elsewhere):

    python video_downloader.py "https://..."              # asks where to save
    python video_downloader.py "https://..." -o Videos    # skips the question
    python video_downloader.py "https://..." --audio      # MP3 only
    python video_downloader.py "https://..." -q 720       # up to 720p
    python video_downloader.py -f urls.txt                # many links from a file
    python video_downloader.py "https://..." --playlist   # whole playlist/profile

## Use it from your phone

Start with `start.bat --lan` or `bash start.sh --lan`, then open
`http://<your computer's IP>:5000` on the phone. There is **no password**, so only do
this on a network you trust. Do not expose it to the internet.

## Troubleshooting

- A site stopped working: restart the launcher, which updates yt-dlp.
- Port 5000 is busy (common on macOS): add `--port 5050`.
- **Browse...** does nothing on Linux: install `python3-tk`, or type the path.
