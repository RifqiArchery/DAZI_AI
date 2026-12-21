
import os
import wave
import numpy as np
import sounddevice as sd

from piper_tts import PiperVoice


class DaziTTS:

    def __init__(self):

        self.model_path = (
            "models/tts/id_ID-news_tts-medium.onnx"
        )

        self.voice = None

        self.load_model()

    def load_model(self):

        if not os.path.exists(self.model_path):
            raise FileNotFoundError(
                f"Model Piper tidak ditemukan: {self.model_path}"
            )

        print("Loading Piper TTS...")

        self.voice = PiperVoice.load(
            self.model_path
        )

        print("DAZI TTS READY")

    def speak(self, text):

        if not text or not text.strip():
            return

        output_path = "output.wav"

        try:

            with wave.open(output_path, "wb") as wav_file:
                self.voice.synthesize_wav(
                    text,
                    wav_file
                )

            with wave.open(output_path, "rb") as wav_file:

                sample_rate = wav_file.getframerate()
                channels = wav_file.getnchannels()
                frames = wav_file.readframes(
                    wav_file.getnframes()
                )

            audio = np.frombuffer(
                frames,
                dtype=np.int16
            )

            if channels > 1:
                audio = audio.reshape(-1, channels)

            print("DAZI sedang berbicara...")

            sd.play(
                audio,
                samplerate=sample_rate,
                blocking=True
            )

        except Exception as e:
            print("TTS ERROR:", e)
