import queue

POLL_MS = 50


class UiDispatcher:
    """Run callbacks on the Tk main thread; call() is safe from any thread.

    Tk 9 never runs after() callbacks scheduled from a worker thread, so workers
    enqueue here and the main loop drains the queue.
    """

    def __init__(self, root):
        self.root = root
        self.pending = queue.Queue()
        self.root.after(POLL_MS, self.drain)

    def call(self, fn):
        self.pending.put(fn)

    def drain(self):
        try:
            while True:
                try:
                    fn = self.pending.get_nowait()
                except queue.Empty:
                    break
                fn()
        finally:
            self.root.after(POLL_MS, self.drain)
