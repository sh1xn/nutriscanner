# NutriScan Smart Basket

An Instamart-style basket added to the existing NutriScan app. Pick packaged foods, and NutriScan reads each
product's **nutrition-label photograph** (never the front/back photos), scores every product out of 100, and
gives the whole basket a health score out of 10, a classification, a review and healthier-alternative ideas.

## Run it

```bash
pip install -r requirements_groq.txt          # unchanged: Flask, opencv, numpy, pytesseract, requests
# Tesseract OCR must be installed and on PATH (same as for the existing scanner)
export GROQ_API_KEY=...                        # Windows PowerShell:  $env:GROQ_API_KEY="..."
python appupdate8.py                           # open http://127.0.0.1:5000  ->  "Smart Basket – Add Items to Basket"
```

**Set `GROQ_API_KEY`.** Groq reads the label table (exactly as in your scanner). Tesseract runs alongside it as a
fallback and as an independent cross-check. On these photographed labels, Tesseract alone was *not* reliable enough
to trust (see "OCR-only mode"), so without a key most products will be reported as "could not be read reliably".

No key? `python tests/demo_with_mock_ai.py` runs the whole UI with the label values pre-transcribed from your 8 photos
(demo only, prints a banner), at http://127.0.0.1:5055/basket.

## Files

New:

| File | Purpose |
|---|---|
| `smart_basket.py` | Flask blueprint: routes, dataset loader, cache, orchestration of your existing `run_ocr` / `analyze_with_groq` |
| `basket_scoring.py` | All the maths (pure Python): label parsing, per-100 g normalisation, product score, basket score, classification, review |
| `product_dataset.json` | The product catalogue (id, name, brand, category, 3 image paths). **No product data lives in Python** |
| `alternatives.json` | Rules for the "healthier alternatives" suggestions (edit freely, no code change) |
| `templates/basket.html` | The separate Smart Basket page |
| `static/basket/basket.css`, `static/basket/basket.js` | Its styles and behaviour |
| `static/dataset/products/<id>/front.png, back.png, nutrition.jpg` | Local copies of the photos retrieved from Google Drive |
| `tools/build_dataset.py` | Groups/validates new photos and updates the dataset |
| `basket_cache/` | Created at runtime; cached analyses (`analysis_cache.json`) |
| `tests/` | 38 unit/API tests, `mock_labels.py`, `demo_with_mock_ai.py` |

Modified: **`appupdate8.py` only, 11 added lines (2 blank), nothing removed or changed**:
a nav link, the homepage button, 3 lines of CSS for that button, and
`import smart_basket; smart_basket.register(app, scanner=...)` before `if __name__ == "__main__"`.
The scanner routes (`/`, `/scan`, `/detect`) and all OCR/Groq/scoring functions are untouched.

## The dataset

`product_dataset.json` is loaded from disk (and re-read automatically when it changes):

```json
{ "id": "bread", "name": "Brown Bread", "brand": "Elite", "category": "Bakery",
  "images": { "front": "dataset/products/bread/front.png",
              "back": "dataset/products/bread/back.png",
              "nutrition": "dataset/products/bread/nutrition.jpg" } }
```

Image paths are relative to `static/`. The browser only ever sends **product IDs**; the server looks the ID up
here, builds the path itself, and refuses anything that does not resolve inside `static/dataset/`.

### Adding products later (no Python edits)

1. Put the three photos in a folder (e.g. download your Drive `product-jpeg` folder) named `<id>1.png`,
   `<id>2.png`, `<id>label.jpg` (front, back, label).
2. `python tools/build_dataset.py --source product-jpeg` (add `--dry-run` to preview).
   It groups files, **reports** missing/duplicate/mis-named/corrupt files (and skips those products rather than
   guessing), copies the good ones into `static/dataset/products/<id>/`, and adds new products to the JSON.
3. Open `product_dataset.json` and fill in `name`, `brand`, `category` (new entries are marked `needs_review`;
   delete that flag). `python tools/build_dataset.py --check` validates everything.
4. Refresh the page. New categories appear as filter chips automatically.

## The image carousel

Tap a product photo (catalogue or basket) to open the viewer. The slides are always **Front → Back → Nutrition label**
(fixed order in code). It is a native CSS scroll-snap strip, so touch swipe works on phones with no library;
desktop has arrow buttons, arrow-key support and clickable tabs; the active tab shows where you are. The
nutrition-label slide has a rust frame and tag so it is unmistakable.

## How the OCR analysis works

"Analyse My Basket" → for each product (2 at a time, with per-product status chips and Retry):

1. `POST /api/basket/analyse-product {product_id}`: the ID is validated against the dataset.
2. The server loads **only that product's nutrition-label photo**, downscales it (long edge 1400 px), and runs your
   existing `run_ocr()` (Tesseract) and `analyze_with_groq()` side by side.
3. Groq's rows are parsed into nutrients; Tesseract's text is used as a fallback and to cross-check (shown as
   "OCR also found N of M values").
4. Every value is converted to a common **per-100 g** basis (it understands per-100 g, per-serving and per-N g
   columns, kJ/kcal, salt/sodium, "< 1.9"). Impossible values are dropped; energy is checked against the macros.
   Missing values stay *missing* ("Not found on the label"), never zero.
5. Success is cached (`basket_cache/analysis_cache.json`) keyed by dataset entry + label image bytes + analysis
   version + AI-on/off. Failures and degraded results are never cached. `ANALYSIS_VERSION` in `basket_scoring.py`
   invalidates everything.
6. `POST /api/basket/analyse {items:[{product_id, quantity}]}` then pools the basket and returns the score, review
   and alternatives (it also works on its own; the UI calls it after the per-product pass).

Routes: `GET /basket`, `GET /api/basket/products`, `GET /api/basket/status`, `POST /api/basket/analyse-product`,
`POST /api/basket/analyse`.

### OCR-only mode (no Groq)
Tesseract alone made digit errors on the decorated sample labels (e.g. read 539 kcal as 1539, and a unit "(g)" as
the digit 9), which would show confidently wrong numbers. So OCR-only readings are accepted **only** if energy,
protein, carbs and fat are all read *and* satisfy 4P + 4C + 9F ≈ kcal (and sugar ≤ carbs, sat fat ≤ fat). Otherwise
the product is marked "could not be read reliably", no numbers are shown, and it is excluded from the basket score.

## How the scores are calculated

**Per product (0-100):** the same Nutri-Score-style point tables as your scanner (shared at runtime from
`appupdate8.py`, so they cannot drift): penalty points for energy, sugars, saturated fat, sodium; credit for fibre
and protein (protein credit withheld if penalties are high); mapped to 0-100. If saturated fat is missing, a third
of total fat is used and flagged. Needs 3 of the 4 penalty nutrients, otherwise no score.

**Profile label:** High Sugar / Fat / Sodium / Calorie / Protein / Balanced, from per-100 g values against the usual
"high" levels (sugar > 22.5 g, fat > 17.5 g or sat fat > 5 g, sodium > 600 mg, energy ≥ 350 kcal, protein ≥ 10 g or
≥ 20% of energy and ≥ 5 g). The biggest excess wins; the others are shown as "Also: …".

**Basket (0-10), done in Python, never by the LLM:**
1. Weight of each product = **quantity × serving size in grams** (from the label).
2. Pool the basket per 100 g (weighted average of the per-100 g values; so units are always compatible).
3. Score the pooled composition with the same tables → 0-100 → ÷ 10. This is *not* an average of product scores.
4. Classification from the pooled composition (High Sugar/Fat/Sodium Basket if one nutrient is ≥ its "high" level;
   "Needs Nutritional Improvement" if two are, or the score is low; Protein-Rich; Balanced).
   Bands: ≥ 8 Well Balanced, ≥ 6.5 Moderately Balanced, ≥ 5 Average, ≥ 3 Needs Improvement, else Nutritionally Poor.
5. Honesty rules: if some products failed the score is labelled **Provisional** (reliability "Low"); if fewer than
   half could be analysed **no score is given**. Missing fibre/protein earns no credit, an assumed serving size
   (100 g when the label has none), OCR-only reads etc. are all listed under "Limitations".

The report's "How your basket score is calculated" panel shows the weights, pooled values and points.

**Recommendations** are rule-based. The review is generated from the numbers; suggestions come from
`alternatives.json` and are always labelled "General suggestion, not scanned". Products from the catalogue appear as
**"Scanned in NutriScan"** alternatives only if they are in the same category, were already analysed from their own
label, and score at least 10 points higher.

## Test it

```bash
python -m unittest discover -s tests -v      # 38 tests, ~6 s, no network or API key needed
python tests/demo_with_mock_ai.py            # UI demo without a key (pre-transcribed labels)
```

The tests cover parsing of all 8 real labels (including the per-10 g date-powder column), conversion rules,
caching and invalidation, partial failure and retry, path/ID safety, "only label photos are ever OCR'd", scanner
score agreement and the dataset tool.

## Things to know

* The catalogue has **8** products (you estimated ~7); all 8 have complete, correctly-named image triples.
* The date-powder label itself prints only 0.6 g sugar per 10 g ("natural") next to 9 g carbohydrate; NutriScan
  uses what the label says.
* Fonts (Fraunces, Bricolage Grotesque) load from Google Fonts like on your homepage; offline it falls back to system fonts.
* The basket is stored in the browser's localStorage (per browser/device).
