"""The console shown in the GUI: a numbered ring buffer that the browser polls, mirrored to stdout and a log file."""
import threading
import time
from collections import deque


class EventLog:
    def __init__(self, maxlen=500, log_file=None):
        self._items = deque(maxlen=maxlen)
        self._lock = threading.Lock()
        self._seq = 0
        self._file = None
        if log_file:
            try:
                self._file = open(log_file, "a", encoding="utf-8", buffering=1)
            except OSError:
                self._file = None

    def __call__(self, *parts):
        msg = " ".join(str(p) for p in parts)
        stamp = time.strftime("%H:%M:%S")
        with self._lock:
            self._seq += 1
            self._items.append({"n": self._seq, "t": stamp, "msg": msg})
            if self._file:
                try:
                    self._file.write(f"{time.strftime('%Y-%m-%d')} {stamp} {msg}\n")
                except OSError:
                    pass
        try:
            print(msg, flush=True)
        except (OSError, ValueError, AttributeError):   # no console (windowed build)
            pass

    @property
    def seq(self):
        with self._lock:
            return self._seq

    def since(self, n):
        with self._lock:
            return [e for e in self._items if e["n"] > n]
