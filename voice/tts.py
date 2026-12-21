
import os
import wave
import numpy as np
import sounddevice as sd

from piper import PiperVoice
from core.config import config


class DaziTTS:

    def __init__(self):

        settings = config.get("tts")

        if not settings["enabled"]:
            raise RuntimeError("TTS is disabled in config.json")

        self.model_path = settings["model_path"]
        self.volume = settings["volume"]
        self.playback_blocking = settings["playback_blocking"]
        self.end_padding = settings["end_padding"]

        self.voice = None

        self.load_model()

    def load_model(self):

        if not os.path.exists(self.model_path):
            raise FileNotFoundError(
                f"TTS model not found: {self.model_path}"
            )

        print("[TTS] Loading Piper model...")

        self.voice = PiperVoice.load(self.model_path)

        print("[TTS] DAZI TTS READY")

    def speak(self, text):

        if not text or not text.strip():
            return

        output_path = "output.wav"

        try:

            print("[TTS] Generating speech...")

            with wave.open(output_path, "wb") as wav_file:
                self.voice.synthesize_wav(text, wav_file)

            with wave.open(output_path, "rb") as wav_file:

                sample_rate = wav_file.getframerate()
                channels = wav_file.getnchannels()
                frames = wav_file.readframes(wav_file.getnframes())

            audio = np.frombuffer(
                frames,
                dtype=np.int16
            ).astype(np.float32) / 32768.0

            if channels > 1:
                audio = audio.reshape(-1, channels)

            # Atur volume
            audio *= self.volume

            # Hindari clipping digital
            audio = np.clip(audio, -1.0, 1.0)

            # Tambahkan jeda di akhir audio
            padding_samples = int(sample_rate * self.end_padding)

            if channels > 1:
                padding = np.zeros(
                    (padding_samples, channels),
                    dtype=np.float32
                )
            else:
                padding = np.zeros(
                    padding_samples,
                    dtype=np.float32
                )

            audio = np.concatenate([audio, padding], axis=0)

            print("[TTS] DAZI sedang berbicara...")

            sd.play(
                audio,
                samplerate=sample_rate,
                blocking=self.playback_blocking
            )

            print("[TTS] Playback selesai.")

        except Exception as error:

            print("[TTS ERROR]", error)

            sd.stop()
