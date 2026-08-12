import os
import logging
from pathlib import Path
from typing import Optional, Callable
from pydub import AudioSegment

logger = logging.getLogger("DubbingSystem.Mixer")


class AudioMixer:
    """Blends dubbed English speech audio with original video background music/ambience."""

    def __init__(self, temp_dir: str = "temp"):
        self.temp_dir = Path(temp_dir)
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    def mix_audio_tracks(
        self,
        original_audio_path: str,
        dubbed_speech_path: str,
        output_mixed_path: str,
        bg_volume_db: float = -14.0,
        progress_callback: Optional[Callable[[str], None]] = None
    ) -> str:
        """
        Blends original audio (as background music/ambience at reduced volume)
        with the new dubbed English speech track.
        """
        if progress_callback:
            progress_callback("Mixing dubbed speech track with original video background audio...")

        try:
            speech_track = AudioSegment.from_file(dubbed_speech_path, format="wav")
            orig_track = AudioSegment.from_file(original_audio_path, format="wav")

            # Match track lengths
            if len(orig_track) < len(speech_track):
                silence_gap = len(speech_track) - len(orig_track)
                orig_track += AudioSegment.silent(duration=silence_gap)
            elif len(speech_track) < len(orig_track):
                speech_track += AudioSegment.silent(duration=len(orig_track) - len(speech_track))

            # Reduce background audio volume
            background = orig_track + bg_volume_db

            # Overlay dubbed speech track over background music
            final_mix = background.overlay(speech_track)
            final_mix.export(output_mixed_path, format="wav")
            
            logger.info(f"Audio mix saved to: {output_mixed_path}")
            return output_mixed_path

        except Exception as e:
            logger.warning(f"Audio mixing failed ({e}). Falling back to pure dubbed speech track.")
            return dubbed_speech_path
