"""Entry point: `python -m ace_api` or `ace-api`."""

from __future__ import annotations

import logging

import uvicorn

from .config import get_settings


def _setup_logging() -> None:
    """Make our `ace_api.*` loggers visible.

    uvicorn ships its own logging config that only binds handlers to the
    `uvicorn.*` loggers, not the root logger. Without this, anything we log
    from application code (`log.info(...)` in services/routes) is silently
    dropped. We attach a StreamHandler to root at INFO so app logs show up
    alongside uvicorn's request logs.
    """
    root = logging.getLogger()
    if not root.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter(
                fmt="%(asctime)s %(levelname)-7s %(name)-22s %(message)s",
                datefmt="%H:%M:%S",
            )
        )
        root.addHandler(handler)
    root.setLevel(logging.INFO)
    logging.getLogger("ace_api").setLevel(logging.INFO)


def main() -> None:
    _setup_logging()
    s = get_settings()
    logging.getLogger("ace_api").info(
        "API starting on %s:%d  ollama=%s  timeout=%ss",
        s.api_host, s.api_port, s.ollama_base_url, s.ollama_timeout_seconds,
    )
    uvicorn.run(
        "ace_api.main:app",
        host=s.api_host,
        port=s.api_port,
        reload=False,
        log_level="info",
    )


if __name__ == "__main__":
    main()
