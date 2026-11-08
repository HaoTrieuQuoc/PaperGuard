"""Build docs/output_layoutnet_v2.html from outputs/demo_p2/predictions.json (see infer_p2_demo.py)."""
import base64
import io
import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
IMG_ROOT = ROOT.parent / "datasets" / "Dataset_800"
PRED = ROOT / "outputs/demo_p2/predictions.json"
OUT = ROOT / "docs/output_layoutnet_v2.html"

data = json.load(open(PRED, encoding="utf-8"))
for p in data["pages"]:
    img = Image.open(IMG_ROOT / p["image"]).convert("RGB")
    img.thumbnail((1100, 1700))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=82)
    p["img_b64"] = base64.b64encode(buf.getvalue()).decode()

# one real page, trimmed, as the JSON example shown in the page
ex = data["pages"][0]
example = {k: v for k, v in ex.items() if k not in ("img_b64", "blocks", "words")}
example["blocks"] = ex["blocks"][:2] + ["… (%d block nữa)" % (len(ex["blocks"]) - 2)]
example["words"] = ex["words"][:2] + ["… (%d từ nữa)" % (len(ex["words"]) - 2)]
example_json = json.dumps(example, ensure_ascii=False, indent=2)

html = (Path(__file__).with_name("p2_output_template.html").read_text(encoding="utf-8")
        .replace("/*DATA*/null", json.dumps(data, ensure_ascii=False))
        .replace("<!--EXAMPLE-->", example_json.replace("&", "&amp;").replace("<", "&lt;")))
OUT.write_text(html, encoding="utf-8")
print(OUT, f"{OUT.stat().st_size / 1e6:.2f} MB")
