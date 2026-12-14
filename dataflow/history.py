class History:
    """Bounded snapshot history; callers treat dataframes as immutable."""
    def __init__(self, limit=10):
        self.limit=limit
        self.past=[]
        self.future=[]

    def record(self, frame):
        self.past.append(frame)
        self.past=self.past[-self.limit:]
        self.future.clear()

    def undo(self, current):
        if not self.past: return current
        self.future.append(current)
        return self.past.pop()

    def redo(self, current):
        if not self.future: return current
        self.past.append(current)
        return self.future.pop()
