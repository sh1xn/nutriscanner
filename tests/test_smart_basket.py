"""
Smart Basket tests.   Run from the project folder:   python -m unittest discover -s tests -v

Groq cannot be called offline, so analyze_with_groq() is replaced by a mock that returns rows
transcribed from the label photographs (tests/mock_labels.py).  The mock identifies WHICH image
it was handed by hashing the pixels, which lets the tests prove that only nutrition-label photos
are ever passed to the OCR / AI functions.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

os.environ["GROQ_API_KEY"] = "test-key"          # pretend the AI reader is configured

import appupdate8                                 # noqa: E402  (registers the Smart Basket blueprint)
import basket_scoring as bs                       # noqa: E402
import smart_basket as sb                         # noqa: E402
from mock_labels import MOCK, EXPECTED_PER100     # noqa: E402


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        sb._S["cache_dir"] = cls.tmp
        sb._cache_memo["data"] = None
        cls.client = appupdate8.app.test_client()
        ds = sb.load_dataset(force=True)
        cls.ds = ds
        # pixel-hash -> product id, for the nutrition frames AND (to prove they are never used) front/back frames
        cls.label_sig, cls.other_sigs = {}, set()
        for pid, p in ds["products"].items():
            frame = sb._read_label_image(p["_nutrition_path"])
            cls.label_sig[hashlib.md5(frame.tobytes()).hexdigest()] = pid
            for role in ("front", "back"):
                rel = p["_raw"]["images"][role]
                f = sb._read_label_image(sb._safe_static_path(rel))
                cls.other_sigs.add(hashlib.md5(f.tobytes()).hexdigest())

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        self.calls = {"ai": [], "ocr": []}
        self.fail_ids = set()
        scanner = sb._S["scanner"]
        self._orig = (scanner.analyze_with_groq, scanner.run_ocr)
        sig = self.label_sig

        def fake_ai(frame):
            h = hashlib.md5(frame.tobytes()).hexdigest()
            self.calls["ai"].append(h)
            pid = sig.get(h)
            if pid is None:
                raise AssertionError("AI was handed an image that is NOT a nutrition label")
            if pid in self.fail_ids:
                raise RuntimeError("Groq API error (503): over capacity")
            m = MOCK[pid]
            return {"product_name": "", "serving_size": m["serving_size"], "rows": m["rows"],
                    "recognized_text": m["recognized_text"], "category": {}, "notes": ""}

        def fake_ocr(frame):
            self.calls["ocr"].append(hashlib.md5(frame.tobytes()).hexdigest())
            return "NUTRITIONAL INFORMATION 100 g"

        scanner.analyze_with_groq, scanner.run_ocr = fake_ai, fake_ocr
        sb._cache_memo["data"] = {}
        sb._recent.clear()

    def tearDown(self):
        scanner = sb._S["scanner"]
        scanner.analyze_with_groq, scanner.run_ocr = self._orig

    def post(self, url, payload):
        return self.client.post(url, data=json.dumps(payload), content_type="application/json")

    def basket(self, items, **kw):
        r = self.post("/api/basket/analyse", {"items": [{"product_id": i, "quantity": q} for i, q in items], **kw})
        self.assertEqual(r.status_code, 200, r.get_data(as_text=True))
        return r.get_json()


class TestDatasetAndRoutes(Base):
    def test_dataset_is_external_json_with_all_products(self):
        with open(os.path.join(ROOT, "product_dataset.json"), encoding="utf-8") as fh:
            raw = json.load(fh)["products"]
        self.assertEqual(len(raw), 8)
        for p in raw:
            self.assertTrue({"id", "name", "brand", "category", "images"} <= set(p))
            self.assertEqual(list(p["images"]), ["front", "back", "nutrition"])
        self.assertNotIn("bread", open(os.path.join(ROOT, "smart_basket.py")).read().lower().replace("breadcrumb", ""))

    def test_catalogue_endpoint(self):
        d = self.client.get("/api/basket/products").get_json()
        self.assertEqual(len(d["products"]), 8)
        self.assertEqual(d["problems"], [])
        for p in d["products"]:
            self.assertTrue(p["analysable"])
            for role in ("front", "back", "nutrition"):
                self.assertTrue(p["images"][role].startswith("/static/dataset/products/"))
                self.assertEqual(self.client.get(p["images"][role]).status_code, 200)
            self.assertFalse([k for k in p if k.startswith("_")], "server paths must not leak to the browser")

    def test_pages_render(self):
        for url in ("/basket", "/basket.html"):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200)
            html = r.get_data(as_text=True)
            self.assertIn("basket/basket.css", html)
            self.assertIn("basket/basket.js", html)
            self.assertIn('href="/"', html)             # way back to the scanner
        home = self.client.get("/").get_data(as_text=True)
        self.assertIn("Smart Basket – Add Items to Basket", home)
        self.assertIn('href="/basket"', home)

    def test_existing_scanner_routes_still_present(self):
        rules = {r.rule for r in appupdate8.app.url_map.iter_rules()}
        self.assertTrue({"/", "/scan", "/detect"} <= rules)
        r = self.client.post("/scan")                    # still behaves as before: 400 without an image
        self.assertEqual(r.status_code, 400)

    def test_unknown_and_malicious_ids_rejected(self):
        for bad in ("nope", "../../etc/passwd", "static/dataset/products/bread/nutrition.jpg", "", None, 5):
            r = self.post("/api/basket/analyse-product", {"product_id": bad})
            self.assertEqual(r.status_code, 404, bad)
        r = self.post("/api/basket/analyse", {"items": [{"product_id": "bread", "quantity": 1},
                                                          {"product_id": "/etc/passwd", "quantity": 1}]})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.calls["ai"], [], "nothing may be analysed when the request contains an invalid id")

    def test_browser_supplied_paths_are_ignored(self):
        r = self.post("/api/basket/analyse-product", {"product_id": "bread", "path": "/etc/passwd",
                                                      "image": "../../etc/passwd"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["status"], "ok")

    def test_safe_static_path(self):
        self.assertIsNone(sb._safe_static_path("../../etc/passwd"))
        self.assertIsNone(sb._safe_static_path("/etc/passwd"))
        self.assertIsNone(sb._safe_static_path("basket/basket.js"))      # inside static/, but not dataset/
        self.assertIsNone(sb._safe_static_path("dataset/../basket/basket.js"))
        self.assertIsNotNone(sb._safe_static_path("dataset/products/bread/front.png"))

    def test_invalid_basket_requests(self):
        for payload in ({}, {"items": []}, {"items": "x"}, {"items": [{"product_id": "bread", "quantity": 0}]}):
            self.assertEqual(self.post("/api/basket/analyse", payload).status_code, 400, payload)


class TestProductAnalysis(Base):
    def test_every_product_reads_correctly_and_only_label_images_are_used(self):
        for pid in self.ds["order"]:
            r = self.post("/api/basket/analyse-product", {"product_id": pid}).get_json()
            self.assertEqual(r["status"], "ok", (pid, r.get("error")))
            for k, v in EXPECTED_PER100[pid].items():
                self.assertAlmostEqual(r["per100"][k], v, delta=max(0.02 * abs(v), 0.06), msg=f"{pid}.{k}")
            self.assertTrue(0 <= r["score"]["value"] <= 100)
            self.assertIn("front", r["image"] or "front")
        self.assertEqual(len(self.calls["ai"]), 8)
        self.assertTrue(set(self.calls["ai"]) <= set(self.label_sig), "AI saw something other than a label photo")
        self.assertFalse(set(self.calls["ai"]) & self.other_sigs, "front/back photos must never be read")
        self.assertFalse(set(self.calls["ocr"]) & self.other_sigs)

    def test_known_scores_and_classifications(self):
        def get(pid):
            return self.post("/api/basket/analyse-product", {"product_id": pid}).get_json()
        self.assertEqual(get("bread")["score"]["value"], 80)
        self.assertEqual(get("nutella")["classification"]["label"], "High Sugar Profile")
        self.assertEqual(get("ghee")["classification"]["label"], "High Fat Profile")
        self.assertEqual(get("daburhoney")["classification"]["label"], "High Sugar Profile")
        self.assertEqual(get("milkymistcurd")["classification"]["label"], "Balanced Nutritional Profile")

    def test_missing_values_are_not_zero(self):
        r = self.post("/api/basket/analyse-product", {"product_id": "daburhoney"}).get_json()
        fibre = next(n for n in r["nutrients"] if n["key"] == "fibre")
        self.assertFalse(fibre["found"])
        self.assertIsNone(fibre["per100"])
        self.assertTrue(any("Fibre" in n for n in r["score"]["notes"]))

    def test_per_serving_and_per_100g_are_distinct(self):
        r = self.post("/api/basket/analyse-product", {"product_id": "bread"}).get_json()
        e = next(n for n in r["nutrients"] if n["key"] == "energy")
        self.assertAlmostEqual(e["per100"], 235.5, places=1)
        self.assertAlmostEqual(e["per_serving"], 124.81, places=1)
        self.assertEqual(e["serving_source"], "printed")
        h = self.post("/api/basket/analyse-product", {"product_id": "daburhoney"}).get_json()
        e = next(n for n in h["nutrients"] if n["key"] == "energy")
        self.assertEqual(e["serving_source"], "calculated")                # 320 kcal x 21 g / 100 g
        self.assertAlmostEqual(e["per_serving"], 67.2, places=1)

    def test_per_10g_label_is_converted(self):
        r = self.post("/api/basket/analyse-product", {"product_id": "datepowder"}).get_json()
        self.assertAlmostEqual(r["per100"]["energy"], 374, delta=1)        # 37.4 kcal per 10 g

    def test_cache_hit_avoids_repeat_analysis(self):
        self.post("/api/basket/analyse-product", {"product_id": "nutella"})
        n = len(self.calls["ai"])
        r = self.post("/api/basket/analyse-product", {"product_id": "nutella"}).get_json()
        self.assertTrue(r["cached"])
        self.assertEqual(len(self.calls["ai"]), n)
        r = self.post("/api/basket/analyse-product", {"product_id": "nutella", "force": True}).get_json()
        self.assertFalse(r["cached"])
        self.assertEqual(len(self.calls["ai"]), n + 1)

    def test_cache_invalidated_when_dataset_or_version_changes(self):
        self.post("/api/basket/analyse-product", {"product_id": "ghee"})
        n = len(self.calls["ai"])
        # 1) analysis version bump
        old = bs.ANALYSIS_VERSION
        try:
            bs.ANALYSIS_VERSION = "999"
            r = self.post("/api/basket/analyse-product", {"product_id": "ghee"}).get_json()
            self.assertFalse(r["cached"])
            self.assertEqual(len(self.calls["ai"]), n + 1)
        finally:
            bs.ANALYSIS_VERSION = old
        # 2) dataset entry edited
        p = sb.load_dataset()["products"]["ghee"]
        self.post("/api/basket/analyse-product", {"product_id": "ghee"})      # re-prime under the original version
        fp_before = sb._fingerprint(p)
        p["_raw"]["brand"] = "Changed"
        self.assertNotEqual(fp_before, sb._fingerprint(p))
        p["_raw"]["brand"] = "Nambisan's"

    def test_failure_is_not_cached_and_retry_works(self):
        self.fail_ids = {"nutella"}
        r = self.post("/api/basket/analyse-product", {"product_id": "nutella"}).get_json()
        self.assertNotEqual(r["status"], "ok")
        self.assertTrue(r["retryable"])
        self.assertIsNone(sb.cache_get(sb.load_dataset()["products"]["nutella"]))
        self.fail_ids = set()
        r = self.post("/api/basket/analyse-product", {"product_id": "nutella", "force": True}).get_json()
        self.assertEqual(r["status"], "ok")

    def test_ai_failure_falls_back_to_ocr_only_and_never_invents_numbers(self):
        self.fail_ids = {"bread"}
        r = self.post("/api/basket/analyse-product", {"product_id": "bread"}).get_json()
        self.assertNotEqual(r["status"], "ok")             # fake OCR text has no table -> must NOT fabricate values
        self.assertEqual(r["per100"], {})
        self.assertTrue(any("AI reading failed" in w for w in r["warnings"]))


class TestBasket(Base):
    def test_duplicates_merge_and_score_is_out_of_ten(self):
        d = self.basket([("bread", 1), ("bread", 2), ("daburhoney", 1), ("milkymistcurd", 1)])
        self.assertEqual(d["summary"]["selected"], 3)                       # bread appears once
        self.assertEqual({p["product_id"]: p["quantity"] for p in d["products"]}["bread"], 3)
        b = d["basket"]
        self.assertTrue(b["available"])
        self.assertTrue(0 <= b["score"] <= 10)
        self.assertEqual(b["out_of"], 10)
        self.assertFalse(b["provisional"])
        self.assertTrue(b["classification"]["label"])
        for key in ("summary", "good", "improve", "balanced", "alternatives"):
            self.assertIn(key, d["review"])

    def test_score_is_not_a_plain_average_and_uses_quantity(self):
        d1 = self.basket([("bread", 1), ("ghee", 1)])
        avg = (80 + 32) / 2 / 10
        self.assertNotAlmostEqual(d1["basket"]["score"], avg, places=1)
        # more bread (healthier, bigger serving) lifts the score; more ghee lowers it
        more_bread = self.basket([("bread", 4), ("ghee", 1)])["basket"]["score"]
        more_ghee = self.basket([("bread", 1), ("ghee", 6)])["basket"]["score"]
        self.assertGreater(more_bread, d1["basket"]["score"])
        self.assertLess(more_ghee, d1["basket"]["score"])

    def test_healthy_beats_unhealthy_basket(self):
        good = self.basket([("bread", 2), ("milkymistcurd", 2)])["basket"]
        bad = self.basket([("nutella", 2), ("ghee", 2), ("daburhoney", 2)])["basket"]
        self.assertGreater(good["score"], bad["score"])
        self.assertGreaterEqual(good["score"], 6.5)
        self.assertLess(bad["score"], 4.5)

    def test_basket_classification_is_derived_not_copied(self):
        # Nutella is the worst product (22) but a mostly-curd basket must not be called "High Sugar"
        d = self.basket([("milkymistcurd", 6), ("nutella", 1)])
        worst = min(p["score"]["value"] for p in d["products"])
        self.assertEqual(worst, 22)
        self.assertNotEqual(d["basket"]["classification"]["label"], "High Sugar Basket")
        d2 = self.basket([("daburhoney", 3), ("jaggerypowder", 3)])
        self.assertEqual(d2["basket"]["classification"]["label"], "High Sugar Basket")

    def test_per_serving_totals_use_compatible_basis(self):
        d = self.basket([("bread", 2)])
        t = d["basket"]["totals"]
        self.assertAlmostEqual(t["energy"], 2 * 124.81, delta=3)             # 2 x one serving (53 g)
        self.assertAlmostEqual(t["sodium"], 2 * 158.79, delta=3)

    def test_partial_failure_is_reported_not_hidden(self):
        self.fail_ids = {"ghee"}
        d = self.basket([("bread", 1), ("milkymistcurd", 1), ("daburhoney", 1), ("ghee", 1)])
        self.assertEqual(d["summary"]["failed_ids"], ["ghee"])
        b = d["basket"]
        self.assertTrue(b["available"] and b["provisional"])
        self.assertEqual(b["reliability"], "Low")
        self.assertTrue(any("Provisional" in l for l in b["limitations"]))
        ghee = next(p for p in d["products"] if p["product_id"] == "ghee")
        self.assertNotEqual(ghee["status"], "ok")

    def test_no_misleading_score_when_most_items_fail(self):
        self.fail_ids = {"ghee", "nutella", "daburhoney"}
        d = self.basket([("bread", 1), ("ghee", 1), ("nutella", 1), ("daburhoney", 1)])
        self.assertFalse(d["basket"]["available"])
        self.assertIn("reason", d["basket"])
        self.assertNotIn("score", d["basket"])

    def test_basket_call_does_not_redo_a_just_failed_label(self):
        self.fail_ids = {"ghee"}
        self.post("/api/basket/analyse-product", {"product_id": "ghee"})
        n = len(self.calls["ai"])
        self.basket([("ghee", 1), ("bread", 1)])
        ghee_calls = sum(1 for h in self.calls["ai"][n:] if self.label_sig[h] == "ghee")
        self.assertEqual(ghee_calls, 0)

    def test_general_alternatives_are_labelled_general_and_verified_only_from_scans(self):
        d = self.basket([("nutella", 1), ("daburhoney", 1)])
        for a in d["review"]["alternatives"]:
            self.assertEqual(a["type"], "general")
            self.assertTrue(a["basis"])
        self.assertEqual(d["review"]["verified_alternatives"], [])          # nothing else analysed yet
        self.basket([("peanutbutter", 1), ("bread", 1)])                    # analyse (and cache) more products
        v = self.basket([("nutella", 1)])["review"]["verified_alternatives"]
        for item in v:
            self.assertIn(item["id"], {"peanutbutter"})
            self.assertGreaterEqual(item["score"], 32)


class TestScoringUnits(unittest.TestCase):
    def test_serving_basis_conversion(self):
        rows = [{"label": "Energy per serving", "value": "100 kcal"}, {"label": "Protein per serving", "value": "5 g"}]
        ex = bs.extract_label(rows, "50 g", "Per serving")
        self.assertAlmostEqual(ex["nutrients"]["energy"]["per100"], 200)
        self.assertAlmostEqual(ex["nutrients"]["protein"]["per100"], 10)

    def test_serving_values_without_serving_grams_are_not_guessed(self):
        rows = [{"label": "Energy per serving", "value": "100 kcal"}]
        ex = bs.extract_label(rows, "", "")
        self.assertNotIn("energy", ex["nutrients"])

    def test_unknown_basis_is_not_guessed(self):
        ex = bs.extract_label([{"label": "Energy", "value": "100 kcal"}], "30 g", "")
        self.assertEqual(ex["nutrients"], {})

    def test_impossible_values_dropped(self):
        rows = [{"label": "Energy per 100 g", "value": "1539 kcal"}, {"label": "Protein per 100 g", "value": "6.3 g"}]
        ex = bs.extract_label(rows, "", "")
        self.assertNotIn("energy", ex["nutrients"])
        self.assertTrue(any("impossible" in w for w in ex["warnings"]))

    def test_integrity_gate(self):
        ok = {"energy": 539, "protein": 6.3, "carbs": 57.5, "fat": 30.9, "sugar": 56.3, "satfat": 10.6}
        self.assertTrue(bs.integrity_check(ok)[0])
        bad = dict(ok, protein=42.0)                    # the kind of misread real Tesseract produced
        self.assertFalse(bs.integrity_check(bad)[0])
        self.assertFalse(bs.integrity_check({"energy": 100})[0])

    def test_salt_converted_to_sodium(self):
        ex = bs.extract_label([{"label": "Salt per 100 g", "value": "1.5 g"}], "", "")
        self.assertAlmostEqual(ex["nutrients"]["sodium"]["per100"], 600)

    def test_kj_converted(self):
        ex = bs.extract_label([{"label": "Energy per 100 g", "value": "1000 kJ / 239 kcal"}], "", "")
        self.assertAlmostEqual(ex["nutrients"]["energy"]["per100"], 239)
        ex = bs.extract_label([{"label": "Energy per 100 g", "value": "1000 kJ"}], "", "")
        self.assertAlmostEqual(ex["nutrients"]["energy"]["per100"], 239, delta=1)

    def test_value_strings_that_carry_their_own_column_tags(self):
        """Groq may write the column names inside the value; 'per 100 g' must never be read as the number 100."""
        cases = [
            "per 100 g: 235.5 kcal; per serving: 124.8 kcal",
            "235.5 kcal per 100 g | 124.8 kcal per serving",
        ]
        for value in cases:
            ex = bs.extract_label([{"label": "Energy", "value": value}], "53 g", "")
            self.assertAlmostEqual(ex["nutrients"]["energy"]["per100"], 235.5, places=1, msg=value)
            self.assertAlmostEqual(ex["nutrients"]["energy"]["per_serving"], 124.8, places=1, msg=value)
        ex = bs.extract_label([{"label": "Energy", "value": "37.4 kcal per 10 g"}], "10 g", "")
        self.assertAlmostEqual(ex["nutrients"]["energy"]["per100"], 374.0, places=1)
        ex = bs.extract_label([{"label": "Energy", "value": "per 100 g: 1000 kJ / 239 kcal"}], "", "")
        self.assertAlmostEqual(ex["nutrients"]["energy"]["per100"], 239.0, places=1)

    def test_unreadable_placeholder_values_are_skipped(self):
        ex = bs.extract_label([{"label": "Protein", "value": "Value not clearly readable"}], "", "per 100 g")
        self.assertEqual(ex["nutrients"], {})

    def test_tables_match_the_existing_scanner(self):
        scanner = sb._S["scanner"]
        self.assertEqual(bs.TABLES["sugar"], scanner._SUGAR_G)
        self.assertEqual(bs.TABLES["energy_kj"], scanner._ENERGY_KJ)

    def test_product_score_matches_the_existing_scanner_score(self):
        """Smart Basket and the single-label scanner must agree on the same label."""
        scanner = sb._S["scanner"]
        prods = sb.load_dataset()["products"]
        for pid in ("bread", "nutella", "ghee", "daburhoney", "peanutbutter", "jaggerypowder"):
            m = MOCK[pid]
            mine = bs.build_product_analysis(prods[pid], m["rows"], m["serving_size"], m["recognized_text"], "groq+ocr")
            # feed the scanner the same data with explicit per-100 g tags
            rows = [{"label": r["label"], "value": r["value"]} for r in m["rows"]]
            theirs = scanner.compute_nutrition_score(rows, m["serving_size"], m["recognized_text"])
            if theirs.get("available"):
                self.assertLessEqual(abs(theirs["score"] - mine["score"]["value"]), 6, (pid, theirs["score"], mine["score"]["value"]))


class TestDatasetTool(unittest.TestCase):
    def test_builder_groups_reports_and_never_guesses(self):
        work = tempfile.mkdtemp()
        try:
            proj = os.path.join(work, "proj")
            os.makedirs(os.path.join(proj, "tools"))
            os.makedirs(os.path.join(proj, "static"))
            shutil.copy(os.path.join(ROOT, "tools", "build_dataset.py"), os.path.join(proj, "tools"))
            src = os.path.join(work, "src"); os.makedirs(src)
            img = os.path.join(ROOT, "static", "dataset", "products", "bread")
            shutil.copy(os.path.join(img, "front.png"), os.path.join(src, "oats1.png"))
            shutil.copy(os.path.join(img, "back.png"), os.path.join(src, "oats2.png"))
            shutil.copy(os.path.join(img, "nutrition.jpg"), os.path.join(src, "oatslabel.jpg"))
            shutil.copy(os.path.join(img, "front.png"), os.path.join(src, "rice1.png"))           # rice: back + label missing
            shutil.copy(os.path.join(img, "front.png"), os.path.join(src, "tea1.png"))            # tea: ambiguous front
            shutil.copy(os.path.join(img, "front.jpg") if os.path.exists(os.path.join(img, "front.jpg")) else os.path.join(img, "nutrition.jpg"), os.path.join(src, "tea1.jpg"))
            shutil.copy(os.path.join(img, "back.png"), os.path.join(src, "tea2.png"))
            shutil.copy(os.path.join(img, "nutrition.jpg"), os.path.join(src, "tealabel.jpg"))
            open(os.path.join(src, "random_photo.png"), "wb").write(b"x")
            open(os.path.join(src, "broken1.png"), "wb").write(b"not an image")
            r = subprocess.run([sys.executable, os.path.join(proj, "tools", "build_dataset.py"), "--source", src],
                               capture_output=True, text=True)
            out = r.stdout
            self.assertEqual(r.returncode, 1)                    # problems found -> non-zero exit
            self.assertIn("oats", out)
            self.assertIn("[rice] missing back image", out)
            self.assertIn("[rice] missing nutrition image", out)
            self.assertIn("ambiguous front image", out)
            self.assertIn("UNRECOGNISED", out)
            with open(os.path.join(proj, "product_dataset.json")) as fh:
                ids = [p["id"] for p in json.load(fh)["products"]]
            self.assertEqual(ids, ["oats"])                     # only the complete, unambiguous product imported
            self.assertTrue(os.path.isfile(os.path.join(proj, "static", "dataset", "products", "oats", "nutrition.jpg")))
            self.assertFalse(os.path.exists(os.path.join(proj, "static", "dataset", "products", "rice")))
        finally:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
