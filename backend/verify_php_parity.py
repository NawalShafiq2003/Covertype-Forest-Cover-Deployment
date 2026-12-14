"""Check that the PHP backend gives the same predictions as the Python model.

Start the PHP API first, for example:
    php -S 127.0.0.1:5000 -t backend-php/public backend-php/public/index.php
then run from the project root:
    python backend/verify_php_parity.py --url http://127.0.0.1:5000 --random 500

Compares predicted class (must be identical) and class probabilities (max abs
difference must be <= 1e-9) on the sample files plus random valid inputs, and
checks that invalid requests are rejected with HTTP 400.
"""
import argparse
import json
import random
import sys
from pathlib import Path

import joblib
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))  # lets joblib import preprocessing.py

TOL = 1e-9


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:5000")
    ap.add_argument("--random", type=int, default=300, help="number of random valid inputs")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--no-expected", action="store_true",
                    help="skip the expected_cover_type check (only valid for the real model)")
    args = ap.parse_args()

    bundle = joblib.load(ROOT / "backend/models/model_bundle.joblib")
    pipe, features, schema = bundle["pipeline"], bundle["features"], bundle["schema"]

    # ---- inputs: sample files + random valid rows -------------------------
    rows = [json.loads((ROOT / "backend/test_payload.json").read_text(encoding="utf-8"))]
    expected = {}
    allc = pd.read_csv(ROOT / "data/sample_inputs_all_classes.csv")
    for _, r in allc.iterrows():
        row = {f: int(r[f]) for f in features}
        expected[len(rows)] = int(r["expected_cover_type"])
        rows.append(row)
    rng = random.Random(args.seed)
    for _ in range(args.random):
        row = {}
        for f in features:
            spec = schema[f]
            if spec["kind"] == "number":
                row[f] = rng.randint(spec["min"], spec["max"])
            else:
                row[f] = int(rng.choice(spec["options"]))
        rows.append(row)

    # ---- compare predictions ---------------------------------------------
    worst, class_mismatch, exp_mismatch = 0.0, 0, 0
    for i, row in enumerate(rows):
        res = requests.post(args.url + "/predict", json=row, timeout=30)
        if res.status_code != 200:
            print(f"FAIL row {i}: HTTP {res.status_code} {res.text[:200]}")
            return 1
        got = res.json()
        frame = pd.DataFrame([[row[f] for f in features]], columns=features)
        want_cls = int(pipe.predict(frame)[0])
        want_p = pipe.predict_proba(frame)[0]
        diff = max(abs(a - b) for a, b in zip(got["probabilities"], want_p))
        worst = max(worst, diff)
        if got["prediction"] != want_cls or diff > TOL:
            class_mismatch += 1
            print(f"MISMATCH row {i}: php={got['prediction']} python={want_cls} diff={diff:.2e}")
        if i in expected and not args.no_expected and got["prediction"] != expected[i]:
            exp_mismatch += 1
            print(f"EXPECTED-CLASS MISMATCH row {i}: php={got['prediction']} expected={expected[i]}")
    print(f"compared {len(rows)} rows: class mismatches={class_mismatch}, "
          f"max probability difference={worst:.2e}")

    # ---- invalid requests must be rejected with 400 ----------------------
    base = dict(rows[0])
    bad_cases = {
        "missing field": {k: v for k, v in base.items() if k != "Elevation"},
        "extra field": dict(base, Bogus=1),
        "out of range": dict(base, Elevation=99999),
        "removed soil type 8": dict(base, Soil_Type=8),
        "string for number": dict(base, Slope="22"),
        "float for category": dict(base, Wilderness_Area=3.0),
    }
    bad_failures = 0
    for name, body in bad_cases.items():
        code = requests.post(args.url + "/predict", json=body, timeout=30).status_code
        if code != 400:
            bad_failures += 1
            print(f"FAIL invalid case '{name}': expected 400, got {code}")
    code = requests.post(args.url + "/predict", data="not-json",
                         headers={"Content-Type": "application/json"}, timeout=30).status_code
    if code != 400:
        bad_failures += 1
        print(f"FAIL invalid JSON: expected 400, got {code}")
    health = requests.get(args.url + "/health", timeout=30).json()
    if health != {"status": "ok", "features": len(features), "task": "classification"}:
        bad_failures += 1
        print("FAIL /health:", health)
    print(f"validation/health checks failed: {bad_failures}")

    ok = class_mismatch == 0 and exp_mismatch == 0 and bad_failures == 0 and worst <= TOL
    print("PASS: PHP backend matches the Python model" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
