"""Gunicorn settings (MASTER_PROMPT Phase 14). Command-line flags override these, e.g. the systemd
unit binds to 127.0.0.1:8000 behind Nginx."""

import multiprocessing

bind = "0.0.0.0:8000"
workers = min(2 * multiprocessing.cpu_count() + 1, 4)
timeout = 30
graceful_timeout = 30
accesslog = "-"  # stdout
errorlog = "-"
