"""Entry point: `python -m ace_collector` or `ace-collector`."""

from __future__ import annotations

import argparse
import sys

from rich.console import Console

from .collector import Collector
from .config import Config
from .shared_memory import SharedMemoryNotAvailable

console = Console()


def main() -> int:
    parser = argparse.ArgumentParser(prog="ace-collector")
    parser.add_argument(
        "--sample-rate", type=int, default=None, help="Override sample rate in Hz (default 25)"
    )
    args = parser.parse_args()

    cfg = Config.from_env()
    if args.sample_rate:
        cfg = Config(
            database_url=cfg.database_url,
            sample_rate_hz=args.sample_rate,
            min_speed_kmh=cfg.min_speed_kmh,
            log_dir=cfg.log_dir,
        )

    try:
        Collector(cfg).run()
    except SharedMemoryNotAvailable as exc:
        console.print(f"[bold red]{exc}[/]")
        return 2
    except KeyboardInterrupt:
        return 0
    except Exception as exc:  # noqa: BLE001
        console.print(f"[bold red]Fatal:[/] {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
