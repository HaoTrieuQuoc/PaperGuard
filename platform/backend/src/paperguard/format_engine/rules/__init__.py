"""Every module registers its rules with @rule on import; the order here is the order in the report."""
from . import page, front, sections, captions, equations, typography, references, writing  # noqa: F401
