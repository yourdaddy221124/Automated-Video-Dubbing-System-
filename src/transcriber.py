import os
import logging
from typing import List, Dict, Any, Optional, Callable

logger = logging.getLogger("DubbingSystem.Transcriber")


class VideoTranscriber:
    """Handles automatic speech recognition and translation to English using Whisper or SpeechRecognition fallback."""

    def __init__(self, model_size: str = "small", device: Optional[str] = None):
        self.model_size = model_size
        self.device = device
        self.transcriber_type = None
        self.model = None

    def _load_model(self):
        if self.model is not None or self.transcriber_type is not None:
            return

        # 1. Attempt faster-whisper first
        try:
            from faster_whisper import WhisperModel
            import torch
            
            compute_type = "float16" if torch.cuda.is_available() else "int8"
            device = self.device or ("cuda" if torch.cuda.is_available() else "cpu")
            logger.info(f"Loading faster-whisper model '{self.model_size}' on {device} ({compute_type})...")
            self.model = WhisperModel(self.model_size, device=device, compute_type=compute_type)
            self.transcriber_type = "faster-whisper"
            return
        except Exception as e:
            logger.warning(f"faster-whisper import/load failed ({e}). Trying openai-whisper...")

        # 2. Attempt standard openai-whisper
        try:
            import whisper
            device = self.device or "cpu"
            logger.info(f"Loading openai-whisper model '{self.model_size}' on {device}...")
            self.model = whisper.load_model(self.model_size, device=device)
            self.transcriber_type = "openai-whisper"
            return
        except Exception as e:
            logger.warning(f"openai-whisper import/load failed ({e}). Falling back to SpeechRecognition API engine...")

        # 3. Fallback to SpeechRecognition + DeepTranslator (zero C++ DLL requirements)
        self.transcriber_type = "speech-recognition-fallback"

    def transcribe_and_translate(
        self,
        audio_path: str,
        target_language: str = "en",
        progress_callback: Optional[Callable[[str], None]] = None
    ) -> Dict[str, Any]:
        """
        Transcribes audio file and translates speech to English.
        Returns structured dictionary containing segments and detected source language.
        """
        self._load_model()
        if progress_callback:
            progress_callback(f"Transcribing & translating speech using engine '{self.transcriber_type}'...")

        if self.transcriber_type == "faster-whisper":
            return self._transcribe_faster_whisper(audio_path, progress_callback)
        elif self.transcriber_type == "openai-whisper":
            return self._transcribe_openai_whisper(audio_path, progress_callback)
        else:
            return self._transcribe_sr_fallback(audio_path, progress_callback)

    def _transcribe_faster_whisper(self, audio_path: str, progress_callback: Optional[Callable[[str], None]]) -> Dict[str, Any]:
        segments_orig, info_orig = self.model.transcribe(audio_path, task="transcribe", word_timestamps=False)
        orig_list = list(segments_orig)
        detected_lang = info_orig.language

        if progress_callback:
            progress_callback(f"Detected original language: '{detected_lang.upper()}'. Translating to English...")

        segments_trans, info_trans = self.model.transcribe(audio_path, task="translate", word_timestamps=False)
        trans_list = list(segments_trans)

        result_segments = []
        for i, s_trans in enumerate(trans_list):
            orig_text = orig_list[i].text if i < len(orig_list) else ""
            result_segments.append({
                "id": i + 1,
                "start": float(s_trans.start),
                "end": float(s_trans.end),
                "duration": float(s_trans.end - s_trans.start),
                "text_orig": orig_text.strip(),
                "text_en": s_trans.text.strip(),
                "speaker": "SPEAKER_00"
            })

        return {
            "language": detected_lang,
            "segments": result_segments
        }

    def _transcribe_openai_whisper(self, audio_path: str, progress_callback: Optional[Callable[[str], None]]) -> Dict[str, Any]:
        res_trans = self.model.transcribe(audio_path, task="translate")
        detected_lang = res_trans.get("language", "auto")

        res_orig = self.model.transcribe(audio_path, task="transcribe")
        orig_segments = res_orig.get("segments", [])
        trans_segments = res_trans.get("segments", [])

        result_segments = []
        for i, s_trans in enumerate(trans_segments):
            orig_text = orig_segments[i]["text"] if i < len(orig_segments) else ""
            result_segments.append({
                "id": i + 1,
                "start": float(s_trans["start"]),
                "end": float(s_trans["end"]),
                "duration": float(s_trans["end"] - s_trans["start"]),
                "text_orig": orig_text.strip(),
                "text_en": s_trans["text"].strip(),
                "speaker": "SPEAKER_00"
            })

        return {
            "language": detected_lang,
            "segments": result_segments
        }

    def _transcribe_sr_fallback(self, audio_path: str, progress_callback: Optional[Callable[[str], None]]) -> Dict[str, Any]:
        """SpeechRecognition + DeepTranslator fallback for AppLocker restricted environments."""
        import speech_recognition as sr
        from deep_translator import GoogleTranslator
        from pydub import AudioSegment

        r = sr.Recognizer()
        sound = AudioSegment.from_file(audio_path, format="wav")
        total_duration = len(sound) / 1000.0

        # Chunk audio into 10-second segments for speech recognition
        chunk_sec = 10.0
        num_chunks = int(total_duration // chunk_sec) + (1 if total_duration % chunk_sec > 0 else 0)

        translator = GoogleTranslator(source="auto", target="en")
        result_segments = []
        detected_lang = "auto"

        for idx in range(num_chunks):
            start_sec = idx * chunk_sec
            end_sec = min(total_duration, (idx + 1) * chunk_sec)
            chunk = sound[int(start_sec * 1000):int(end_sec * 1000)]

            chunk_file = f"temp_chunk_{idx}.wav"
            chunk.export(chunk_file, format="wav")

            try:
                with sr.AudioFile(chunk_file) as source:
                    audio_data = r.record(source)
                    text_orig = r.recognize_google(audio_data)

                text_en = translator.translate(text_orig)
                result_segments.append({
                    "id": idx + 1,
                    "start": start_sec,
                    "end": end_sec,
                    "duration": end_sec - start_sec,
                    "text_orig": text_orig,
                    "text_en": text_en,
                    "speaker": "SPEAKER_00"
                })
            except Exception:
                pass
            finally:
                if os.path.exists(chunk_file):
                    os.remove(chunk_file)

        return {
            "language": detected_lang,
            "segments": result_segments
        }
