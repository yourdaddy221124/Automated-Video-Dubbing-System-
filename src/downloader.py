import os
import logging
from pathlib import Path
from typing import Dict, Any, Callable, Optional
from src.utils import get_ffmpeg_path, run_command

logger = logging.getLogger("DubbingSystem.Downloader")


class VideoDownloader:
    """Handles downloading YouTube videos and extracting 16kHz mono WAV audio tracks."""

    def __init__(self, output_dir: str = "temp"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.ffmpeg_path = get_ffmpeg_path()

    def download(self, url_or_path: str, progress_callback: Optional[Callable[[str], None]] = None) -> Dict[str, Any]:
        """
        Downloads YouTube video or handles local input video file.
        Returns dictionary containing video_path, audio_path, title, and duration.
        """
        if os.path.exists(url_or_path):
            if progress_callback:
                progress_callback("Using local input video file...")
            return self._process_local_file(url_or_path, progress_callback)

        if progress_callback:
            progress_callback(f"Fetching video info from URL: {url_or_path}...")

        import yt_dlp

        # Configure yt-dlp download options
        ydl_opts = {
            'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
            'outtmpl': str(self.output_dir / '%(id)s_original.%(ext)s'),
            'merge_output_format': 'mp4',
            'ffmpeg_location': self.ffmpeg_path,
            'quiet': True,
            'no_warnings': True,
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url_or_path, download=True)
            video_id = info.get('id', 'input_video')
            title = info.get('title', 'Unknown Title')
            duration = info.get('duration', 0.0)

            # Locate downloaded video file
            downloaded_video = ydl.prepare_filename(info)
            if not os.path.exists(downloaded_video):
                # Try finding MP4 matching id
                candidates = list(self.output_dir.glob(f"{video_id}_original.*"))
                if candidates:
                    downloaded_video = str(candidates[0])
                else:
                    raise FileNotFoundError(f"Could not locate downloaded video for ID {video_id}")

        if progress_callback:
            progress_callback("Extracting 16kHz mono WAV audio track...")

        audio_path = str(self.output_dir / f"{video_id}_extracted_audio.wav")
        self._extract_audio(downloaded_video, audio_path)

        return {
            "video_path": downloaded_video,
            "audio_path": audio_path,
            "title": title,
            "duration": duration,
            "video_id": video_id
        }

    def _process_local_file(self, file_path: str, progress_callback: Optional[Callable[[str], None]] = None) -> Dict[str, Any]:
        path = Path(file_path)
        video_id = path.stem
        audio_path = str(self.output_dir / f"{video_id}_extracted_audio.wav")
        
        if progress_callback:
            progress_callback("Extracting 16kHz mono WAV audio track from local file...")

        self._extract_audio(str(path), audio_path)
        return {
            "video_path": str(path),
            "audio_path": audio_path,
            "title": path.stem,
            "duration": 0.0,
            "video_id": video_id
        }

    def _extract_audio(self, video_path: str, audio_path: str):
        """Extracts mono 16kHz WAV audio using FFmpeg."""
        cmd = [
            self.ffmpeg_path, "-y",
            "-i", video_path,
            "-vn",
            "-acodec", "pcm_s16le",
            "-ar", "16000",
            "-ac", "1",
            audio_path
        ]
        run_command(cmd, check=True)
        logger.info(f"Extracted audio to {audio_path}")
