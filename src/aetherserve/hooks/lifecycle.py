"""A small publish/subscribe hook system for server and tool-call
lifecycle events.

AetherServe fires these events itself (see
:class:`aetherserve.core.wrapper.AetherServer`); this module just owns the
registration and dispatch mechanics so the wrapper stays focused on
orchestration.
"""

from __future__ import annotations

import logging
from typing import Any, Callable

logger = logging.getLogger(__name__)

Hook = Callable[..., None]


class LifecycleHooks:
    """Registers and dispatches callbacks for named lifecycle events.

    Supported event names (by convention, AetherServe does not restrict
    this list): ``"startup"``, ``"shutdown"``, ``"before_tool_call"``,
    ``"after_tool_call"``, ``"tool_call_error"``.
    """

    def __init__(self) -> None:
        self._hooks: dict[str, list[Hook]] = {}

    def on(self, event: str) -> Callable[[Hook], Hook]:
        """Decorator form of :meth:`register`.

        Example:
            >>> hooks = LifecycleHooks()
            >>> @hooks.on("startup")
            ... def _warm_cache() -> None:
            ...     ...
        """

        def decorator(fn: Hook) -> Hook:
            self.register(event, fn)
            return fn

        return decorator

    def register(self, event: str, hook: Hook) -> None:
        self._hooks.setdefault(event, []).append(hook)

    def dispatch(self, event: str, *args: Any, **kwargs: Any) -> None:
        """Call every hook registered for ``event`` in registration order.

        A hook raising an exception is logged and does not prevent the
        remaining hooks for the same event from running, since a broken
        metrics callback should never be able to take down a tool call.
        """

        for hook in self._hooks.get(event, ()):
            try:
                hook(*args, **kwargs)
            except Exception:  # noqa: BLE001 - isolate hook failures
                logger.exception("lifecycle hook for event '%s' raised", event)
