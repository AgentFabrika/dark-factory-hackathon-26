import threading


class Counter:
    def __init__(self, initial: int = 0) -> None:
        self._lock = threading.Lock()
        self._value = initial

    def get(self) -> int:
        with self._lock:
            return self._value

    def increment(self, by: int = 1) -> int:
        if isinstance(by, bool) or not isinstance(by, int):
            raise TypeError("by must be an integer")
        if by < 1:
            raise ValueError("by must be at least 1")
        with self._lock:
            self._value += by
            return self._value

    def reset(self, value: int) -> None:
        with self._lock:
            self._value = value
