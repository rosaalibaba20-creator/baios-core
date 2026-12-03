"""IN-05 v0.3 calculation core, ported for isolated synthetic evaluation.

Money arithmetic is exact; the confidence interval is an approximation.
This module deliberately retains the SYN identifier and eligibility gates.
"""
from fractions import Fraction
from statistics import variance
from math import sqrt
import re


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def calculate(rows, cost):
    require(type(cost) is int and cost >= 0, "invalid cost")
    seen = set()
    groups = {"T": [], "C": []}
    for row in rows:
        require(len(row) == 7, "invalid row")
        i, g, consent, returned, rev, cogs, gross = row
        require(isinstance(i, str) and re.fullmatch(r"SYN-\d{4,}", i) is not None,
                "synthetic identifier required")
        require(i not in seen, "duplicate customer")
        seen.add(i)
        require(g in groups, "invalid group")
        require(type(consent) is int and consent == 1, "invalid eligibility")
        require(type(returned) is int and returned in (0, 1), "invalid return")
        require(all(type(x) is int for x in (rev, cogs, gross))
                and rev >= 0 and cogs >= 0 and gross == rev - cogs, "invalid money")
        require(returned or (rev == 0 and cogs == 0), "outcome without return")
        groups[g].append(row)
    a, b = groups.values()
    n, m = len(a), len(b)
    require(min(n, m) >= 2, "insufficient sample")
    ga, gb = [[r[6] for r in x] for x in (a, b)]
    ig = Fraction(sum(ga)) - Fraction(n * sum(gb), m)
    net = ig - cost
    se = n * sqrt(variance(ga) / n + variance(gb) / m)
    return {"n_t": n, "n_c": m, "returns_t": sum(r[3] for r in a),
            "returns_c": sum(r[3] for r in b), "incremental_gross": ig,
            "incremental_net": net, "cost": cost,
            "roi_percent": net * 100 / cost if cost else None,
            "ci95_net_approx": [float(net) - 1.96 * se, float(net) + 1.96 * se],
            "status": "SYNTHETIC_ONLY"}
