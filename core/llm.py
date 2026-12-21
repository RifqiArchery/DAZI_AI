
import requests

class DaziLLM:
    def __init__(self):
        self.api_url = "http://127.0.0.1:11434/api/generate"
        self.model = "dazi:latest"

    def ask(self, prompt):
        payload = {
            "model": self.model,
            "prompt": prompt,
            "system": "Kamu adalah DAZI AI, asisten robot yang ramah dan menggunakan bahasa Indonesia.",
            "stream": False
        }

        try:
            response = requests.post(
                self.api_url,
                json=payload,
                timeout=120
            )
            response.raise_for_status()
            return response.json()["response"].strip()

        except Exception as e:
            print("ERROR:", e)
            return "Maaf, terjadi kesalahan."
