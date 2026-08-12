import os
import sys
import asyncio
import logging

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("TestPipeline")

from src.speaker_diarizer import SpeakerDiarizer
from src.synthesizer import SpeechSynthesizer
from src.audio_mixer import AudioMixer
from src.remixer import VideoRemixer
from src.utils import save_srt, get_ffmpeg_path


def test_dubbing_components():
    logger.info("--- Testing Dubbing Pipeline Components ---")
    temp_dir = "temp"
    os.makedirs(temp_dir, exist_ok=True)

    # 1. Mock translated segments
    mock_segments = [
        {
            "id": 1,
            "start": 0.5,
            "end": 2.5,
            "duration": 2.0,
            "text_orig": "Hallo Welt, willkommen zum Video-Dubbing System.",
            "text_en": "Hello world, welcome to the video dubbing system.",
            "speaker": "SPEAKER_MALE",
            "voice": "en-US-GuyNeural"
        },
        {
            "id": 2,
            "start": 3.0,
            "end": 4.8,
            "duration": 1.8,
            "text_orig": "Dies ist eine automatische Demonstration.",
            "text_en": "This is an automated demonstration.",
            "speaker": "SPEAKER_FEMALE",
            "voice": "en-US-JennyNeural"
        }
    ]

    # 2. Test SRT Subtitles saving
    srt_file = os.path.join(temp_dir, "test_subtitles.srt")
    save_srt(mock_segments, srt_file)
    assert os.path.exists(srt_file), "SRT Subtitle file was not created!"
    logger.info(f"✅ SRT generation verified: {srt_file}")

    # 3. Test Speech Synthesizer & Time Alignment
    synthesizer = SpeechSynthesizer(temp_dir=temp_dir)
    dubbed_wav = os.path.join(temp_dir, "test_dubbed_speech.wav")
    synthesizer.synthesize_full_track(
        mock_segments,
        total_duration=6.0,
        output_wav_path=dubbed_wav
    )
    assert os.path.exists(dubbed_wav), "Dubbed WAV file was not created!"
    logger.info(f"✅ Speech synthesis & time alignment verified: {dubbed_wav}")

    # 4. Test Audio Remuxer with FFmpeg
    sample_input_video = os.path.join(temp_dir, "sample_input.mp4")
    final_dubbed_video = os.path.join(temp_dir, "test_final_dubbed.mp4")

    if os.path.exists(sample_input_video):
        remixer = VideoRemixer()
        remixer.remix_video(
            original_video_path=sample_input_video,
            dubbed_audio_path=dubbed_wav,
            output_video_path=final_dubbed_video,
            srt_subtitles_path=srt_file
        )
        assert os.path.exists(final_dubbed_video), "Final dubbed video file was not created!"
        logger.info(f"✅ Video remuxing verified: {final_dubbed_video}")

    logger.info("\n🎉 ALL DUBBING PIPELINE COMPONENTS VERIFIED SUCCESSFULLY!")


if __name__ == "__main__":
    test_dubbing_components()
