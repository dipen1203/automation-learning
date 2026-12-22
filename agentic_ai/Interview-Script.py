import os
import gradio as gr
import speech_recognition as sr
from dotenv import load_dotenv
from google import genai
from google.genai import types

# Load GEMINI_API_KEY from .env
load_dotenv(override=True)
client = genai.Client()

def transcribe_and_answer(audio_filepath, role_context, custom_question):
    question_text = ""

    # 1. Convert Voice Audio to Text (if audio was recorded)
    if audio_filepath:
        recognizer = sr.Recognizer()
        try:
            with sr.AudioFile(audio_filepath) as source:
                audio_data = recognizer.record(source)
                question_text = recognizer.recognize_google(audio_data)
        except sr.UnknownValueError:
            return "⚠️ Could not understand the audio. Please speak clearly and try again.", ""
        except Exception as e:
            return f"⚠️ Speech recognition error: {e}", ""
    elif custom_question.strip():
        question_text = custom_question.strip()
    else:
        return "⚠️ Please record a question using the microphone or type one below.", ""

    # 2. Generate a Concise, Interview-Ready Answer with Gemini
    system_prompt = (
        f"You are an expert technical interview coach helping a candidate interviewing for a {role_context} role. "
        "Provide clear, structured, and concise talking points that the candidate can read quickly. "
        "Use bullet points for key concepts, real-world troubleshooting steps, or CLI examples where relevant."
    )

    try:
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=f"Interviewer Question: {question_text}",
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.3,
            ),
        )
        answer_text = response.text
    except Exception as e:
        answer_text = f"⚠️ Gemini API Error: {e}"

    return question_text, answer_text

# 3. Build the Web UI
with gr.Blocks(title="Voice Interview Assistant") as demo:
    gr.Markdown("# 🎙️ Voice Interview Question & Answer Assistant")
    gr.Markdown("Record a question via microphone (or type it) to transcribe and generate structured talking points.")

    with gr.Row():
        role_input = gr.Textbox(
            label="Target Role Context",
            value="Senior Network & Security Engineer",
            placeholder="e.g., Network Security Engineer, Technical Account Manager",
        )

    with gr.Row():
        audio_input = gr.Audio(
            sources=["microphone"],
            type="filepath",
            label="Record Interviewer Question",
        )
        text_fallback = gr.Textbox(
            label="Or Type Question Manually",
            placeholder="e.g., How does BGP path selection work when AS-Path lengths are equal?",
            lines=3,
        )

    submit_btn = gr.Button("Get Answer", variant="primary")

    with gr.Row():
        transcribed_output = gr.Textbox(label="Recognized Question (Speech-to-Text)", interactive=False)
    with gr.Row():
        answer_output = gr.Markdown(label="Suggested Talking Points")

    submit_btn.click(
        fn=transcribe_and_answer,
        inputs=[audio_input, role_input, text_fallback],
        outputs=[transcribed_output, answer_output],
    )

if __name__ == "__main__":
    gr.close_all()
    demo.launch(server_name="0.0.0.0", server_port=8503)
