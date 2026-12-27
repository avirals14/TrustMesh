import asyncio
import json
import sqlite3
from datetime import datetime
from uuid import uuid4

from cryptography.exceptions import InvalidSignature
from agents import Agent, team, BILLS, EDGE, LIMITS, extract, report, valid_flags

STAGES = ("Extract", "Audit", "Report")
ATTACKS = ("Impersonation", "Fake reviews", "Bad work")


class Network:
    def __init__(self):
        self.db = sqlite3.connect(":memory:")
        self.db.execute("CREATE TABLE events (time, title, detail, kind)")
        self.db.execute("CREATE TABLE receipts (ticket PRIMARY KEY, worker, skill, proof)")
        self.agents = team()
        self.rogue = Agent("Rogue", "Sandbox", {"Audit": 60})
        self.keys = {a.name: a.key.public_key() for a in self.agents + [self.rogue]}
        self.results = {}
        self.prepare("standard")
        self.job = None
        self.log("Network ready", "4 agents registered with local Ed25519 keys.")

    def log(self, title, detail, kind="info"):
        self.db.execute("INSERT INTO events VALUES (?,?,?,?)",
                        (datetime.now().strftime("%H:%M:%S"), title, detail, kind))

    def prepare(self, scenario):
        self.scenario = scenario
        self.bills = EDGE if scenario == "complex" else BILLS
        self.status, self.step = "Ready", -1
        self.rows, self.flags, self.summary = [], [], None
        self.attempts, self.evidence = [], []
        self.route = []

    def state(self):
        route = self.route
        if not route:
            candidates = self.agents[2].discover(self.agents, STAGES, [])
            route = [a.name for a in candidates[0][1]] if candidates else []
        events = self.db.execute("SELECT * FROM events ORDER BY rowid DESC LIMIT 200").fetchall()
        return dict(status=self.status, step=self.step, rows=self.rows, flags=self.flags,
                    summary=self.summary, results=self.results, events=events, bills=self.bills,
                    attempts=self.attempts, scenario=self.scenario, limits=LIMITS,
                    route=route,
                    agents=[dict(name=a.name, owner=a.owner, skills=a.skills,
                                 key=self.keys[a.name].public_bytes_raw().hex()) for a in self.agents])

    def settle(self, ticket, assigned, skill, data, output, signer):
        # The trusted coordinator owns the assignment and input, agents sign the response.
        message = json.dumps([ticket, assigned.name, skill, data, output], sort_keys=True).encode()
        proof = signer.key.sign(message)
        try:
            self.keys[assigned.name].verify(proof, message)
        except InvalidSignature:
            return "Signature rejected"
        if self.db.execute("SELECT 1 FROM receipts WHERE ticket=?", (ticket,)).fetchone():
            return "Already settled"
        valid = {"Extract": lambda: output == extract(data),
                 "Audit": lambda: valid_flags(data, output),
                 "Report": lambda: output == report(data)}[skill]()
        self.db.execute("INSERT INTO receipts VALUES (?,?,?,?)",
                        (ticket, assigned.name, skill, proof.hex()))
        old = assigned.skills[skill]
        assigned.skills[skill] = min(100, old+2) if valid else max(0, old-15)
        if assigned in self.agents:
            self.evidence.append(dict(message=message.decode(), signature=proof.hex(),
                                      key=self.keys[assigned.name].public_bytes_raw().hex()))
        return "Verified" if valid else "Work rejected"

    def start(self, delay=1.8):
        self.prepare(self.scenario)
        self.status = "Running"
        self.job = asyncio.create_task(self.run(delay))

    def stop(self):
        self.job.cancel()
        if self.attempts and self.attempts[-1]["result"] == "Working":
            self.attempts[-1]["result"] = "Stopped"
        self.status = "Stopped"
        self.log("Audit stopped", "Supervisor cancelled all pending steps. Verified work retained.", "warn")

    async def run(self, delay):
        used, excluded = [], set()
        requester = self.agents[2]
        self.status = "Running"
        try:
            for n, skill in enumerate(STAGES):
                self.step = n
                data = [self.bills, self.rows, (self.rows, self.flags)][n]
                while True:
                    routes = requester.discover(self.agents, STAGES[n:], set(used) | excluded)
                    if not routes:
                        raise ValueError("No eligible team left. Held for human review.")
                    best, path = routes[0]
                    worker = path[0]
                    self.route = used + [a.name for a in path]
                    old = worker.skills[skill]
                    attempt = dict(worker=worker.name, skill=skill, before=old, result="Working",
                                   routes=[dict(score=score, path=[a.name for a in p])
                                           for score, p in routes], requester=requester.name)
                    self.attempts.append(attempt)
                    self.log(f"{requester.name} selected {worker.name}",
                             f"{skill} · best remaining route scored {best} across {len(path)} roles.")
                    await asyncio.sleep(delay)
                    output = worker.work(skill, data)
                    if skill == "Audit" and self.scenario == "recovery" and not excluded:
                        # Simulate a faulty worker before it signs its first response.
                        output = ["Clear"] * len(data)
                    result = self.settle(uuid4().hex, worker, skill, data, output, worker)
                    attempt.update(result=result, after=worker.skills[skill])
                    if result == "Verified":
                        break
                    excluded.add(worker.name)
                    self.log(f"{worker.name} · {result}",
                             f"False all-clear. Trust {old} → {worker.skills[skill]}. Finding a replacement.", "warn")
                    await asyncio.sleep(delay * .7)
                used.append(worker.name)
                if n == 0:
                    self.rows = output
                elif n == 1:
                    self.flags = output
                else:
                    self.summary = output
                self.log(f"{worker.name} · {skill} verified",
                         f"Signature and output valid. Trust {old} → {worker.skills[skill]}.", "ok")
                requester = worker
            self.status = "Complete"
            self.log("Audit complete", f"{self.summary['flagged']} receipts need review.", "ok")
        except (ValueError, PermissionError) as exc:
            self.status = "Failed"
            self.log("Audit halted", str(exc), "warn")

    def attack(self, name):
        bad = self.rogue
        old = bad.skills["Audit"]
        rows = extract(BILLS)
        if name == "Impersonation":
            result = self.settle(uuid4().hex, self.agents[1], "Audit", rows,
                                 bad.work("Audit", rows), bad)
            detail = f"Rogue claimed Iris’s identity. {result}. Iris unchanged."
            blocked = result == "Signature rejected"
        elif name == "Fake reviews":
            # Reviews have no write path to reputation. Even signed reviews are advisory.
            reviews = [Agent(f"Alias{i}", "Sandbox", {}) for i in range(5)]
            for alias in reviews:
                self.review(alias, bad, 5)
            blocked = old == bad.skills["Audit"]
            detail = "5 aliases rated Rogue five stars. Reviews carry no trust weight."
        else:
            # Independent challenge assignment, outside the production registry.
            result = self.settle(uuid4().hex, bad, "Audit", rows, bad.work("Audit", rows), bad)
            blocked = result == "Work rejected"
            detail = f"Rogue marked all receipts clear. {result} by policy reconciliation."
        detail += f" Rogue trust {old} → {bad.skills['Audit']}."
        self.results[name] = dict(blocked=blocked, detail=detail)
        self.log(name + (" blocked" if blocked else " passed"), detail, "ok" if blocked else "warn")

    def review(self, reviewer, target, stars):
        self.log("Review ignored", f"{reviewer.name} → {target.name}, {stars} stars. Only verified jobs count.")
