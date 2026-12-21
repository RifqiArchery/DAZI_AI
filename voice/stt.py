
import sounddevice as sd
from faster_whisper import WhisperModel
import numpy as np


class DaziSTT:

    def __init__(self):

        print("Loading Whisper model...")

        self.model = WhisperModel(
            "base",
            device="cpu",
            compute_type="int8"
        )

        self.sample_rate = 16000
        self.duration = 5

        print("DAZI STT READY")


    def listen(self):

        print("\nDAZI sedang mendengarkan...")
        print("Silakan berbicara selama 5 detik.")

        try:
            audio = sd.rec(
                int(self.duration * self.sample_rate),
                samplerate=self.sample_rate,
                channels=1,
                dtype="float32"
            )

            sd.wait()

            audio = np.squeeze(audio)

            print("Memproses suara...")

            segments, info = self.model.transcribe(
                audio,
                language="id",
                beam_size=5,
                vad_filter=True
            )

            text = " ".join(
                segment.text for segment in segments
            ).strip()

            print("Hasil:", text)

            return text

        except Exception as e:
            print("STT ERROR:", e)
            return ""
