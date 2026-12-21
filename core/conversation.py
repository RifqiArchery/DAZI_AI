
class ConversationMemory:

    def __init__(self, max_history=10):
        self.history = []
        self.max_history = max_history

    def add(self, role, content):
        self.history.append({
            "role": role,
            "content": content
        })

        # Batasi jumlah pesan
        self.history = self.history[-self.max_history:]

    def get_history(self):
        return self.history

    def clear(self):
        self.history = []
