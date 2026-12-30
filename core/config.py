
import json
from pathlib import Path


class DaziConfig:

    def __init__(self):
        self.config_path = Path(__file__).resolve().parent.parent / "config.json"
        self.data = {}
        self.load()

    def load(self):
        try:
            with open(self.config_path, "r", encoding="utf-8") as file:
                self.data = json.load(file)

            print("[CONFIG] Configuration loaded.")

        except FileNotFoundError:
            raise FileNotFoundError(
                f"Config file not found: {self.config_path}"
            )

        except json.JSONDecodeError as error:
            raise ValueError(f"Invalid config.json: {error}")

    def get(self, key, default=None):
        value = self.data

        for part in key.split("."):
            if not isinstance(value, dict):
                return default

            value = value.get(part)

            if value is None:
                return default

        return value

    def reload(self):
        self.load()


config = DaziConfig()
