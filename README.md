# Music

Two small Python tools that save the audio of a YouTube video as an MP3.

- `yt_to_mp3.py`: command-line version. Takes a video URL (or asks you to paste one), downloads the best available audio and converts it to MP3 in the `downloads` folder. Only the single video is downloaded, not the whole playlist.
- `mymp3.py`: desktop window version. Paste a URL, pick a folder and quality, click **Convert to MP3**. Saves to `urmusic` on your Desktop by default. Windows only.

## Setup

```
pip install yt-dlp
winget install ffmpeg
```

On macOS use `brew install ffmpeg`, on Linux `sudo apt install ffmpeg`.

## Usage

```
python mymp3.py
python yt_to_mp3.py "https://www.youtube.com/watch?v=VIDEO_ID"
python yt_to_mp3.py URL -o my_music -q 320
```

`-o` sets the output folder (default `downloads`) and `-q` the bitrate in kbps (default 192).

Only download audio you have the right to copy.
