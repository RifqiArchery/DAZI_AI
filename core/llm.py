
import requests
from core.conversation import ConversationMemory

class DaziLLM:

    def __init__(self):
        self.api_url = "http://127.0.0.1:11434/api/chat"
        self.model = "dazi:latest"

        self.memory = ConversationMemory(max_history=10)

        self.system_prompt = """
        Kamu adalah DAZI AI, robot asisten interaktif.
        - Gunakan bahasa Indonesia.
        - Ramah dan sopan.
        - Jawab secara natural.
        - Ingat konteks percakapan sebelumnya.
        """

    def ask(self, prompt):

        messages = [
            {
                "role": "system",
                "content": self.system_prompt
            }
        ]

        messages.extend(self.memory.get_history())

        messages.append({
            "role": "user",
            "content": prompt
        })

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False
        }

        try:
            response = requests.post(
                self.api_url,
                json=payload,
                timeout=120
            )

            response.raise_for_status()

            answer = response.json()["message"]["content"].strip()

            self.memory.add("user", prompt)
            self.memory.add("assistant", answer)

            return answer

        except Exception as e:
            print("LLM ERROR:", e)
            return "Maaf, terjadi kesalahan pada sistem AI."

    def reset_memory(self):
        self.memory.clear()
