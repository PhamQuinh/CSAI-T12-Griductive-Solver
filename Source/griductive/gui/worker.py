"""One background computation, with all Tk scheduling/delivery on its owner thread."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from queue import Empty, SimpleQueue
from threading import Event, Thread, get_ident
import tkinter as tk
from typing import Generic, TypeVar

from griductive.core.errors import InvalidActionError


T = TypeVar("T")


@dataclass(frozen=True)
class _Generation:
    number: int
    retired: Event = field(default_factory=Event)


class SessionIterator(Iterator[T]):
    """Refuse to advance a retired iterator, including after loading another controller."""

    def __init__(self, iterator: Iterator[T], generation: _Generation) -> None:
        self._iterator = iterator
        self._generation = generation

    def __next__(self) -> T:
        if self._generation.retired.is_set():
            raise InvalidActionError("Session changed; discard the old iterator")
        return next(self._iterator)


@dataclass(frozen=True)
class Completion(Generic[T]):
    value: T | None = None
    error: BaseException | None = None


def _compute(operation: Callable[[], T], results: SimpleQueue,
             generation: _Generation) -> None:
    """Worker entry point: no Tk object, UI callback, scheduler or widget access."""
    try:
        if generation.retired.is_set():
            outcome = Completion()
        else:
            outcome = Completion(value=operation())
    except BaseException as error:
        # Even a task terminating via SystemExit must release the busy state.
        outcome = Completion(error=error)
    results.put((generation, outcome))


class TkJobRunner:
    """Control methods run on the Tk owner thread; only `_compute` runs elsewhere.

    Invalidating drops delivery, not a running backend call. Remain busy until
    that call settles so a reset cannot race with a mutating Engine operation.
    Closing never joins a slow thread; the daemon can only finish into its queue.
    """

    def __init__(self, root: tk.Misc, on_busy_changed: Callable[[bool], None],
                 *, poll_ms: int = 20) -> None:
        self._root = root
        self._owner = get_ident()
        self._on_busy_changed = on_busy_changed
        self._poll_ms = poll_ms
        self._generation = _Generation(0)
        self._results: SimpleQueue = SimpleQueue()
        self._active: _Generation | None = None
        self._deliver: Callable[[Completion], None] | None = None
        self._after_id: str | None = None
        self._closed = False

    def assert_owner(self) -> None:
        if get_ident() != self._owner:
            raise RuntimeError("GUI lifecycle methods must run on the Tk owner thread")

    @property
    def generation(self) -> int:
        self.assert_owner()
        return self._generation.number

    @property
    def busy(self) -> bool:
        self.assert_owner()
        return self._active is not None

    def invalidate(self) -> int:
        self.assert_owner()
        self._generation.retired.set()
        self._generation = _Generation(self._generation.number + 1)
        self._deliver = None
        return self._generation.number

    def bind_iterator(self, iterator: Iterator[T]) -> SessionIterator[T]:
        self.assert_owner()
        if self._closed:
            raise InvalidActionError("The window is closed")
        return SessionIterator(iterator, self._generation)

    def start(self, operation: Callable[[], T],
              deliver: Callable[[Completion[T]], None]) -> bool:
        self.assert_owner()
        if self._closed or self.busy:
            return False
        generation = self._generation
        self._active = generation
        self._deliver = deliver
        self._on_busy_changed(True)
        try:
            # The thread receives only computation and queue data, never `self`.
            Thread(target=_compute, args=(operation, self._results, generation),
                   name="griductive-computation", daemon=True).start()
        except Exception:
            self._active = None
            self._deliver = None
            self._on_busy_changed(False)
            raise
        self._after_id = self._root.after(self._poll_ms, self._poll)
        return True

    def _poll(self) -> None:
        self.assert_owner()
        self._after_id = None
        if self._closed:
            return
        try:
            generation, outcome = self._results.get_nowait()
        except Empty:
            self._after_id = self._root.after(self._poll_ms, self._poll)
            return
        deliver = self._deliver
        self._deliver = None
        self._active = None
        self._on_busy_changed(False)
        if not self._closed and generation is self._generation and deliver is not None:
            deliver(outcome)

    def close(self) -> None:
        self.assert_owner()
        if self._closed:
            return
        self._closed = True
        self.invalidate()
        self._active = None
        self._on_busy_changed = lambda _busy: None
        if self._after_id is not None:
            self._root.after_cancel(self._after_id)
            self._after_id = None
