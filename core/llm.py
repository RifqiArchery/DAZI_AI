
import requests

from core.config import config
from core.conversation import ConversationMemory


class DaziLLM:

    def __init__(self):

        settings = config.get("llm")
        conversation_settings = config.get("conversation")

        if not settings["enabled"]:
            raise RuntimeError("LLM is disabled in config.json")

        self.api_url = settings["api_url"]
        self.model = settings["model"]
        self.timeout = settings["timeout"]
        self.temperature = settings["temperature"]
        self.system_prompt = settings["system_prompt"]

        # Conversation memory
        self.conversation_enabled = conversation_settings["enabled"]

        self.memory = ConversationMemory(
            max_history=conversation_settings["max_history"]
        )

        if conversation_settings["reset_on_start"]:
            self.memory.clear()

        print("[LLM] Model:", self.model)
        print("[LLM] DAZI LLM READY")

    def ask(self, prompt):

        if not prompt or not prompt.strip():
            return ""

        messages = [
            {
                "role": "system",
                "content": self.system_prompt
            }
        ]

        # Ambil riwayat percakapan
        if self.conversation_enabled:
            messages.extend(self.memory.get_history())

        messages.append({
            "role": "user",
            "content": prompt
        })

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": self.temperature
            }
        }

        try:

            print("[LLM] DAZI sedang berpikir...")

            response = requests.post(
                self.api_url,
                json=payload,
                timeout=self.timeout
            )

            response.raise_for_status()

            answer = response.json()["message"]["content"].strip()

            # Simpan percakapan
            if self.conversation_enabled:
                self.memory.add("user", prompt)
                self.memory.add("assistant", answer)

            return answer

        except requests.exceptions.ConnectionError:
            print("[LLM ERROR] Ollama tidak terhubung.")
            return "Maaf, koneksi ke sistem AI sedang terputus."

        except requests.exceptions.Timeout:
            print("[LLM ERROR] Request timeout.")
            return "Maaf, saya membutuhkan waktu lebih lama untuk berpikir."

        except Exception as error:
            print("[LLM ERROR]", error)
            return "Maaf, terjadi kesalahan pada sistem AI."

    def reset_memory(self):

        self.memory.clear()

        print("[LLM] Conversation memory cleared.")
