"""PaperGuard: Document AI platform for checking scientific papers."""
# Set native math defaults before NumPy/SciPy/Torch are imported, including in spawned workers.
# Explicit environment settings still win.
import os as _os
for _name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    _os.environ.setdefault(_name, "1")
del _name, _os

__version__ = "0.1.0"
