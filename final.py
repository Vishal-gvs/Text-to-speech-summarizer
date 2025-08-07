from flask import Flask, render_template, request, send_from_directory
from gtts import gTTS
from deep_translator import GoogleTranslator
import pyttsx3
import os
import uuid
import fitz  # PyMuPDF
from summa.summarizer import summarize

app = Flask(__name__)

UPLOAD_FOLDER = "static/uploads"
AUDIO_FOLDER = "static/audio"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(AUDIO_FOLDER, exist_ok=True)

def translate_text_long(text, target_lang):
    chunks = []
    max_chunk_size = 4900

    while text:
        chunk = text[:max_chunk_size]
        split_index = chunk.rfind('.') + 1 or len(chunk)
        chunks.append(chunk[:split_index].strip())
        text = text[split_index:].strip()

    translated_chunks = []
    for chunk in chunks:
        translated_chunks.append(GoogleTranslator(source='auto', target=target_lang).translate(chunk))

    return " ".join(translated_chunks)

def get_pyttsx3_voice(engine, gender):
    voices = engine.getProperty("voices")
    for voice in voices:
        if gender.lower() == "female" and any(name in voice.name.lower() for name in ["zira", "hazel"]):
            return voice.id
        elif gender.lower() == "male" and "david" in voice.name.lower():
            return voice.id
    return voices[0].id

@app.route("/", methods=["GET", "POST"])
def index():
    audio_file = None
    summary_text = None
    summary_file = None
    show_summary_preview = False

    if request.method == "POST":
        file = request.files.get("pdf_file")
        engine_type = request.form["engine"]
        gender = request.form.get("gender", "female")
        speed = int(request.form.get("speed", 150))
        target_lang = request.form.get("language", "en")
        use_summary = request.form.get("use_summary") == "yes"

        start_page = request.form.get("start_page")
        end_page = request.form.get("end_page")

        start_page = int(start_page) - 1 if start_page and start_page.isdigit() else 0
        end_page = int(end_page) if end_page and end_page.isdigit() else 0

        if file and file.filename.endswith(".pdf"):
            pdf_path = os.path.join(UPLOAD_FOLDER, f"{uuid.uuid4()}.pdf")
            file.save(pdf_path)

            doc = fitz.open(pdf_path)
            total_pages = len(doc)

            if end_page <= 0 or end_page > total_pages:
                end_page = total_pages
            start_page = max(0, min(start_page, total_pages - 1))
            end_page = max(start_page + 1, end_page)

            full_text = " ".join([doc[i].get_text() for i in range(start_page, end_page)])
            word_count = len(full_text.split())

            if use_summary:
                summary_text = summarize(full_text, words=150)
                text_to_translate = summary_text

                summary_file = f"{uuid.uuid4()}.txt"
                summary_path = os.path.join(AUDIO_FOLDER, summary_file)
                with open(summary_path, "w", encoding="utf-8") as f:
                    f.write(summary_text)

                if len(summary_text.split()) <= 400:
                    show_summary_preview = True
            else:
                text_to_translate = full_text

            translated_text = translate_text_long(text_to_translate, target_lang)

            audio_filename = f"{uuid.uuid4()}.mp3" if engine_type == "gtts" else f"{uuid.uuid4()}.wav"
            audio_path = os.path.join(AUDIO_FOLDER, audio_filename)

            print("Engine type:", engine_type)
            print("Audio path:", audio_path)

            if engine_type == "pyttsx3":
                try:
                    engine = pyttsx3.init()
                    engine.setProperty("rate", speed)
                    voice_id = get_pyttsx3_voice(engine, gender)
                    engine.setProperty("voice", voice_id)
                    engine.save_to_file(translated_text, audio_path)
                    engine.runAndWait()
                    print("Audio saved with pyttsx3")
                except Exception as e:
                    print("Error during pyttsx3 processing:", e)
            elif engine_type == "gtts":
                try:
                    tts = gTTS(text=translated_text, lang=target_lang)
                    tts.save(audio_path)
                    print("Audio saved with gTTS")
                except Exception as e:
                    print("Error during gTTS processing:", e)

            # Confirm the audio file exists
            if os.path.exists(audio_path):
                audio_file = audio_filename
            else:
                print("Audio generation failed or file not found.")

    return render_template(
        "index2.html",
        audio_file=audio_file,
        summary_text=summary_text if show_summary_preview else None,
        summary_file=summary_file
    )

@app.route("/download/<filename>")
def download_file(filename):
    return send_from_directory(AUDIO_FOLDER, filename, as_attachment=True)

if __name__ == "__main__":
    app.run(debug=True)
