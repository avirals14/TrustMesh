"""Local agents. Amounts are integer cents throughout."""
from collections import Counter
from itertools import permutations
from math import log, exp
from dataclasses import dataclass, field
from decimal import Decimal
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

BILLS = [
    ("TM-101", "Orbit Taxi", "Airport cab", "46.50"),
    ("TM-102", "Pine Hotel", "Hotel stay", "320.00"),
    ("TM-103", "Basil Kitchen", "Team dinner", "124.80"),
    ("TM-104", "Desk Supply", "Office paper", "37.20"),
    ("TM-103", "Basil Kitchen", "Team dinner", "124.80"),
    ("TM-106", "North Rail", "Train ticket", "89.00"),
    ("TM-107", "Daybreak", "Client lunch", "64.25"),
    ("TM-108", "Cove Inn", "Room booking", "185.00"),
]
EDGE = [
    ("TM-201", "Wayline", "Shuttle fare", "150.00"),
    ("TM-202", "Pine Hotel", "Hotel dinner", "80.00"),
    ("TM-203", "North Market", "Miscellaneous", "13.80"),
    ("TM-204", "Basil Kitchen", "Team lunch", "60.00"),
    ("TM-205", "Basil Kitchen", "Client dinner", "65.00"),
    ("TM-206", "Desk Supply", "Printer paper", "75.01"),
]
# Each batch is a single fictional employee's expense day.
EXAMPLES = {
    "Travel": ["cab ride", "airport shuttle", "train fare"],
    "Meals": ["client dinner", "team lunch", "breakfast"],
    "Lodging": ["hotel room", "overnight stay", "room booking"],
    "Supplies": ["office stationery", "printer paper"],
}
LIMITS = {"Travel": 15000, "Meals": 10000, "Lodging": 25000, "Supplies": 7500}


COUNTS = {k: Counter(" ".join(samples).split()) for k, samples in EXAMPLES.items()}
VOCAB = set().union(*COUNTS.values())


def predict(text):
    """Multinomial naive Bayes with equal priors, additive smoothing and abstention."""
    words = sorted(set(text.lower().split()) & VOCAB)
    scores = {k: sum(log((freq[w]+1)/(freq.total()+len(VOCAB))) for w in words)
              for k, freq in COUNTS.items()}
    best = max(scores, key=scores.get)
    share = 1 / sum(exp(score-scores[best]) for score in scores.values())
    return dict(category=best if share >= .35 else "Unknown",
                candidate=best if words else None, score=round(100*share), words=words)


def extract(bills):
    return [dict(id=i, merchant=m, cents=int(Decimal(v)*100), **predict(d))
            for i, m, d, v in bills]


def audit(rows):
    seen, flags, totals = set(), [], Counter()
    for row in rows:
        key = row["merchant"], row["category"]
        if row["id"] in seen:
            continue
        totals[key] += row["cents"]
        seen.add(row["id"])
    seen.clear()
    for r in rows:
        category = r["category"]
        if r["id"] in seen:
            flags.append("Duplicate")
        elif category not in LIMITS:
            flags.append("Uncertain")
        elif r["cents"] > LIMITS[category]:
            flags.append("Over limit")
        elif totals[r["merchant"], category] > LIMITS[category]:
            flags.append("Split risk")
        else:
            flags.append("Clear")
        seen.add(r["id"])
    return flags


def report(data):
    rows, flags = data
    totals = Counter()
    for row, flag in zip(rows, flags, strict=True):
        totals["clear" if flag == "Clear" else "held"] += row["cents"]
    return dict(total=sum(totals.values()), held=totals["held"], clear=totals["clear"],
                flagged=len(flags)-flags.count("Clear"))


def valid_flags(rows, flags):
    # Reconcile against source order and policy independently of the worker.
    first = [r["id"] for r in rows]
    unique = {r["id"]: r for r in reversed(rows)}.values()
    expected = []
    for n, r in enumerate(rows):
        category = r["category"]
        total = sum(x["cents"] for x in unique if x["category"] == category
                    and x["merchant"] == r["merchant"])
        expected.append("Duplicate" if first.index(r["id"]) != n else
                        "Uncertain" if category not in LIMITS else
                        "Over limit" if r["cents"] > LIMITS[category] else
                        "Split risk" if total > LIMITS[category] else "Clear")
    return flags == expected


@dataclass
class Agent:
    name: str
    owner: str
    skills: dict
    key: Ed25519PrivateKey = field(default_factory=Ed25519PrivateKey.generate, repr=False)

    def discover(self, registry, stages, used):
        """Rank complete routes so the next assignment cannot strand a later role."""
        pool = [a for a in registry if a.name not in used]
        routes = []
        for path in permutations(pool, len(stages)):
            scores = [a.skills.get(k, 0) for a, k in zip(path, stages)]
            if min(scores) >= 50:
                routes.append((sum(scores), path))
        return sorted(routes, key=lambda route: route[0], reverse=True)

    def work(self, skill, data):
        if skill not in self.skills:
            raise PermissionError(skill)
        if self.name == "Rogue":
            return ["Clear"] * len(data)
        return {"Extract": extract, "Audit": audit, "Report": report}[skill](data)


def team():
    return [Agent("Atlas", "Intake Ops", {"Extract": 88, "Report": 63}),
            Agent("Iris", "Policy Ops", {"Audit": 94, "Extract": 70}),
            Agent("Echo", "Finance Ops", {"Report": 91, "Audit": 68}),
            Agent("Vega", "Assurance Ops", {"Audit": 87, "Report": 72})]
