
import requests


class DaziLLM:

    def __init__(self):

        self.api_url = "http://127.0.0.1:11434/api/generate"
        self.model = "dazi:latest"

        self.system_prompt = """
        Kamu adalah DAZI AI, robot asisten interaktif.

        Karakter:
        - Ramah dan sopan.
        - Cerdas dan responsif.
        - Menggunakan bahasa Indonesia.
        - Jawaban natural seperti manusia.
        - Tidak terlalu panjang kecuali diperlukan.
        """

    def ask(self, prompt):

        payload = {
            "model": self.model,
            "system": self.system_prompt,
            "prompt": prompt,
            "stream": False
        }

        try:

            response = requests.post(
                self.api_url,
                json=payload,
                timeout=120
            )

            response.raise_for_status()

            result = response.json()

            return result["response"].strip()

        except requests.exceptions.ConnectionError:
            return "Maaf, koneksi ke Ollama terputus."

        except requests.exceptions.Timeout:
            return "Maaf, proses berpikir saya membutuhkan waktu lebih lama."

        except Exception as e:
            print("LLM ERROR:", e)
            return "Maaf, terjadi kesalahan pada sistem AI."
