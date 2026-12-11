"""Builds CPC-GPT-Question-Variants.json from the test questions and the pattern files.

python3 build.py <tests.json> <out.json> [target]
tests.json: the TESTS array of the prototype page, as JSON.
"""
import json
import sys

from engine import generate
import data_hr, data_proc, data_misc

tests = json.load(open(sys.argv[1]))
target = int(sys.argv[3]) if len(sys.argv) > 3 else 250
patterns = {}
for mod in (data_hr, data_proc, data_misc):
    for orig, pats in mod.DATA:
        if orig in patterns:
            raise SystemExit(f"duplicate entry: {orig}")
        patterns[orig] = pats

areas, low, total, missing = [], [], 0, []
qn = 0
for ai, (dom, label, colour, qs, *_) in enumerate(tests, 1):
    items = []
    for qi, (en, ar, intent) in enumerate(qs, 1):
        qn += 1
        pats = patterns.pop(en, None)
        if pats is None:
            missing.append(en)
            continue
        v = generate(en, pats, target=target, seed=qn)
        if len(v) < 100:
            low.append((len(v), en))
        total += len(v)
        items.append({"id": f"Q{qn:03d}", "original": en, "original_ar": ar, "intent": intent,
                      "variant_count": len(v), "variants": v})
    areas.append({"area": label["en"], "area_ar": label["ar"], "domain": colour,
                  "question_count": len(items), "questions": items})

out = {
    "title": "CPC GPT Internal: test questions with paraphrase variants",
    "source": "CPC-GPT-Internal-APIs-prototype (1) 1.html, Test questions",
    "note": "Each question keeps its intent. The first variant is the original question. Variants are English.",
    "area_count": len(areas), "question_count": qn, "variant_total": total,
    "areas": areas,
}
json.dump(out, open(sys.argv[2], "w"), ensure_ascii=False, indent=1)
print(f"questions {qn}, variants {total}")
if missing:
    print("NO PATTERNS:", *missing, sep="\n  ")
if patterns:
    print("UNUSED PATTERNS:", *patterns, sep="\n  ")
if low:
    print("UNDER 100:", *[f"{n}  {q}" for n, q in sorted(low)], sep="\n  ")
