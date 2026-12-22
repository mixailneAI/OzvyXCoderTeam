"""Thread-safe synchronous EventBus. Handler errors are logged, never fatal."""

from __future__ import annotations

import logging
import threading
from collections import defaultdict
from collections.abc import Callable

log = logging.getLogger(__name__)

Handler = Callable[..., None]
WILDCARD = "*"


class EventBus:
    """on(event, handler) -> unsubscribe(); emit(event, **data).

    Handlers are called as handler(event=<name>, **data); `event` is reserved.
    WILDCARD subscribers receive every event.
    """

    def __init__(self) -> None:
        self._handlers: dict[str, list[Handler]] = defaultdict(list)
        self._lock = threading.Lock()

    def on(self, event: str, handler: Handler) -> Callable[[], None]:
        with self._lock:
            self._handlers[event].append(handler)

        def off() -> None:
            with self._lock:
                if handler in self._handlers[event]:
                    self._handlers[event].remove(handler)

        return off

    def emit(self, event: str, **data: object) -> None:
        with self._lock:
            targets = [*self._handlers.get(event, ()), *self._handlers.get(WILDCARD, ())]
        for handler in targets:
            try:
                handler(event=event, **data)
            except Exception:
                log.exception("event handler failed (event=%r)", event)
