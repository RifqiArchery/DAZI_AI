
import os
import logging
import threading

from RealtimeSTT import AudioToTextRecorder
from core.config import config


class DaziSTT:
    """Realtime STT with custom Hello Dazi OpenWakeWord."""

    def __init__(self, status_callback=None):
        settings = config.get("stt")

        if not settings.get("enabled", True):
            raise RuntimeError("STT is disabled in config.json")

        self.settings = settings
        self.status_callback = status_callback or (lambda state: None)
        self.input_device_index = 1

        self.recorder = None
        self.running = False
        self.lock = threading.Lock()

        self.language = settings.get("language", "id")
        self.model = settings.get("model", "base")
        self.device = settings.get("device", "cpu")
        self.compute_type = settings.get("compute_type", "int8")

        self.realtime_model = settings.get(
            "realtime_model",
            "tiny"
        )

        self.wake_model_path = settings.get(
            "wake_word_model",
            "models/wake/hello_dazi.onnx"
        )

        print("[STT] RealtimeSTT initialized.")
        print("[STT] Wake word model:", self.wake_model_path)

    def _on_realtime(self, text, *args, **kwargs):
        if text:
            print(f"\r[STT LIVE] {text}", end="", flush=True)

    def _on_recording_start(self, *args, **kwargs):
        self.status_callback("Listening")

    def _on_transcription_start(self, *args, **kwargs):
        print()
        self.status_callback("Thinking")
        
    def start(self):
        if self.running:
            return

        self.running = True

        print("[STT] Loading RealtimeSTT...")

        try:
            self.recorder = AudioToTextRecorder(
                input_device_index=self.input_device_index,
                model=self.model,
                language=self.language,
                device=self.device,
                compute_type=self.compute_type,

                enable_realtime_transcription=True,
                realtime_model_type=self.realtime_model,

                on_realtime_transcription_update=self._on_realtime,
                on_recording_start=self._on_recording_start,
                on_transcription_start=self._on_transcription_start,

                wakeword_backend=None,

                silero_sensitivity=float(
                    self.settings.get("silero_sensitivity", 0.4)
                ),
                post_speech_silence_duration=float(
                    self.settings.get("silence_duration", 1.0)
                ),
                min_length_of_recording=0.3,

                spinner=False,
                level=logging.ERROR,
                debug_mode=False,
                no_log_file=True,
            )

            print("[STT] RealtimeSTT READY")

        except Exception:
            self.running = False
            raise

    def listen(self):
        """Wait for wake word and return final utterance."""
        if not self.running or self.recorder is None:
            return ""

        self.status_callback("Standby")

        try:
            text = self.recorder.text()

            if not self.running:
                return ""

            text = text.strip() if text else ""

            if text:
                print(f"\n[STT FINAL] {text}")

            self.status_callback("Thinking")
            return text

        except Exception as error:
            print("\n[STT ERROR]", error)
            self.status_callback("Standby")
            return ""

    def stop(self):
        self.running = False

        if self.recorder is not None:
            try:
                self.recorder.shutdown()
            except Exception as error:
                print("[STT SHUTDOWN ERROR]", error)
            finally:
                self.recorder = None

        self.status_callback("Standby")
        print("[STT] RealtimeSTT stopped.")
