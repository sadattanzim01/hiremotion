"""Runs the LaTeX worker.

Usage: python -m hiremotion_workers [--check]
--check exits 0 if a worker on this queue reported healthy recently, for container health checks.
"""

import argparse
import logging
import sys

from arq.worker import check_health, run_worker

from hiremotion_workers.config import WorkerConfig
from hiremotion_workers.latex import worker_settings


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run the HireMotion LaTeX worker.")
    parser.add_argument("--check", action="store_true", help="check the worker's health and exit")
    args = parser.parse_args(argv)
    config = WorkerConfig()
    settings = worker_settings(config)
    if args.check:
        sys.exit(check_health(settings))
    logging.basicConfig(level=config.log_level)
    run_worker(settings)


if __name__ == "__main__":
    main()
