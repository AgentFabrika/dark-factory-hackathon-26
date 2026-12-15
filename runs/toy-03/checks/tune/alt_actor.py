import queue
import threading


class ActorCounter:
    def __init__(self, initial: int = 0) -> None:
        self._queue = queue.Queue()
        self._value = initial
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self) -> None:
        while True:
            kind, argument, done, box = self._queue.get()
            if kind == "stop":
                done.set()
                return
            if kind == "get":
                box.append(self._value)
            elif kind == "increment":
                self._value += 1
                box.append(self._value)
            elif kind == "reset":
                self._value = argument
            done.set()

    def _submit(self, kind: str, argument=None):
        done = threading.Event()
        box = []
        self._queue.put((kind, argument, done, box))
        done.wait()
        return box[0] if box else None

    def get(self) -> int:
        return self._submit("get")

    def increment(self) -> int:
        return self._submit("increment")

    def reset(self, value: int) -> None:
        self._submit("reset", value)

    def close(self) -> None:
        done = threading.Event()
        self._queue.put(("stop", None, done, []))
        done.wait()
        self._thread.join()
