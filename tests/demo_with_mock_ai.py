"""
OFFLINE DEMO / UI TESTING ONLY.

Runs the real NutriScan app, but replaces the Groq call with label values that were transcribed by
hand from the 8 sample label photographs (tests/mock_labels.py), and replaces Tesseract with a stub,
so you can see the complete Smart Basket flow without a GROQ_API_KEY.

    python tests/demo_with_mock_ai.py            # then open http://127.0.0.1:5055/basket

For the real thing, run  python appupdate8.py  with GROQ_API_KEY set.
"""
import hashlib
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
os.environ.setdefault("GROQ_API_KEY", "demo-mode")

import appupdate8          # noqa: E402
import smart_basket as sb  # noqa: E402
from mock_labels import MOCK  # noqa: E402

sb._S["cache_dir"] = tempfile.mkdtemp(prefix="nutriscan_demo_cache_")
sb._cache_memo["data"] = None

signature = {}
for pid, product in sb.load_dataset(force=True)["products"].items():
    signature[hashlib.md5(sb._read_label_image(product["_nutrition_path"]).tobytes()).hexdigest()] = pid


fail_once = {x for x in os.environ.get("DEMO_FAIL_ONCE", "").split(",") if x}   # e.g. DEMO_FAIL_ONCE=ghee tests retry


def demo_groq(frame):
    pid = signature[hashlib.md5(frame.tobytes()).hexdigest()]
    if pid in fail_once:
        fail_once.discard(pid)
        raise RuntimeError("Groq API error (503): simulated outage")
    m = MOCK[pid]
    return {"product_name": "", "serving_size": m["serving_size"], "rows": m["rows"],
            "recognized_text": m["recognized_text"], "category": {}, "notes": ""}


appupdate8.analyze_with_groq = demo_groq
appupdate8.run_ocr = lambda frame: "NUTRITIONAL INFORMATION"

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5055"))
    print("\n*** DEMO MODE: label values are pre-transcribed, not read live by Groq/Tesseract ***\n")
    appupdate8.app.run(host="127.0.0.1", port=port, debug=False, threaded=True)
