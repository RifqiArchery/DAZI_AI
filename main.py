
from core.llm import DaziLLM


def main():

    print("=" * 40)
    print("       DAZI AI ENGINE")
    print("=" * 40)

    ai = DaziLLM()

    print("DAZI AI READY")
    print("Ketik 'exit' untuk keluar")

    while True:

        prompt = input("\nAnda: ")

        if prompt.lower() in ["exit", "quit", "keluar"]:
            break

        if not prompt.strip():
            continue

        print("\nDAZI sedang berpikir...")

        answer = ai.ask(prompt)

        print("\nDAZI:", answer)

    print("\nDAZI AI STOPPED")


if __name__ == "__main__":
    main()
