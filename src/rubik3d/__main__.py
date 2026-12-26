"""Entry point. Graphics imports stay inside main(): the solver process re-imports this file."""

from __future__ import annotations

import multiprocessing
import sys


def main() -> int:
    from rubik3d.cli import run

    return run(sys.argv[1:])


if __name__ == "__main__":
    multiprocessing.freeze_support()
    sys.exit(main())
