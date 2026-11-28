#!/usr/bin/env python3
"""
NutriScan Smart Basket - dataset builder
=========================================

Turns a flat folder of product photographs (for example the `product-jpeg`
folder you keep in Google Drive, downloaded locally) into the organised layout
the Smart Basket uses, and keeps `product_dataset.json` in sync.

Filename convention (case-insensitive), one set of three images per product:

    <id>1.png      front of the pack
    <id>2.png      back of the pack
    <id>label.jpg  the nutrition-label photograph

    e.g.  bread1.png  bread2.png  breadlabel.jpg

Any image extension (png / jpg / jpeg / webp) is accepted for each role.

What it does
------------
* groups files by <id>
* REPORTS (never silently guesses) missing images, duplicates/ambiguous names
  and files that do not follow the convention
* verifies that every kept image really decodes as an image
* copies complete products to  static/dataset/products/<id>/{front,back,nutrition}.<ext>
* adds NEW products to product_dataset.json (name/brand/category placeholders
  marked "needs_review") and leaves the metadata of EXISTING products alone
* never deletes anything

Usage
-----
    python tools/build_dataset.py --source product-jpeg
    python tools/build_dataset.py --source product-jpeg --dry-run
    python tools/build_dataset.py --check          # validate dataset vs files
"""
import argparse
import json
import os
import re
import shutil
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATASET_JSON = os.path.join(ROOT, "product_dataset.json")
STATIC_DIR = os.path.join(ROOT, "static")
PRODUCTS_REL = "dataset/products"           # relative to /static
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp")
ROLE_BY_SUFFIX = {"1": "front", "2": "back", "label": "nutrition"}
ROLE_TO_FILE = {"front": "front", "back": "back", "nutrition": "nutrition"}
NAME_RE = re.compile(r"^(?P<id>[a-z0-9][a-z0-9_\-]*?)(?P<suffix>label|1|2)$", re.IGNORECASE)


def _is_real_image(path):
    """True if OpenCV can decode the file (guards against corrupt downloads)."""
    try:
        import cv2
        import numpy as np
        data = np.fromfile(path, dtype=np.uint8)
        return cv2.imdecode(data, cv2.IMREAD_COLOR) is not None
    except ImportError:               # opencv missing: fall back to a size check
        return os.path.getsize(path) > 0


def scan_source(source):
    """Return (groups, problems). groups[id][role] -> [paths]"""
    groups = defaultdict(lambda: defaultdict(list))
    problems = []
    for entry in sorted(os.listdir(source)):
        full = os.path.join(source, entry)
        if not os.path.isfile(full):
            continue
        stem, ext = os.path.splitext(entry)
        if ext.lower() not in IMAGE_EXTS:
            problems.append(f"IGNORED (not an image): {entry}")
            continue
        m = NAME_RE.match(stem)
        if not m:
            problems.append(f"UNRECOGNISED name (expected <id>1 / <id>2 / <id>label): {entry}")
            continue
        pid = m.group("id").lower()
        role = ROLE_BY_SUFFIX[m.group("suffix").lower()]
        groups[pid][role].append(full)
    return groups, problems


def title_from_id(pid):
    return re.sub(r"[_\-]+", " ", pid).title()


def build(source, dry_run=False):
    if not os.path.isdir(source):
        sys.exit(f"Source folder not found: {source}")

    groups, problems = scan_source(source)
    complete, skipped = {}, {}

    for pid in sorted(groups):
        roles = groups[pid]
        issues = []
        for role in ("front", "back", "nutrition"):
            files = roles.get(role, [])
            if not files:
                issues.append(f"missing {role} image")
            elif len(files) > 1:
                names = ", ".join(os.path.basename(f) for f in files)
                issues.append(f"ambiguous {role} image (several candidates: {names})")
            elif not _is_real_image(files[0]):
                issues.append(f"{role} image is unreadable/corrupt: {os.path.basename(files[0])}")
        if re.search(r"\d$", pid):
            issues.append("id ends with a digit, which makes <id>1/<id>2 naming ambiguous - rename the product")
        if issues:
            skipped[pid] = issues
        else:
            complete[pid] = {r: roles[r][0] for r in ("front", "back", "nutrition")}

    # ---- load the existing dataset (if any) ----
    dataset = {"products": []}
    if os.path.exists(DATASET_JSON):
        with open(DATASET_JSON, encoding="utf-8") as fh:
            dataset = json.load(fh)
    existing = {p["id"]: p for p in dataset.get("products", [])}

    added, updated = [], []
    for pid, files in complete.items():
        images = {}
        for role, src in files.items():
            ext = os.path.splitext(src)[1].lower()
            rel = f"{PRODUCTS_REL}/{pid}/{ROLE_TO_FILE[role]}{ext}"
            images[role] = rel
            if not dry_run:
                dest = os.path.join(STATIC_DIR, rel)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                shutil.copyfile(src, dest)
        if pid in existing:
            existing[pid]["images"] = images
            updated.append(pid)
        else:
            dataset["products"].append({
                "id": pid,
                "name": title_from_id(pid),
                "brand": "",
                "category": "Uncategorised",
                "needs_review": True,
                "images": images,
            })
            added.append(pid)

    if not dry_run and (added or updated):
        tmp = DATASET_JSON + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(dataset, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        os.replace(tmp, DATASET_JSON)

    # ---- report ----
    print(f"\nSource folder : {source}")
    print(f"Products found: {len(groups)}   complete: {len(complete)}   skipped: {len(skipped)}")
    if added:
        print(f"\nNEW products added to product_dataset.json ({len(added)}): {', '.join(added)}")
        print("  -> open product_dataset.json and fill in name / brand / category, then remove 'needs_review'.")
    if updated:
        print(f"\nExisting products re-synced ({len(updated)}): {', '.join(updated)}")
    if skipped:
        print("\nPROBLEMS - these products were NOT imported:")
        for pid, issues in skipped.items():
            for issue in issues:
                print(f"  [{pid}] {issue}")
    if problems:
        print("\nOther files:")
        for p in problems:
            print("  " + p)
    if dry_run:
        print("\n(dry run - nothing was copied or written)")
    return 1 if skipped else 0


def check():
    """Validate product_dataset.json against the files on disk."""
    if not os.path.exists(DATASET_JSON):
        sys.exit("product_dataset.json not found.")
    with open(DATASET_JSON, encoding="utf-8") as fh:
        products = json.load(fh).get("products", [])
    bad, seen = 0, set()
    for p in products:
        pid = p.get("id", "?")
        if pid in seen:
            print(f"[{pid}] DUPLICATE id"); bad += 1
        seen.add(pid)
        for field in ("name", "brand", "category"):
            if not str(p.get(field, "")).strip():
                print(f"[{pid}] empty '{field}'"); bad += 1
        if p.get("needs_review"):
            print(f"[{pid}] still marked needs_review")
        for role in ("front", "back", "nutrition"):
            rel = (p.get("images") or {}).get(role)
            if not rel or not os.path.isfile(os.path.join(STATIC_DIR, rel)):
                print(f"[{pid}] {role} image missing on disk: {rel}"); bad += 1
    print(f"\n{len(products)} products checked, {bad} problem(s).")
    return 1 if bad else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", help="folder containing the product photographs")
    ap.add_argument("--dry-run", action="store_true", help="report only, change nothing")
    ap.add_argument("--check", action="store_true", help="validate product_dataset.json against files")
    args = ap.parse_args()
    if args.check:
        sys.exit(check())
    if not args.source:
        ap.error("--source is required (or use --check)")
    sys.exit(build(args.source, args.dry_run))
