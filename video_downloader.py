#!/usr/bin/env python3
"""
Video downloader for most social media sites (YouTube, TikTok, Instagram,
Facebook, X/Twitter, Reddit, Vimeo, Twitch clips, and 1000+ more) via yt-dlp.

Setup:
    pip install -r requirements.txt   (includes ffmpeg and Deno)

Usage:
    python video_downloader.py URL [URL ...]
    python video_downloader.py URL --audio                 # MP3 only
    python video_downloader.py URL --quality 720           # cap at 720p
    python video_downloader.py URL -o ~/Videos             # output folder
    python video_downloader.py URL --playlist              # whole playlist/profile
    python video_downloader.py -f urls.txt                 # URLs from a file
    python video_downloader.py URL --cookies-from-browser chrome   # login-only content

Only download content you own, that is in the public domain / freely licensed,
or that you otherwise have permission to save. Respect each site's terms.
"""
import argparse
import shutil
import sys
from pathlib import Path

try:
    import yt_dlp
except ImportError:
    sys.exit("yt-dlp is not installed. Run:  pip install -r requirements.txt")


def find_ffmpeg():
    """Use the system ffmpeg if there is one, else the copy installed by pip."""
    path = shutil.which("ffmpeg")
    if path:
        return path
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except (ImportError, RuntimeError):
        return None


def ask_location(default="downloads"):
    """Ask where to save. Type a folder path, type 'browse' for a folder
    window, or press Enter for the default."""
    while True:
        answer = input(f"Save location (Enter = '{default}', 'browse' = pick a folder): ").strip().strip('"')
        if answer.lower() == "browse":
            try:
                import tkinter as tk
                from tkinter import filedialog
                root = tk.Tk()
                root.withdraw()
                root.attributes("-topmost", True)
                chosen = filedialog.askdirectory(title="Choose where to save")
                root.destroy()
            except Exception:
                print("Folder window isn't available here; please type the path.")
                continue
            if not chosen:
                continue
            answer = chosen
        folder = Path(answer or default).expanduser()
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            print(f"Can't use that folder ({exc}). Try again.")
            continue
        return str(folder)


def build_options(args):
    out_dir = Path(args.output).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)

    opts = {
        "outtmpl": str(out_dir / "%(extractor)s" / "%(title).80B [%(id)s].%(ext)s"),
        "noplaylist": not args.playlist,
        "ignoreerrors": True,      # keep going if one URL fails
        "retries": 5,
        "fragment_retries": 5,
        "restrictfilenames": False,
        "windowsfilenames": True,
        "quiet": False,
        "no_warnings": False,
    }

    if args.audio:
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }]
    else:
        height = f"[height<={args.quality}]" if args.quality else ""
        opts["format"] = f"bestvideo{height}+bestaudio/best{height}/best"
        opts["merge_output_format"] = "mp4"

    ffmpeg = find_ffmpeg()
    if ffmpeg:
        opts["ffmpeg_location"] = ffmpeg
    if args.cookies_from_browser:
        opts["cookiesfrombrowser"] = (args.cookies_from_browser,)
    if args.cookies:
        opts["cookiefile"] = args.cookies
    if args.proxy:
        opts["proxy"] = args.proxy

    return opts


def main():
    p = argparse.ArgumentParser(description="Download videos from social media sites.")
    p.add_argument("urls", nargs="*", help="One or more video URLs")
    p.add_argument("-f", "--file", help="Text file with one URL per line")
    p.add_argument("-o", "--output", default=None,
                   help="Output folder (if omitted, you will be asked before downloading)")
    p.add_argument("-a", "--audio", action="store_true", help="Extract audio as MP3")
    p.add_argument("-q", "--quality", type=int, metavar="HEIGHT",
                   help="Max video height, e.g. 480, 720, 1080")
    p.add_argument("--playlist", action="store_true", help="Download full playlist/profile if URL is one")
    p.add_argument("--cookies-from-browser", metavar="BROWSER",
                   help="Use cookies from chrome/firefox/edge/brave/safari (for private or age-gated posts you can access)")
    p.add_argument("--cookies", metavar="FILE", help="Netscape-format cookies.txt")
    p.add_argument("--proxy", help="Proxy URL, e.g. socks5://127.0.0.1:1080")
    args = p.parse_args()

    urls = list(args.urls)
    if args.file:
        lines = Path(args.file).read_text().splitlines()
        urls += [l.strip() for l in lines if l.strip() and not l.startswith("#")]
    if not urls:
        p.error("Provide at least one URL (or -f urls.txt).")

    if args.output is None:
        args.output = ask_location()
    print(f"Saving to: {Path(args.output).expanduser().resolve()}")

    with yt_dlp.YoutubeDL(build_options(args)) as ydl:
        code = ydl.download(urls)
    sys.exit(1 if code else 0)


if __name__ == "__main__":
    main()
