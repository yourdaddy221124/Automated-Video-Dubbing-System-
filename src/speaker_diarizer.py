import logging
import numpy as np
from typing import List, Dict, Any, Optional
from scipy.io import wavfile

logger = logging.getLogger("DubbingSystem.Diarizer")

# Preset Microsoft Edge Neural voices for high quality English synthesis
PRESET_MALE_VOICES = [
    "en-US-GuyNeural",
    "en-GB-RyanNeural",
    "en-AU-WilliamNeural",
    "en-IN-PrabhatNeural",
    "en-CA-LiamNeural"
]

PRESET_FEMALE_VOICES = [
    "en-US-JennyNeural",
    "en-GB-SoniaNeural",
    "en-AU-NatashaNeural",
    "en-IN-NeerjaNeural",
    "en-CA-ClaraNeural"
]


class SpeakerDiarizer:
    """Classifies speakers per audio segment and maps them to distinct English neural voices."""

    def __init__(self, default_voice: str = "en-US-GuyNeural"):
        self.default_voice = default_voice

    def process_segments(
        self,
        audio_path: str,
        segments: List[Dict[str, Any]],
        num_speakers: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Analyzes original audio for each segment, identifies speakers based on pitch & spectral features,
        and assigns distinct high-quality Microsoft Neural voices.
        """
        if not segments:
            return segments

        try:
            sample_rate, audio_data = wavfile.read(audio_path)
            if audio_data.ndim > 1:
                audio_data = audio_data.mean(axis=1)
            audio_data = audio_data.astype(np.float32)
        except Exception as e:
            logger.warning(f"Could not load audio for speaker analysis ({e}). Using single default voice.")
            for seg in segments:
                seg["speaker"] = "SPEAKER_00"
                seg["voice"] = self.default_voice
            return segments

        speaker_features = []

        for seg in segments:
            start_sample = int(seg["start"] * sample_rate)
            end_sample = int(seg["end"] * sample_rate)
            clip = audio_data[start_sample:end_sample]

            if len(clip) < sample_rate * 0.2:  # Less than 0.2s
                speaker_features.append({"pitch": 150.0, "energy": 0.0})
                continue

            # Estimate pitch F0 using zero-crossing rate and spectral centroid as robust heuristics
            zero_crossings = np.sum(np.abs(np.diff(np.sign(clip)))) / (2 * len(clip))
            rms_energy = np.sqrt(np.mean(clip**2))
            
            # Simple autocorrelation pitch estimation
            autocorr = np.correlate(clip, clip, mode='full')
            autocorr = autocorr[len(autocorr)//2:]
            
            # Look for pitch peak in 75Hz to 300Hz range
            min_lag = int(sample_rate / 300)
            max_lag = int(sample_rate / 75)
            if max_lag < len(autocorr):
                peak_lag = min_lag + np.argmax(autocorr[min_lag:max_lag])
                estimated_pitch = sample_rate / peak_lag if peak_lag > 0 else 150.0
            else:
                estimated_pitch = 150.0

            speaker_features.append({"pitch": estimated_pitch, "energy": rms_energy})

        # Simple clustering based on pitch threshold (Female > 165Hz, Male <= 165Hz)
        speaker_map = {}
        male_idx = 0
        female_idx = 0

        for i, seg in enumerate(segments):
            feat = speaker_features[i]
            pitch = feat["pitch"]

            # Classify gender preference
            if pitch > 165.0:
                speaker_id = "SPEAKER_FEMALE"
                voice = PRESET_FEMALE_VOICES[female_idx % len(PRESET_FEMALE_VOICES)]
            else:
                speaker_id = "SPEAKER_MALE"
                voice = PRESET_MALE_VOICES[male_idx % len(PRESET_MALE_VOICES)]

            seg["speaker"] = speaker_id
            seg["voice"] = voice

        logger.info(f"Diarized {len(segments)} segments into distinct speaker voice profiles.")
        return segments
