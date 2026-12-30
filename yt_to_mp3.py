"""
Download the audio of a YouTube video as an MP3.

Setup (one time):
    pip install yt-dlp
    # ffmpeg is required for the MP3 conversion:
    #   Windows: winget install ffmpeg
    #   macOS:   brew install ffmpeg
    #   Linux:   sudo apt install ffmpeg

Usage:
    python yt_to_mp3.py                  (asks you to paste the URL)
    python yt_to_mp3.py "https://www.youtube.com/watch?v=VIDEO_ID"
    python yt_to_mp3.py URL -o my_music
"""
import argparse

from yt_dlp import YoutubeDL


def download_mp3(url: str, out_dir: str = "downloads", quality: str = "192") -> None:
    options = {
        "format": "bestaudio/best",
        "outtmpl": f"{out_dir}/%(title)s.%(ext)s",
        "noplaylist": True,  # remove this line to download whole playlists
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": quality,  # kbps
            }
        ],
    }
    with YoutubeDL(options) as ydl:
        ydl.download([url])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="YouTube to MP3 downloader")
    parser.add_argument("url", nargs="?", help="YouTube video URL (asked if omitted)")
    parser.add_argument("-o", "--out", default="downloads", help="output folder")
    parser.add_argument("-q", "--quality", default="192", help="MP3 bitrate in kbps")
    args = parser.parse_args()

    url = args.url or input("Paste the YouTube URL: ").strip()
    if not url:
        parser.error("no URL given")

    download_mp3(url, args.out, args.quality)
    print(f"Done. Saved in: {args.out}")
