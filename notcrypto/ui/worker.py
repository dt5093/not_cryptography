"""Run slow work (scrambling a big file, hashing a master key) off the GUI thread."""

from __future__ import annotations

from typing import Callable, TypeVar

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

T = TypeVar("T")
_alive: set["_Relay"] = set()


class _Relay(QObject):
    # Emitted from the worker thread; Qt queues them so the callbacks run on the GUI thread.
    done = Signal(object)
    failed = Signal(object)


class _Job(QRunnable):
    def __init__(self, fn: Callable[[], object], relay: _Relay) -> None:
        super().__init__()
        self.fn, self.relay = fn, relay

    def run(self) -> None:
        try:
            result = self.fn()
        except Exception as e:  # noqa: BLE001 - handed to on_error
            self.relay.failed.emit(e)
        else:
            self.relay.done.emit(result)


def run_in_thread(fn: Callable[[], T], on_done: Callable[[T], None],
                  on_error: Callable[[Exception], None]) -> None:
    relay = _Relay()
    _alive.add(relay)

    def finish(callback, value) -> None:
        _alive.discard(relay)
        relay.deleteLater()
        callback(value)

    relay.done.connect(lambda r: finish(on_done, r))
    relay.failed.connect(lambda e: finish(on_error, e))
    QThreadPool.globalInstance().start(_Job(fn, relay))
