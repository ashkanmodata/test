"""Shared helpers for the pattern files.

E("original question", "kind:pattern", ..., name=value) makes one entry. In a pattern,
<name> is replaced by the value given (or by one of the shared values in G).
"""
from engine import D, RG  # noqa: F401  (re-exported for the data files)

G = {
    "pls": "{please |kindly |}",
    "AL": "{annual|yearly|vacation|annual vacation}",
}


def E(original, *pats, **v):
    out = []
    for p in pats:
        kind, pat = p.split(":", 1)
        for _ in range(3):  # values may contain other <names>
            for k, val in {**G, **v}.items():
                pat = pat.replace(f"<{k}>", val)
        if "<" in pat and ">" in pat and "->" not in pat:
            raise ValueError(f"unfilled name in: {pat}")
        out.append((kind.strip(), pat.strip()))
    return original, out
