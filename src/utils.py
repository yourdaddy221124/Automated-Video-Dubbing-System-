import os
import shutil
import subprocess
import logging
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("DubbingSystem.Utils")


def get_ffmpeg_path() -> str:
    """
    Finds system ffmpeg or falls back to imageio_ffmpeg static binary.
    Returns absolute path to ffmpeg executable.
    """
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg

    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.exists(exe):
            return exe
    except Exception as e:
        logger.warning(f"Could not load imageio_ffmpeg fallback: {e}")

    raise RuntimeError(
        "FFmpeg executable not found. Please install FFmpeg on your system "
        "or ensure imageio-ffmpeg is installed."
    )


# Configure pydub to use detected ffmpeg binary
try:
    ffmpeg_exe = get_ffmpeg_path()
    ffmpeg_dir = os.path.dirname(ffmpeg_exe)
    if ffmpeg_dir not in os.environ.get("PATH", ""):
        os.environ["PATH"] = ffmpeg_dir + os.pathsep + os.environ.get("PATH", "")

    from pydub import AudioSegment
    from pydub.utils import get_prober_name
    AudioSegment.converter = ffmpeg_exe
    AudioSegment.ffmpeg = ffmpeg_exe
    AudioSegment.ffprobe = ffmpeg_exe
except Exception:
    pass



def format_srt_timestamp(seconds: float) -> str:
    """Formats float seconds into SRT timestamp string (HH:MM:SS,mmm)."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int(round((seconds - int(seconds)) * 1000))
    if millis >= 1000:
        millis = 999
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def format_vtt_timestamp(seconds: float) -> str:
    """Formats float seconds into WebVTT timestamp string (HH:MM:SS.mmm)."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int(round((seconds - int(seconds)) * 1000))
    if millis >= 1000:
        millis = 999
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"


def save_srt(segments: list, output_filepath: str):
    """Saves segment dictionaries into a standard SRT subtitle file."""
    with open(output_filepath, "w", encoding="utf-8") as f:
        for idx, seg in enumerate(segments, 1):
            start_str = format_srt_timestamp(seg["start"])
            end_str = format_srt_timestamp(seg["end"])
            text = seg.get("text_en", seg.get("text", "")).strip()
            f.write(f"{idx}\n{start_str} --> {end_str}\n{text}\n\n")
    logger.info(f"Saved SRT subtitles to: {output_filepath}")


def run_command(cmd: list, check: bool = True) -> subprocess.CompletedProcess:
    """Executes a subprocess command safely with output logging."""
    logger.debug(f"Running command: {' '.join(cmd)}")
    result = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False
    )
    if check and result.returncode != 0:
        logger.error(f"Command failed with code {result.returncode}:\n{result.stderr}")
        raise subprocess.CalledProcessError(result.returncode, cmd, output=result.stdout, stderr=result.stderr)
    return result
