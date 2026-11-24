"""Startup must survive a parser worker terminated by BLAS memory allocation failure."""
from concurrent.futures.process import BrokenProcessPool
import os
import subprocess
import sys
from pathlib import Path

import pytest

from paperguard.parsing.workers import create_parse_pool


def test_single_worker_does_not_spawn_processes():
    def forbidden(**kwargs):
        raise AssertionError("must not spawn")
    assert create_parse_pool(1, executor_factory=forbidden) is None
    assert create_parse_pool(0, executor_factory=forbidden) is None


@pytest.mark.parametrize("failure", [BrokenProcessPool("OpenBLAS worker died"), MemoryError(), OSError()])
def test_startup_falls_back_when_worker_allocation_fails(failure):
    class Pool:
        closed = False
        def map(self, *args):
            raise failure
        def shutdown(self, **kwargs):
            self.closed = True
    pool = Pool()
    assert create_parse_pool(4, executor_factory=lambda **kw: pool) is None
    assert pool.closed


def test_healthy_pool_is_preserved():
    class Pool:
        def map(self, *args):
            return [1, 2]
    pool = Pool()
    assert create_parse_pool(2, executor_factory=lambda **kw: pool) is pool


def test_native_thread_limits_are_applied_before_numeric_imports():
    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
    keys = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")
    for key in keys:
        env.pop(key, None)
    code = "import os,paperguard; assert all(os.environ[k]=='1' for k in " + repr(keys) + ")"
    subprocess.run([sys.executable, "-c", code], env=env, check=True, timeout=15)
    env["OPENBLAS_NUM_THREADS"] = "2"
    subprocess.run([sys.executable, "-c", "import os,paperguard; assert os.environ['OPENBLAS_NUM_THREADS']=='2'"],
                   env=env, check=True, timeout=15)
