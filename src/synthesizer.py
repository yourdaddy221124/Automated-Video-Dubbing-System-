import os
import asyncio
import logging
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional, Callable
from concurrent.futures import ThreadPoolExecutor
from pydub import AudioSegment

from src.utils import get_ffmpeg_path, run_command

logger = logging.getLogger("DubbingSystem.Synthesizer")


class SpeechSynthesizer:
    """Handles ultra-fast parallel text-to-speech synthesis via edge-tts and time-alignment to video timestamps."""

    def __init__(self, temp_dir: str = "temp"):
        self.temp_dir = Path(temp_dir)
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        self.ffmpeg_path = get_ffmpeg_path()

    def synthesize_full_track(
        self,
        segments: List[Dict[str, Any]],
        total_duration: float,
        output_wav_path: str,
        progress_callback: Optional[Callable[[str], None]] = None
    ) -> str:
        """
        Synthesizes speech for all segments in parallel at lightning speed,
        adjusts tempo to match target video timestamps, and stitches clips onto timeline.
        """
        if not segments:
            timeline = AudioSegment.silent(duration=int(max(1.0, total_duration) * 1000), frame_rate=24000)
            timeline.export(output_wav_path, format="wav")
            return output_wav_path

        if progress_callback:
            progress_callback(f"Synthesizing {len(segments)} audio segments in parallel (lightning speed)...")

        # 1. Batch Parallel Synthesis via asyncio
        asyncio.run(self._generate_all_segments_parallel(segments))

        if total_duration <= 0 and segments:
            total_duration = segments[-1]["end"] + 1.0

        timeline = AudioSegment.silent(duration=int(total_duration * 1000), frame_rate=24000)

        # 2. Process time-alignment & overlay clips onto timeline
        def process_segment_clip(args):
            idx, seg = args
            text = seg.get("text_en", "").strip()
            if not text:
                return None

            start_ms = int(seg["start"] * 1000)
            target_dur_sec = max(0.5, seg["end"] - seg["start"])

            raw_clip_path = str(self.temp_dir / f"seg_{idx:04d}_raw.mp3")
            raw_wav_path = str(self.temp_dir / f"seg_{idx:04d}_raw.wav")
            stretched_clip_path = str(self.temp_dir / f"seg_{idx:04d}_aligned.wav")

            if not os.path.exists(raw_clip_path) or os.path.getsize(raw_clip_path) == 0:
                return None

            try:
                # Convert raw MP3 to WAV via FFmpeg
                run_command([self.ffmpeg_path, "-y", "-i", raw_clip_path, "-vn", "-ar", "24000", raw_wav_path], check=True)
                clip = AudioSegment.from_file(raw_wav_path, format="wav")
                synth_dur_sec = len(clip) / 1000.0

                # Apply dynamic tempo stretching
                self._time_stretch_audio(raw_wav_path, stretched_clip_path, synth_dur_sec, target_dur_sec)

                if os.path.exists(stretched_clip_path):
                    aligned_clip = AudioSegment.from_file(stretched_clip_path, format="wav")
                    return (start_ms, aligned_clip)
            except Exception as e:
                logger.error(f"Error processing clip {idx}: {e}")

            return None

        # Execute clip tempo stretching using parallel ThreadPool
        with ThreadPoolExecutor(max_workers=8) as executor:
            aligned_clips = list(executor.map(process_segment_clip, enumerate(segments, 1)))

        for res in aligned_clips:
            if res:
                start_ms, aligned_clip = res
                timeline = timeline.overlay(aligned_clip, position=start_ms)

        # Export full dubbed speech WAV track
        timeline.export(output_wav_path, format="wav")
        logger.info(f"Lightning dubbed speech track saved to: {output_wav_path}")
        return output_wav_path

    async def _generate_all_segments_parallel(self, segments: List[Dict[str, Any]]):
        """Fires all Edge-TTS synthesis HTTP/WebSocket requests concurrently."""
        tasks = []
        for idx, seg in enumerate(segments, 1):
            text = seg.get("text_en", "").strip()
            if not text:
                continue
            voice = seg.get("voice", "en-US-GuyNeural")
            output_path = str(self.temp_dir / f"seg_{idx:04d}_raw.mp3")
            tasks.append(self._generate_edge_tts(text, voice, output_path))

        await asyncio.gather(*tasks, return_exceptions=True)

    async def _generate_edge_tts(self, text: str, voice: str, output_path: str):
        """Asynchronous wrapper for edge_tts Communicate."""
        import edge_tts
        communicate = edge_tts.Communicate(text, voice=voice)
        await communicate.save(output_path)

    def _time_stretch_audio(
        self,
        input_path: str,
        output_path: str,
        synth_duration: float,
        target_duration: float
    ):
        """
        Adjusts playback tempo using FFmpeg atempo filter so speech duration fits target video duration.
        """
        speed_factor = synth_duration / target_duration
        speed_factor = max(0.8, min(1.3, speed_factor))

        cmd = [
            self.ffmpeg_path, "-y",
            "-i", input_path,
            "-filter:a", f"atempo={speed_factor:.3f}",
            "-vn",
            "-ar", "24000",
            output_path
        ]

        try:
            run_command(cmd, check=True)
        except Exception:
            cmd_fallback = [
                self.ffmpeg_path, "-y",
                "-i", input_path,
                "-vn", "-ar", "24000",
                output_path
            ]
            run_command(cmd_fallback, check=False)
