# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "bgt",
#     "watchfiles",
#     "attrs"
# ]
# ///
"""
Print the changes in a directory until you press Ctrl-C.
Usage: uv run watch_dir.py DIRECTORY
"""

import argparse
import threading
import time

from pathlib import Path

import attrs
import structlog
import watchfiles

from watchfiles.main import FileChange

import bgt


logger = structlog.get_logger()


def watcher(path: Path, *args, **kwargs):
    """
    Stream factories can be wrapped/decorated functions
    This allows for customization and configuration of the stream source
    """

    def inner(stop: threading.Event):
        """
        Yield the changes in *path* until *stop* is set.
        """
        # Don't yield before the watcher runs. If it can't start, the supervisor
        # would see a completed work unit, reset its backoff, and restart the
        # stream in a tight loop.
        #
        # watchfiles checks *stop* every 50 ms, so a stop takes effect quickly.
        # With *yield_on_timeout*, it also yields an empty set after 5 seconds
        # without changes. So a quiet but healthy stream doesn't look stuck.
        for batch in watchfiles.watch(
            path,
            *args,
            yield_on_timeout=True,
            stop_event=stop,
            **kwargs,
        ):
            yield batch

    return inner


@attrs.define
class Watcher:
    """Stream factories can also be classes"""

    path: Path = attrs.field(converter=Path)
    timeout: int = 5000

    def __call__(self, stop: threading.Event):
        return watchfiles.watch(
            self.path,
            rust_timeout=self.timeout,
            yield_on_timeout=True,
            stop_event=stop,
        )


def handler(changes: set[FileChange]):
    """
    The stream `do_work` consumes the item(s) yielded by the stream.
    The function should accept and be able to handle "empty" yields from the stream (i.e. empty list)
    """
    for change, changed_path in sorted(changes):
        print(f"{change.name:>8}: {changed_path}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Print the changes in a directory until you press Ctrl-C."
    )
    parser.add_argument("directory", type=Path, help="The directory to watch.")
    args = parser.parse_args()
    if not args.directory.is_dir():
        parser.error(f"not a directory: {args.directory}")
    with bgt.SupervisedService.start_stream(
        watcher(args.directory), handler, name="watch-dir"
    ):
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            logger.info("shutting down")


if __name__ == "__main__":
    main()
