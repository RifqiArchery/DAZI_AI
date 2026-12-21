
from voice.stt import DaziSTT
from voice.tts import DaziTTS
from core.llm import DaziLLM


class DaziVoiceEngine:

    def __init__(self):

        print("Initializing DAZI Voice Engine...")

        self.stt = DaziSTT()
        self.tts = DaziTTS()
        self.llm = DaziLLM()

        self.running = False

        print("DAZI VOICE ENGINE READY")

    def process_voice(self):

        # 1. Mendengarkan pengguna
        user_text = self.stt.listen()

        if not user_text:
            return

        print("\nUSER:", user_text)

        # 2. Memproses menggunakan Ollama
        print("\nDAZI sedang berpikir...")

        answer = self.llm.ask(user_text)

        print("\nDAZI:", answer)

        # 3. Mengubah jawaban menjadi suara
        self.tts.speak(answer)

    def run(self):

        self.running = True

        print("\nDAZI VOICE ASSISTANT ACTIVE")
        print("Tekan CTRL+C untuk berhenti.")

        try:
            while self.running:
                self.process_voice()

        except KeyboardInterrupt:
            print("\nDAZI Voice Engine stopped.")

        finally:
            self.running = False
