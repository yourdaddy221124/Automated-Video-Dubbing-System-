import os
import sys
import time
import argparse
import logging
from pathlib import Path

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn

from src.downloader import VideoDownloader
from src.transcriber import VideoTranscriber
from src.speaker_diarizer import SpeakerDiarizer
from src.synthesizer import SpeechSynthesizer
from src.audio_mixer import AudioMixer
from src.remixer import VideoRemixer
from src.utils import save_srt

console = Console()


def print_banner():
    banner_text = """
 [bold cyan]===========================================================[/bold cyan]
 [bold gold1]    AUTOMATED MULTILINGUAL VIDEO DUBBING SYSTEM             [/bold gold1]
 [bold cyan]===========================================================[/bold cyan]
  [dim]Translate & Dub YouTube Videos into Natural English Speech[/dim]
    """
    console.print(Panel(banner_text, border_style="cyan"))


def run_dubbing_pipeline(
    url_or_path: str,
    output_path: str = "output_dubbed.mp4",
    model_size: str = "small",
    voice: str = "auto",
    mix_bg: bool = True,
    multi_speaker: bool = True,
    temp_dir: str = "temp"
):
    start_time = time.time()
    print_banner()

    console.print(f"[bold green]Starting dubbing pipeline for:[/bold green] [yellow]{url_or_path}[/yellow]\n")

    downloader = VideoDownloader(output_dir=temp_dir)
    transcriber = VideoTranscriber(model_size=model_size)
    diarizer = SpeakerDiarizer(default_voice=voice if voice != "auto" else "en-US-GuyNeural")
    synthesizer = SpeechSynthesizer(temp_dir=temp_dir)
    mixer = AudioMixer(temp_dir=temp_dir)
    remixer = VideoRemixer()

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TimeElapsedColumn(),
        console=console
    ) as progress:

        # Step 1: Download / Extract Video
        task1 = progress.add_task("[cyan]Step 1/5: Downloading video & extracting audio...", total=100)
        dl_info = downloader.download(
            url_or_path,
            progress_callback=lambda msg: progress.update(task1, description=f"[cyan]Step 1/5: {msg}")
        )
        progress.update(task1, completed=100, description="[bold green]✓ Step 1/5: Download complete!")

        # Step 2: Transcribe & Translate
        task2 = progress.add_task("[magenta]Step 2/5: Transcribing & Translating speech to English...", total=100)
        trans_res = transcriber.transcribe_and_translate(
            dl_info["audio_path"],
            progress_callback=lambda msg: progress.update(task2, description=f"[magenta]Step 2/5: {msg}")
        )
        segments = trans_res["segments"]
        detected_lang = trans_res["language"]
        progress.update(task2, completed=100, description=f"[bold green]✓ Step 2/5: Transcription & Translation complete! Detected language: '{detected_lang.upper()}'.")

        # Save SRT subtitles
        srt_output = str(Path(output_path).with_suffix(".srt"))
        save_srt(segments, srt_output)
        console.print(f"  [dim]--> English Subtitles saved to: {srt_output}[/dim]")

        # Step 3: Speaker Diarization & Voice Mapping
        task3 = progress.add_task("[yellow]Step 3/5: Diarizing speakers & assigning English voices...", total=100)
        if multi_speaker and voice == "auto":
            segments = diarizer.process_segments(dl_info["audio_path"], segments)
        else:
            v = voice if voice != "auto" else "en-US-GuyNeural"
            for seg in segments:
                seg["voice"] = v
        progress.update(task3, completed=100, description="[bold green]✓ Step 3/5: Voice mapping complete!")

        # Step 4: Speech Synthesis & Dynamic Time Sync
        task4 = progress.add_task("[blue]Step 4/5: Synthesizing English speech & time-aligning audio...", total=100)
        dubbed_speech_wav = os.path.join(temp_dir, "dubbed_speech_full.wav")
        synthesizer.synthesize_full_track(
            segments,
            total_duration=dl_info.get("duration", 0.0),
            output_wav_path=dubbed_speech_wav,
            progress_callback=lambda msg: progress.update(task4, description=f"[blue]Step 4/5: {msg}")
        )

        # Mix background audio if enabled
        if mix_bg:
            final_audio_wav = os.path.join(temp_dir, "dubbed_mixed_final.wav")
            mixer.mix_audio_tracks(
                original_audio_path=dl_info["audio_path"],
                dubbed_speech_path=dubbed_speech_wav,
                output_mixed_path=final_audio_wav,
                progress_callback=lambda msg: progress.update(task4, description=f"[blue]Step 4/5: {msg}")
            )
        else:
            final_audio_wav = dubbed_speech_wav

        progress.update(task4, completed=100, description="[bold green]✓ Step 4/5: Audio synthesis & time alignment complete!")

        # Step 5: Remux Video
        task5 = progress.add_task("[red]Step 5/5: Muxing dubbed audio into final video container...", total=100)
        remixer.remix_video(
            original_video_path=dl_info["video_path"],
            dubbed_audio_path=final_audio_wav,
            output_video_path=output_path,
            srt_subtitles_path=srt_output,
            progress_callback=lambda msg: progress.update(task5, description=f"[red]Step 5/5: {msg}")
        )
        progress.update(task5, completed=100, description="[bold green]✓ Step 5/5: Dubbed video generated successfully!")

    elapsed = time.time() - start_time
    mins = int(elapsed // 60)
    secs = int(elapsed % 60)

    summary_panel = f"""
 [bold green]🎉 VIDEO DUBBING COMPLETE![/bold green]
 --------------------------------------------------
 🎬 Output Video:    [bold yellow]{output_path}[/bold yellow]
 📝 SRT Subtitles:  [bold yellow]{srt_output}[/bold yellow]
 🌐 Source Lang:    [bold cyan]{detected_lang.upper()}[/bold cyan]
 ⏱️ Processing Time: [bold cyan]{mins}m {secs}s[/bold cyan]
 --------------------------------------------------
    """
    console.print(Panel(summary_panel, border_style="green"))


def main():
    parser = argparse.ArgumentParser(description="Automated Multilingual YouTube Video Dubbing System")
    parser.add_argument("--url", "-u", type=str, help="YouTube Video URL or local video file path")
    parser.add_argument("--output", "-o", type=str, default="output_dubbed.mp4", help="Output video file path")
    parser.add_argument("--model", "-m", type=str, default="small", choices=["tiny", "base", "small", "medium", "large-v3"], help="Whisper ASR model size")
    parser.add_argument("--voice", "-v", type=str, default="auto", help="Edge-TTS voice (e.g., 'en-US-GuyNeural', 'en-US-JennyNeural', or 'auto')")
    parser.add_argument("--no-bg-mix", action="store_true", help="Disable background audio mixing (dubbed speech only)")
    parser.add_argument("--no-multi-speaker", action="store_true", help="Disable multi-speaker auto voice selection")

    args = parser.parse_args()

    url = args.url
    if not url:
        print_banner()
        console.print("[bold yellow]Enter YouTube Video URL or Local Video File Path:[/bold yellow]")
        url = input("> ").strip()

    if not url:
        console.print("[bold red]Error: No input URL or video path provided.[/bold red]")
        sys.exit(1)

    run_dubbing_pipeline(
        url_or_path=url,
        output_path=args.output,
        model_size=args.model,
        voice=args.voice,
        mix_bg=not args.no_bg_mix,
        multi_speaker=not args.no_multi_speaker
    )


if __name__ == "__main__":
    main()
