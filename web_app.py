import os
import gradio as gr
from main import run_dubbing_pipeline


def dub_video_gradio(
    url: str,
    model_size: str,
    voice_choice: str,
    mix_bg: bool,
    multi_speaker: bool
):
    if not url or not url.strip():
        return None, None, "Please provide a valid YouTube URL or video file path."

    output_video = "gradio_dubbed_output.mp4"
    try:
        run_dubbing_pipeline(
            url_or_path=url.strip(),
            output_path=output_video,
            model_size=model_size,
            voice=voice_choice,
            mix_bg=mix_bg,
            multi_speaker=multi_speaker
        )

        srt_file = "gradio_dubbed_output.srt"
        if not os.path.exists(srt_file):
            srt_file = None

        return output_video, srt_file, "🎉 Dubbing completed successfully!"
    except Exception as e:
        return None, None, f"❌ Error during dubbing: {str(e)}"


def launch_web_ui():
    with gr.Blocks(title="Automated Video Dubbing System", theme=gr.themes.Soft()) as demo:
        gr.Markdown(
            """
            # 🎬 Automated Multilingual Video Dubbing System
            Transform YouTube videos into English-dubbed videos with synchronized natural speech & multi-speaker matching.
            """
        )

        with gr.Row():
            with gr.Column(scale=1):
                url_input = gr.Textbox(
                    label="YouTube URL or Local Video Path",
                    placeholder="https://www.youtube.com/watch?v=...",
                    lines=1
                )

                with gr.Row():
                    model_size = gr.Dropdown(
                        label="Whisper ASR Model",
                        choices=["tiny", "base", "small", "medium"],
                        value="small"
                    )
                    voice_choice = gr.Dropdown(
                        label="Voice Selection",
                        choices=["auto", "en-US-GuyNeural", "en-US-JennyNeural", "en-GB-RyanNeural", "en-IN-NeerjaNeural"],
                        value="auto"
                    )

                with gr.Row():
                    mix_bg = gr.Checkbox(label="Preserve Background Ambience", value=True)
                    multi_speaker = gr.Checkbox(label="Multi-Speaker Auto Voice Mapping", value=True)

                dub_button = gr.Button("🚀 Start Automated Dubbing", variant="primary", size="lg")

            with gr.Column(scale=1):
                output_video = gr.Video(label="Dubbed English Video Preview")
                output_srt = gr.File(label="Download English SRT Subtitles")
                status_box = gr.Textbox(label="Status / Logs", interactive=False)

        dub_button.click(
            fn=dub_video_gradio,
            inputs=[url_input, model_size, voice_choice, mix_bg, multi_speaker],
            outputs=[output_video, output_srt, status_box]
        )

    demo.launch(server_name="127.0.0.1", server_port=7860, share=False)


if __name__ == "__main__":
    launch_web_ui()
