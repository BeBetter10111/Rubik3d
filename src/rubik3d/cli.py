"""Command line, logging and last-resort error handling."""

from __future__ import annotations

import argparse
import logging
import logging.handlers
import sys
import tempfile
from pathlib import Path

from .dialogs import show_error
from .storage import user_data_dir
from .ui import strings as tr


def _setup_logging(directory: Path, debug: bool) -> Path:
    path = directory / "rubik3d.log"
    handlers: list[logging.Handler] = []
    if sys.stderr is not None:
        handlers.append(logging.StreamHandler())
    try:
        directory.mkdir(parents=True, exist_ok=True)
        handlers.append(
            logging.handlers.RotatingFileHandler(
                path, maxBytes=1_000_000, backupCount=2, encoding="utf-8"
            )
        )
    except OSError:
        pass  # play without a log rather than not at all
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=handlers or [logging.NullHandler()],
        force=True,
    )
    # PyOpenGL logs every call at DEBUG; only errors matter here.
    logging.getLogger("OpenGL").setLevel(logging.WARNING)
    if debug:
        logging.info("Debug mode, Python %s", sys.version)
    return path


def run(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="rubik3d")
    parser.add_argument("--debug", action="store_true", help="check GL errors and show FPS")
    parser.add_argument("--smoke-test", metavar="PATH.png", type=Path, help="self-test and exit")
    args = parser.parse_args(argv)

    # Must be set before OpenGL.GL is imported anywhere.
    import OpenGL

    OpenGL.ERROR_CHECKING = args.debug or args.smoke_test is not None

    if args.smoke_test is not None:
        with tempfile.TemporaryDirectory(prefix="rubik3d-smoke-") as directory:
            _setup_logging(Path(directory), args.debug)
            try:
                from .app import smoke_test

                smoke_test(Path(directory), args.smoke_test)
                return 0
            except Exception:
                logging.exception("Smoke test failed")
                # No console in the packaged app: leave the reason next to the image.
                import traceback

                try:
                    args.smoke_test.with_suffix(".error.txt").write_text(
                        traceback.format_exc(), encoding="utf-8"
                    )
                except OSError:
                    pass
                return 1
            finally:
                logging.shutdown()  # releases the log file so the directory can be removed

    directory = user_data_dir()
    log_path = _setup_logging(directory, args.debug)
    try:
        from .app import App, OpenGLUnavailable

        try:
            app = App(directory, debug=args.debug)
        except OpenGLUnavailable as error:
            logging.error("No usable OpenGL: %s", error)
            show_error(tr.APP_NAME, tr.NO_OPENGL.format(found=error))
            return 1
        try:
            app.run()
        finally:
            app.close()
        return 0
    except Exception:
        logging.exception("Unhandled exception")
        show_error(tr.APP_NAME, tr.CRASHED.format(path=log_path))
        return 1
