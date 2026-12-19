"""Convert analysis batches (with segments) into the split/outN.json files 13_build_reviews expects."""
import argparse
import glob
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    a = ap.parse_args()
    data = os.path.join(ROOT, "_data", a.date)
    os.makedirs(os.path.join(data, "split"), exist_ok=True)
    for f in sorted(glob.glob(os.path.join(data, "analysis", "batch*.json"))):
        items = json.load(open(f, encoding="utf-8"))
        out = []
        for e in items:
            segs = [s for s in e.get("segments", []) if s.get("t")]
            out.append({"title": e["title"], "single": len(segs) < 2, "segments": segs})
        n = os.path.basename(f).replace("batch", "out")
        json.dump(out, open(os.path.join(data, "split", n), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        print("split", n, len(out))


if __name__ == "__main__":
    main()
