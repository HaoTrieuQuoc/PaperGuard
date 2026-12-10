import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
sys.path.insert(0, str(ROOT / "src"))

CHECKPOINT = REPO / "research/layoutnet/outputs/kaggle_runs/v1_pg-p2-pglayoutnet/p2_pglayoutnet/final"
SAMPLE_PDF = REPO / "research/datasets/LNCS_Springer/978-3-031-04083-2_11.pdf"      # 22-page LNCS chapter
SAMPLE_PDF_2 = REPO / "research/datasets/LNCS_Springer/978-3-031-26387-3_14.pdf"    # 17-page conference paper, has tables


@pytest.fixture(autouse=True)
def _reset_llm_slot_health():
    """LLM key cooldowns are process-wide; keep tests independent of each other."""
    yield
    try:
        from paperguard.memory.explainer import reset_slot_health
    except ImportError:
        return
    reset_slot_health()


@pytest.fixture(scope="session")
def engine():
    if not CHECKPOINT.exists():
        pytest.skip("LayoutNet checkpoint not available")
    from paperguard.layout.engine import LayoutEngine

    return LayoutEngine(str(CHECKPOINT))


@pytest.fixture(scope="session")
def standard_template():
    from paperguard.format_engine.core import load_template

    return load_template(ROOT / "configs/templates/springer_lncs.yaml")


@pytest.fixture(scope="session")
def template(standard_template):
    """Strict mode: every rule runs and is scored, so each rule's logic is tested on its own."""
    return {**standard_template, "mode": "strict"}


def need(path):
    if not path.exists():
        pytest.skip(f"{path.name} not available")
    return path
