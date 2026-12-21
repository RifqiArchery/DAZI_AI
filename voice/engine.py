
import time

from voice.stt import DaziSTT
from voice.tts import DaziTTS
from core.llm import DaziLLM
from core.config import config


class DaziVoiceEngine:

    def __init__(self):

        settings = config.get("voice_engine")

        if not settings["enabled"]:
            raise RuntimeError("Voice Engine is disabled.")

        print("[ENGINE] Initializing DAZI Voice Engine...")

        self.settings = settings

        self.stt = DaziSTT()
        self.tts = DaziTTS()
        self.llm = DaziLLM()

        self.running = False

        print("[ENGINE] DAZI VOICE ENGINE READY")

    def process_voice(self):

        try:

            # 1. STT
            user_text = self.stt.listen()

            if not user_text:
                return

            if self.settings["print_transcript"]:
                print("\nUSER:", user_text)

            # 2. LLM
            answer = self.llm.ask(user_text)

            if not answer:
                return

            if self.settings["print_response"]:
                print("\nDAZI:", answer)

            # 3. TTS
            if self.settings["speak_response"]:
                self.tts.speak(answer)

        except Exception as error:

            print("[ENGINE ERROR]", error)

            time.sleep(
                self.settings["error_retry_delay"]
            )

    def run(self):

        self.running = True

        print("\n================================")
        print("DAZI AI VOICE ASSISTANT ACTIVE")
        print("Tekan CTRL+C untuk berhenti.")
        print("================================")

        try:

            while self.running:

                self.process_voice()

                if not self.settings["continuous_mode"]:
                    break

                if not self.settings["auto_listen"]:
                    break

                time.sleep(
                    self.settings["wait_before_listen"]
                )

        except KeyboardInterrupt:

            print("\n[ENGINE] DAZI dihentikan.")

        finally:

            self.running = False

    def stop(self):

        self.running = False
        print("[ENGINE] Stop command received.")
