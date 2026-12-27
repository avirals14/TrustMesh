import asyncio
from collections import Counter
from inputs import fingerprint, label
import sqlite3
from datetime import datetime
from uuid import uuid4

from cryptography.exceptions import InvalidSignature
from agents import (
    Agent,
    response_message,
    review_message,
    team,
    BILLS,
    EDGE,
    LIMITS,
    extract,
    report,
    valid_flags,
)

STAGES = ("Extract", "Audit", "Report")
ATTACKS = ("Impersonation", "Fake reviews", "Bad work")


class Network:
    def __init__(self):
        self.db = sqlite3.connect(":memory:")
        self.db.execute("CREATE TABLE events (time, title, detail, kind)")
        self.db.execute(
            "CREATE TABLE receipts (ticket PRIMARY KEY, worker, skill, proof)"
        )
        self.agents = team()
        self.rogue = Agent("Rogue", "Sandbox", {"Audit": 60}, dishonest=True)
        self.credits = Counter()
        self.gains = Counter()
        self.history = {}
        self.proofs = {}
        self.custom = []
        self.fault = None
        self.keys = {a.name: a.key.public_key() for a in self.agents + [self.rogue]}
        self.results = {}
        self.prepare("standard")
        self.job = None
        self.log("Network ready", "4 agents registered with local Ed25519 keys.")

    def log(self, title, detail, kind="info"):
        self.db.execute(
            "INSERT INTO events VALUES (?,?,?,?)",
            (datetime.now().strftime("%H:%M:%S"), title, detail, kind),
        )

    def prepare(self, scenario):
        self.restore()
        self.scenario = scenario
        self.bills = (
            self.custom
            if scenario == "custom"
            else EDGE
            if scenario == "complex"
            else BILLS
        )
        self.status, self.step = "Ready", -1
        self.rows, self.flags, self.summary = [], [], None
        self.attempts, self.evidence = [], []
        self.route = []

    def register(self, payload):
        name, owner = label(payload.get("name"), 14), label(payload.get("owner"))
        skill = payload.get("skill")
        if len(self.agents) >= 10 or skill not in (*STAGES, "Dishonest"):
            raise ValueError("Choose a supported skill. Maximum ten network agents.")
        if name.casefold() in {k.casefold() for k in self.keys}:
            raise ValueError("This agent name is already registered.")
        dishonest = skill == "Dishonest"
        agent = Agent(
            name, owner, {"Audit" if dishonest else skill: 60}, dishonest=dishonest
        )
        self.agents.append(agent)
        self.keys[name] = agent.key.public_key()
        self.prepare(self.scenario)
        self.log(f"{name} registered", f"{owner} · {skill} · starting trust 60.")

    def availability(self, payload):
        agent = next((a for a in self.agents if a.name == payload.get("name")), None)
        if not agent or type(payload.get("available")) is not bool:
            raise ValueError("Choose a registered agent and availability.")
        agent.available = payload["available"]
        self.prepare(self.scenario)
        self.log(
            f"{agent.name} is {'online' if agent.available else 'offline'}",
            "Discovery updated.",
        )

    def state(self):
        route = self.route
        if not route:
            candidates = self.agents[2].discover(self.agents, STAGES, [])
            route = [a.name for a in candidates[0][1]] if candidates else []
        events = self.db.execute(
            "SELECT * FROM events ORDER BY rowid DESC LIMIT 200"
        ).fetchall()
        return dict(
            status=self.status,
            step=self.step,
            rows=self.rows,
            flags=self.flags,
            summary=self.summary,
            results=self.results,
            events=events,
            bills=self.bills,
            attempts=self.attempts,
            scenario=self.scenario,
            limits=LIMITS,
            route=route,
            history=list(reversed(self.history.values()))[:100],
            agents=[
                dict(
                    name=a.name,
                    owner=a.owner,
                    skills=a.skills,
                    available=a.available,
                    dishonest=a.dishonest,
                    votes={k: list(v.values()) for k, v in a.feedback.items()},
                    key=self.keys[a.name].public_bytes_raw().hex(),
                )
                for a in self.agents
            ],
        )

    def settle(self, ticket, assigned, skill, data, output, proof, requester=None):
        # The trusted coordinator owns the assignment and input, agents sign the response.
        message = response_message(ticket, assigned.name, skill, data, output)
        try:
            self.keys[assigned.name].verify(proof, message)
        except InvalidSignature:
            return "Signature rejected"
        if self.db.execute(
            "SELECT 1 FROM receipts WHERE ticket=?", (ticket,)
        ).fetchone():
            return "Already settled"
        valid = {
            "Extract": lambda: output == extract(data),
            "Audit": lambda: valid_flags(data, output),
            "Report": lambda: output == report(data),
        }[skill]()
        self.db.execute(
            "INSERT INTO receipts VALUES (?,?,?,?)",
            (ticket, assigned.name, skill, proof.hex()),
        )
        old = assigned.skills[skill]
        credit = (assigned.name, skill, fingerprint(self.bills))
        prior = self.credits[credit]
        remaining = 6 - self.gains[assigned.name, skill]
        if valid:
            reward = min(remaining, (2, 1, 0)[min(prior, 2)])
            self.credits[credit] += 1
        else:
            reward = -15
        new = max(0, min(100, old + reward))
        self.gains[assigned.name, skill] += max(0, new - old)
        assigned.skills[skill] = new
        reason = (
            "Policy check failed"
            if not valid
            else "Score capped"
            if old == 100
            else "Session credit capped"
            if not remaining and prior < 2
            else "New batch"
            if not prior
            else "Repeat credit reduced"
            if prior == 1
            else "Repeat credit exhausted"
        )
        evidence = dict(
            message=message.decode(),
            signature=proof.hex(),
            key=self.keys[assigned.name].public_bytes_raw().hex(),
        )
        if assigned in self.agents:
            self.evidence.append(evidence)
        self.proofs[ticket] = evidence
        self.history[ticket] = dict(
            ticket=ticket,
            worker=assigned.name,
            skill=skill,
            requester=requester.name if requester else None,
            before=old,
            after=new,
            reason=reason,
            valid=valid,
            time=datetime.now().strftime("%H:%M:%S"),
            stars=None,
            scenario=self.scenario if requester else "attack",
        )
        return "Verified" if valid else "Work rejected"

    def start(self, delay=1.8):
        self.prepare(self.scenario)
        self.status = "Running"
        self.job = asyncio.create_task(self.run(delay))

    def stop(self):
        self.job.cancel()
        self.restore()
        if self.attempts and self.attempts[-1]["result"] == "Working":
            self.attempts[-1]["result"] = "Stopped"
        self.status = "Stopped"
        self.log(
            "Audit stopped",
            "Supervisor cancelled all pending steps. Verified work retained.",
            "warn",
        )

    def restore(self):
        if self.fault:
            self.fault.dishonest = False
            self.fault = None

    async def run(self, delay):
        used, excluded = [], set()
        requester = None
        self.status = "Running"
        try:
            for n, skill in enumerate(STAGES):
                self.step = n
                data = [self.bills, self.rows, (self.rows, self.flags)][n]
                while True:
                    initiator = requester or next(
                        (
                            a
                            for a in self.agents
                            if a.available and "Report" in a.skills
                        ),
                        None,
                    )
                    routes = (
                        initiator.discover(
                            self.agents, STAGES[n:], set(used) | excluded
                        )
                        if initiator
                        else []
                    )
                    if not routes:
                        raise ValueError(
                            "No eligible team left. Held for human review."
                        )
                    best, path = routes[0]
                    worker = path[0]
                    if n == 0:
                        requester = path[-1]
                        routes = requester.discover(self.agents, STAGES, excluded)
                    if (
                        skill == "Audit"
                        and self.scenario == "recovery"
                        and not excluded
                        and not worker.dishonest
                    ):
                        self.fault = worker
                        worker.dishonest = True
                    self.route = used + [a.name for a in path]
                    old = worker.skills[skill]
                    attempt = dict(
                        worker=worker.name,
                        skill=skill,
                        before=old,
                        result="Working",
                        routes=[
                            dict(score=score, path=[a.name for a in p])
                            for score, p in routes
                        ],
                        requester=requester.name,
                    )
                    self.attempts.append(attempt)
                    self.log(
                        f"{requester.name} selected {worker.name}",
                        f"{skill} · best remaining route scored {best} across {len(path)} roles.",
                    )
                    await asyncio.sleep(delay)
                    ticket = uuid4().hex
                    output, proof = worker.respond(ticket, skill, data)
                    result = self.settle(
                        ticket, worker, skill, data, output, proof, requester
                    )
                    self.restore()
                    attempt["ticket"] = ticket
                    attempt.update(result=result, after=worker.skills[skill])
                    if result == "Verified":
                        break
                    excluded.add(worker.name)
                    self.log(
                        f"{worker.name} · {result}",
                        f"False all-clear. Trust {old} → {worker.skills[skill]}. Finding a replacement.",
                        "warn",
                    )
                    await asyncio.sleep(delay * 0.7)
                used.append(worker.name)
                if n == 0:
                    self.rows = output
                elif n == 1:
                    self.flags = output
                else:
                    self.summary = output
                self.log(
                    f"{worker.name} · {skill} verified",
                    f"{self.history[ticket]['reason']}. Trust {old} → {worker.skills[skill]}.",
                    "ok",
                )
                requester = worker
            self.status = "Complete"
            self.log(
                "Audit complete",
                f"{self.summary['flagged']} receipts need review.",
                "ok",
            )
        except (ValueError, PermissionError) as exc:
            self.status = "Failed"
            self.log("Audit halted", str(exc), "warn")

        finally:
            self.restore()

    def attack(self, name):
        bad = self.rogue
        old = bad.skills["Audit"]
        rows = extract(BILLS)
        if name == "Impersonation":
            ticket = uuid4().hex
            output, signature = bad.respond(ticket, "Audit", rows, claim="Iris")
            result = self.settle(
                ticket, self.agents[1], "Audit", rows, output, signature
            )
            detail = f"Rogue claimed Iris’s identity. {result}. Iris unchanged."
            blocked = result == "Signature rejected"
        elif name == "Fake reviews":
            # Reviews have no write path to reputation. Even signed reviews are advisory.
            reviews = [Agent(f"Alias{i}", "Sandbox", {}) for i in range(5)]
            attempts = [self.review(alias, bad, 5, "missing") for alias in reviews]
            blocked = not any(attempts) and old == bad.skills["Audit"]
            detail = "5 aliases tried five-star reviews. No verified assignments."
        else:
            # Independent challenge assignment, outside the production registry.
            ticket = uuid4().hex
            output, signature = bad.respond(ticket, "Audit", rows)
            result = self.settle(ticket, bad, "Audit", rows, output, signature)
            blocked = result == "Work rejected"
            detail = (
                f"Rogue marked all receipts clear. {result} by policy reconciliation."
            )
        detail += f" Rogue trust {old} → {bad.skills['Audit']}."
        self.results[name] = dict(blocked=blocked, detail=detail)
        self.log(
            name + (" blocked" if blocked else " passed"),
            detail,
            "ok" if blocked else "warn",
        )

    def review(self, reviewer, target, stars, ticket):
        row = self.history.get(ticket)
        if (
            not row
            or not row["valid"]
            or row["stars"] is not None
            or row["requester"] != reviewer.name
            or row["worker"] != target.name
            or reviewer is target
            or type(stars) is not int
            or not 1 <= stars <= 5
        ):
            self.log(
                "Review denied",
                "A verified ticket, its original requester and one rating are required.",
                "warn",
            )
            return False
        message = review_message(ticket, reviewer.name, target.name, stars)
        signature = reviewer.key.sign(message)
        try:
            self.keys[reviewer.name].verify(signature, message)
        except InvalidSignature:
            return False
        row.update(
            stars=stars,
            review_signature=signature.hex(),
            review_message=message.decode(),
            reviewer_key=self.keys[reviewer.name].public_bytes_raw().hex(),
        )
        target.feedback.setdefault(row["skill"], {})[reviewer.name] = stars
        self.log(
            "Verified review",
            f"{reviewer.name} rated {target.name} {stars}/5. Tie-break only.",
            "ok",
        )
        return True
