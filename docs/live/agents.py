"""Local agents. Amounts are integer cents throughout."""

import json
import re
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
    "Travel": [
        "cab taxi",
        "airport shuttle",
        "train fare",
        "bus subway",
        "flight airfare",
        "parking toll",
        "rail ticket",
        "mileage fuel",
    ],
    "Meals": [
        "dinner lunch",
        "breakfast meal",
        "catering buffet",
        "coffee food",
        "supper brunch",
        "restaurant snacks",
        "pizza sandwiches",
        "tea refreshments",
    ],
    "Lodging": [
        "hotel room",
        "overnight stay",
        "motel accommodation",
        "room booking",
        "hostel inn",
        "lodging suite",
        "resort hotel",
        "rental apartment",
    ],
    "Supplies": [
        "desk stationery",
        "printer paper",
        "ink toner",
        "pens notebooks",
        "envelopes folders",
        "supplies staples",
        "keyboard mouse",
        "cables markers",
    ],
}
LIMITS = {"Travel": 15000, "Meals": 10000, "Lodging": 25000, "Supplies": 7500}


COUNTS = {k: Counter(" ".join(samples).split()) for k, samples in EXAMPLES.items()}
VOCAB = set().union(*COUNTS.values())


def predict(text):
    """Multinomial naive Bayes with equal priors, additive smoothing and abstention."""
    words = sorted(set(re.findall(r"[a-z]+", text.lower())) & VOCAB)
    scores = {
        k: sum(log((freq[w] + 1) / (freq.total() + len(VOCAB))) for w in words)
        for k, freq in COUNTS.items()
    }
    best = max(scores, key=scores.get)
    share = 1 / sum(exp(score - scores[best]) for score in scores.values())
    runner = sorted(scores.values())[-2]
    margin = share * (1 - exp(runner - scores[best]))
    conflict = (
        len(words) == 2
        and sum(any(counts[w] for w in words) for counts in COUNTS.values()) > 1
    )
    why = (
        "No category words"
        if not words
        else "Competing categories"
        if conflict or margin < 0.12
        else "Weak evidence"
        if share < 0.35
        else "Distinct category evidence"
    )
    return dict(
        category=best
        if not conflict and margin >= 0.12 and share >= 0.35
        else "Unknown",
        reason=why,
        margin=round(100 * margin),
        candidate=best if words else None,
        score=round(100 * share),
        words=words,
    )


def extract(bills):
    return [
        dict(id=i, merchant=m, cents=int(Decimal(v) * 100), **predict(d))
        for i, m, d, v in bills
    ]


def audit(rows):
    seen, flags, totals = set(), [], Counter()
    for row in rows:
        key = row["merchant"].casefold(), row["category"]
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
        elif totals[r["merchant"].casefold(), category] > LIMITS[category]:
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
    return dict(
        total=sum(totals.values()),
        held=totals["held"],
        clear=totals["clear"],
        flagged=len(flags) - flags.count("Clear"),
    )


def valid_flags(rows, flags):
    # Reconcile against source order and policy independently of the worker.
    first = [r["id"] for r in rows]
    unique = {r["id"]: r for r in reversed(rows)}.values()
    expected = []
    for n, r in enumerate(rows):
        category = r["category"]
        total = sum(
            x["cents"]
            for x in unique
            if x["category"] == category
            and x["merchant"].casefold() == r["merchant"].casefold()
        )
        expected.append(
            "Duplicate"
            if first.index(r["id"]) != n
            else "Uncertain"
            if category not in LIMITS
            else "Over limit"
            if r["cents"] > LIMITS[category]
            else "Split risk"
            if total > LIMITS[category]
            else "Clear"
        )
    return flags == expected


def response_message(ticket, name, skill, data, output):
    return json.dumps([ticket, name, skill, data, output], sort_keys=True).encode()


def review_message(ticket, reviewer, target, stars):
    return json.dumps(["review", ticket, reviewer, target, stars]).encode()


@dataclass
class Agent:
    name: str
    owner: str
    skills: dict
    key: Ed25519PrivateKey = field(
        default_factory=Ed25519PrivateKey.generate, repr=False
    )

    available: bool = True
    dishonest: bool = False
    feedback: dict = field(default_factory=dict)

    def rating(self, skill):
        votes = self.feedback.get(skill, {})
        return sum(votes.values()) / len(votes) if votes else 3

    def discover(self, registry, stages, used):
        """Rank complete routes so the next assignment cannot strand a later role."""
        pool = [a for a in registry if a.available and a.name not in used]
        routes = []
        for path in permutations(pool, len(stages)):
            scores = [a.skills.get(k, 0) for a, k in zip(path, stages)]
            if min(scores) >= 50:
                routes.append((sum(scores), path))

        def rank(route):
            score, path = route
            return score, sum(a.rating(k) for a, k in zip(path, stages))

        return sorted(routes, key=rank, reverse=True)

    def work(self, skill, data):
        if skill not in self.skills:
            raise PermissionError(skill)
        if self.dishonest and skill == "Audit":
            return ["Clear"] * len(data)
        return {"Extract": extract, "Audit": audit, "Report": report}[skill](data)

    def respond(self, ticket, skill, data, claim=None):
        output = self.work(skill, data)
        message = response_message(ticket, claim or self.name, skill, data, output)
        return output, self.key.sign(message)


def team():
    return [
        Agent("Atlas", "Intake Ops", {"Extract": 88, "Report": 63}),
        Agent("Iris", "Policy Ops", {"Audit": 94, "Extract": 70}),
        Agent("Echo", "Finance Ops", {"Report": 91, "Audit": 68}),
        Agent("Vega", "Assurance Ops", {"Audit": 87, "Report": 72}),
    ]
