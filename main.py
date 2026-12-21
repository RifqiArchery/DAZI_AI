
from core.llm import DaziLLM

ai = DaziLLM()

print("=== DAZI AI ===")
print("Sistem siap!")

while True:
    prompt = input("\nAnda: ")

    if prompt.lower() in ["exit", "keluar"]:
        break

    if not prompt.strip():
        continue

    print("\nDAZI:", ai.ask(prompt))
