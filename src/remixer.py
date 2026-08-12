import os
import logging
from pathlib import Path
from typing import Optional, Callable
from src.utils import get_ffmpeg_path, run_command

logger = logging.getLogger("DubbingSystem.Remixer")


class VideoRemixer:
    """Muxes dubbed audio track back into original video stream without visual re-encoding."""

    def __init__(self):
        self.ffmpeg_path = get_ffmpeg_path()

    def remix_video(
        self,
        original_video_path: str,
        dubbed_audio_path: str,
        output_video_path: str,
        srt_subtitles_path: Optional[str] = None,
        progress_callback: Optional[Callable[[str], None]] = None
    ) -> str:
        """
        Replaces audio track in original video with dubbed audio track using FFmpeg stream copy.
        Optionally embeds SRT subtitle track.
        """
        if progress_callback:
            progress_callback("Remuxing dubbed audio track into video container (zero visual re-encoding)...")

        cmd = [
            self.ffmpeg_path, "-y",
            "-i", original_video_path,
            "-i", dubbed_audio_path
        ]

        has_subtitles = srt_subtitles_path and os.path.exists(srt_subtitles_path)
        if has_subtitles:
            cmd.extend(["-i", srt_subtitles_path])

        # Add mapping and codec specifications after all input streams
        cmd.extend([
            "-map", "0:v:0",  # Take video stream from original
            "-map", "1:a:0",  # Take audio stream from dubbed WAV
            "-c:v", "copy",   # Fast stream copy for video
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest"
        ])

        if has_subtitles:
            cmd.extend([
                "-map", "2:s:0?",
                "-c:s", "mov_text",
                "-metadata:s:s:0", "language=eng"
            ])

        cmd.append(output_video_path)

        run_command(cmd, check=True)
        logger.info(f"Successfully generated dubbed video at: {output_video_path}")
        return output_video_path
