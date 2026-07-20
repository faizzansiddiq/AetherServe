"""Command-line interface for AetherServe.

Usage:
    aetherserve run <module_path>:<attribute>
    aetherserve metrics-preview

The ``run`` subcommand imports ``<module_path>``, looks up ``<attribute>``
(expected to be an :class:`~aetherserve.core.wrapper.AetherServer`
instance), and calls its ``.run()`` method — analogous to how ``uvicorn``
or ``gunicorn`` locate a WSGI/ASGI app.
"""

from __future__ import annotations

import argparse
import importlib
import sys

from aetherserve import AetherServer, __version__


def _load_server(target: str) -> AetherServer:
    if ":" not in target:
        raise SystemExit(
            f"invalid target {target!r}; expected '<module_path>:<attribute>' "
            "e.g. 'myapp.server:server'"
        )
    module_path, _, attribute = target.partition(":")
    module = importlib.import_module(module_path)
    try:
        server = getattr(module, attribute)
    except AttributeError as exc:
        raise SystemExit(f"module {module_path!r} has no attribute {attribute!r}") from exc

    if not isinstance(server, AetherServer):
        raise SystemExit(
            f"{target!r} resolved to {type(server).__name__}, expected an AetherServer instance"
        )
    return server


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="aetherserve", description="AetherServe CLI")
    parser.add_argument("--version", action="version", version=f"aetherserve {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Run an AetherServer instance")
    run_parser.add_argument(
        "target", help="Import target in '<module_path>:<attribute>' form"
    )

    args = parser.parse_args(argv)

    if args.command == "run":
        server = _load_server(args.target)
        server.run()
        return 0

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
