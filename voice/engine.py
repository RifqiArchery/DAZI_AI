import time
from voice.stt import DaziSTT
from voice.tts import DaziTTS
from core.llm import DaziLLM
from core.config import config


class DaziVoiceEngine:
    def __init__(self, status_callback=None):
        settings = config.get("voice_engine")
        if not settings["enabled"]:
            raise RuntimeError("Voice Engine is disabled.")
        self.settings = settings
        self.status_callback = status_callback or (lambda state: None)
        print("[ENGINE] Initializing DAZI Voice Engine...")
        self.stt = DaziSTT(status_callback=self.status_callback)
        self.tts = DaziTTS()
        self.llm = DaziLLM()
        self.running = False
        print("[ENGINE] DAZI VOICE ENGINE READY")

    def run(self):
        self.running = True
        self.stt.start()
        print("[ENGINE] Hands-free assistant active. Wake word: Hello Dazi")
        while self.running:
            try:
                user_text = self.stt.listen()
                if not self.running:
                    break

                if not user_text or not user_text.strip():
                    self.status_callback("Standby")
                    continue
                if self.settings.get("print_transcript", True):
                    print("\\nUSER:", user_text)

                self.status_callback("Thinking")
                answer = self.llm.ask(user_text)
                if not answer:
                    self.status_callback("Standby")
                    continue
                if self.settings.get("print_response", True):
                    print("\\nDAZI:", answer)

                if self.settings.get("speak_response", True):
                    self.status_callback("Speaking")
                    self.tts.speak(answer)

                # Microphone resumes only after TTS playback has finished.
                self.status_callback("Standby")
                time.sleep(float(self.settings.get("wait_before_listen", 0.4)))
            except Exception as error:
                print("[ENGINE ERROR]", error)
                self.status_callback("Standby")
                time.sleep(float(self.settings.get("error_retry_delay", 2.0)))
        self.stt.stop()
        self.running = False
        self.status_callback("Standby")

    def stop(self):
        self.running = False
        self.stt.stop()
        print("[ENGINE] Stop command received.")
