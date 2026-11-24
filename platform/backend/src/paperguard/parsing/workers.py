"""Bounded parser process pool with a sequential fallback under memory pressure."""
import logging
import os
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool

logger = logging.getLogger(__name__)


def warm_parser(_):
    from . import document  # noqa: F401
    return os.getpid()


def create_parse_pool(workers: int, *, executor_factory=ProcessPoolExecutor):
    workers = int(workers)
    if workers < 0:
        raise ValueError("parsing.workers must be zero or positive")
    if workers <= 1:
        return None
    pool = None
    try:
        pool = executor_factory(max_workers=workers)
        list(pool.map(warm_parser, range(workers)))
        return pool
    except (BrokenProcessPool, MemoryError, OSError):
        if pool is not None:
            pool.shutdown(wait=True, cancel_futures=True)
        logger.warning("PDF parser workers could not start; continuing with sequential parsing.", exc_info=True)
        return None
