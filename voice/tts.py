import os
import wave
import threading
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
        self.volume = float(settings.get("volume", 1.0))
        self.playback_blocking = bool(settings.get("playback_blocking", True))
        self.end_padding = float(settings.get("end_padding", 0.5))
        self.voice = None
        self._lock = threading.Lock()
        self.load_model()

    def load_model(self):
        if not os.path.exists(self.model_path):
            raise FileNotFoundError(f"TTS model not found: {self.model_path}")
        print("[TTS] Loading Piper model...")
        self.voice = PiperVoice.load(self.model_path)
        print("[TTS] DAZI TTS READY")

    def speak(self, text):
        if not text or not text.strip():
            return
        # One lock protects Piper synthesis, output.wav and speaker playback.
        with self._lock:
            output_path = "output.wav"
            try:
                print("[TTS] Generating speech...")
                with wave.open(output_path, "wb") as wav_file:
                    self.voice.synthesize_wav(text, wav_file)
                with wave.open(output_path, "rb") as wav_file:
                    sample_rate = wav_file.getframerate()
                    channels = wav_file.getnchannels()
                    frames = wav_file.readframes(wav_file.getnframes())

                audio = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
                if channels > 1:
                    audio = audio.reshape(-1, channels)
                audio = np.clip(audio * self.volume, -1.0, 1.0)
                padding_samples = int(sample_rate * self.end_padding)
                shape = (padding_samples, channels) if channels > 1 else (padding_samples,)
                audio = np.concatenate([audio, np.zeros(shape, dtype=np.float32)], axis=0)
                print("[TTS] DAZI sedang berbicara...")
                sd.play(audio, samplerate=sample_rate, blocking=self.playback_blocking)
                if not self.playback_blocking:
                    sd.wait()
                print("[TTS] Playback selesai.")
            except Exception as error:
                print("[TTS ERROR]", error)
                sd.stop()
