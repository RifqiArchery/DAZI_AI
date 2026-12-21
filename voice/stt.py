
import sounddevice as sd
import numpy as np
import threading
import time

from faster_whisper import WhisperModel
from pynput import keyboard
from core.config import config


class DaziSTT:

    def __init__(self):

        settings = config.get("stt")

        if not settings["enabled"]:
            raise RuntimeError("STT is disabled in config.json")

        print("[STT] Loading Whisper...")

        self.sample_rate = settings["sample_rate"]
        self.channels = settings["channels"]
        self.language = settings["language"]
        self.beam_size = settings["beam_size"]
        self.vad_filter = settings["vad_filter"]

        self.silence_threshold = settings["silence_threshold"]
        self.silence_duration = settings["silence_duration"]
        self.blocksize = settings["blocksize"]

        self.toggle_key = settings["keyboard_toggle"]

        self.model = WhisperModel(
            settings["model"],
            device=settings["device"],
            compute_type=settings["compute_type"]
        )

        self.recording = False
        self.audio_data = []
        self.space_down = False

        self.speech_started = False
        self.last_voice_time = None

        self.lock = threading.Lock()
        self.stop_event = threading.Event()

        print("[STT] DAZI STT READY")

    def start_recording(self):

        with self.lock:
            self.audio_data = []
            self.recording = True
            self.speech_started = False
            self.last_voice_time = time.monotonic()

        print("\n[REC] DAZI sedang merekam...")

    def stop_recording(self):

        with self.lock:
            self.recording = False
            audio_data = list(self.audio_data)

        print("\n[STOP] Rekaman selesai.")

        if not audio_data:
            return ""

        audio = np.concatenate(audio_data, axis=0).flatten()

        print("[STT] Memproses suara...")

        try:
            segments, info = self.model.transcribe(
                audio,
                language=self.language,
                beam_size=self.beam_size,
                vad_filter=self.vad_filter
            )

            text = " ".join(
                segment.text for segment in segments
            ).strip()

            print("[STT] TRANSKRIP:", text)

            return text

        except Exception as error:
            print("[STT ERROR]", error)
            return ""

    def audio_callback(self, indata, frames, audio_time, status):

        if status:
            print("[AUDIO]", status)

        with self.lock:

            if not self.recording:
                return

            chunk = indata.copy()
            self.audio_data.append(chunk)

            rms = np.sqrt(np.mean(chunk ** 2))
            now = time.monotonic()

            if rms > self.silence_threshold:

                self.speech_started = True
                self.last_voice_time = now

            elif self.speech_started:

                silence_time = now - self.last_voice_time

                if silence_time >= self.silence_duration:

                    self.recording = False
                    self.stop_event.set()

                    print("\n[STT] Keheningan terdeteksi.")

    def listen(self):

        print("\n================================")
        print("DAZI STT LISTENING")
        print("Tekan SPACE untuk mulai.")
        print("Tekan SPACE kembali untuk berhenti.")
        print("================================")

        self.stop_event.clear()
        self.space_down = False

        def on_press(key):

            if key == keyboard.Key.space and not self.space_down:

                self.space_down = True

                with self.lock:
                    is_recording = self.recording

                if not is_recording:
                    self.start_recording()

                else:
                    with self.lock:
                        self.recording = False

                    self.stop_event.set()

        def on_release(key):

            if key == keyboard.Key.space:
                self.space_down = False

        try:

            with sd.InputStream(
                samplerate=self.sample_rate,
                channels=self.channels,
                dtype="float32",
                blocksize=self.blocksize,
                callback=self.audio_callback
            ):

                with keyboard.Listener(
                    on_press=on_press,
                    on_release=on_release
                ) as listener:

                    self.stop_event.wait()
                    listener.stop()

        except Exception as error:

            print("[STT ERROR]", error)
            return ""

        return self.stop_recording()
