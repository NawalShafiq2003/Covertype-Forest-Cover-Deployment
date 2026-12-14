"""Export the trained Random Forest + preprocessing constants to JSON so the PHP
backend can serve predictions without Python.

Run from the project root (needs backend/models/model_bundle.joblib):
    python backend/export_model_json.py

Writes:
    backend-php/models/meta.json    schema, class names, preprocessing constants
    backend-php/models/forest.json  every tree as flat arrays
Tree encoding (per tree): l/r = left/right child index, f = feature index,
t = threshold. For a leaf, l = -1 and r = index into that tree's "p" list of
class-probability vectors.
"""
import json
import sys
from pathlib import Path

import joblib

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))  # lets joblib import preprocessing.py
import preprocessing as P  # noqa: E402

OUT = ROOT.parent / "backend-php" / "models"
OUT.mkdir(parents=True, exist_ok=True)

bundle = joblib.load(ROOT / "models" / "model_bundle.joblib")
rf = bundle["pipeline"].named_steps["model"]
assert list(rf.feature_names_in_) == P.OUTPUT_COLUMNS
assert rf.n_features_in_ == len(P.OUTPUT_COLUMNS) == 50

classes = [int(c) for c in rf.classes_]
meta = {
    "model_version": bundle.get("model_version", "1.0"),
    "task": bundle.get("task", "classification"),
    "features": bundle["features"],
    "schema": bundle["schema"],
    "classes": classes,
    "class_names": {str(k): v for k, v in bundle["class_names"].items()},
    "prep": {
        "raw_numeric": P.RAW_NUMERIC,
        "scaled_numeric": P.SCALED_NUMERIC,
        "scaler": {k: [v[0], v[1]] for k, v in P.SCALER.items()},
        "wilderness_onehot": [2, 3, 4],
        "soil_onehot": [i for i in P.SOIL_VALUES if i != 1],
        "n_inputs": len(P.OUTPUT_COLUMNS),
    },
    "n_trees": len(rf.estimators_),
}

trees = []
for est in rf.estimators_:
    t = est.tree_
    left, right = t.children_left, t.children_right
    value = t.value[:, 0, :]
    l, r, f, thr, leaves = [], [], [], [], []
    for n in range(t.node_count):
        if left[n] == -1:                       # leaf
            total = float(value[n].sum())
            leaves.append([float(v) / total for v in value[n]])
            l.append(-1); r.append(len(leaves) - 1); f.append(-1); thr.append(0.0)
        else:
            l.append(int(left[n])); r.append(int(right[n]))
            f.append(int(t.feature[n])); thr.append(float(t.threshold[n]))
    trees.append({"l": l, "r": r, "f": f, "t": thr, "p": leaves})

(OUT / "meta.json").write_text(json.dumps(meta, separators=(",", ":")), encoding="utf-8")
(OUT / "forest.json").write_text(json.dumps(trees, separators=(",", ":")), encoding="utf-8")
nodes = sum(len(t["l"]) for t in trees)
print(f"Exported {len(trees)} trees, {nodes} nodes -> {OUT}")
for name in ("meta.json", "forest.json"):
    print(f"  {name}: {(OUT / name).stat().st_size / 1e6:.2f} MB")
