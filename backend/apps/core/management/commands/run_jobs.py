import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections

from apps.core.jobs import JOBS


class Command(BaseCommand):
    help = "Run PaniPala periodic jobs once, or every N seconds with --loop N."

    def add_arguments(self, parser):
        parser.add_argument("--loop", type=int, metavar="SECONDS", default=0,
                            help="Keep running, one pass every SECONDS (e.g. 60).")

    def run_once(self) -> None:
        for name, fn in JOBS:
            try:
                count = fn()
                self.stdout.write(f"{name}: {count}")
            except Exception as exc:  # one failing job must not stop the others
                self.stderr.write(f"{name}: ERROR {type(exc).__name__}: {exc}")

    def handle(self, *args, **options):
        interval = options["loop"]
        if interval <= 0:
            self.run_once()
            return
        self.stdout.write(f"Running jobs every {interval} s. Ctrl+C to stop.")
        try:
            while True:
                close_old_connections()
                self.run_once()
                time.sleep(interval)
        except KeyboardInterrupt:
            self.stdout.write("Stopped.")
