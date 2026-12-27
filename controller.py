"""Commands shared by FastAPI and the isolated in-browser demo."""

from network import ATTACKS, Network
from inputs import batch


class Controller:
    def __init__(self):
        self.net = Network()

    async def dispatch(self, action, payload=None):
        if payload is None:
            payload = {}
        if not isinstance(payload, dict):
            raise ValueError("Invalid input.")
        net = self.net
        if action == "state":
            return net.state()
        if action == "evidence":
            return net.evidence
        if action == "receipt":
            ticket = payload.get("ticket")
            if not isinstance(ticket, str) or ticket not in net.history:
                raise ValueError("Unknown receipt.")
            return net.proofs[ticket]
        if net.status == "Running":
            if action != "stop":
                raise RuntimeError("Stop the active audit first")
            net.stop()
        elif action in ("standard", "complex", "recovery"):
            net.prepare(action)
        elif action == "register":
            net.register(payload)
        elif action == "availability":
            net.availability(payload)
        elif action == "custom":
            net.custom = batch(payload.get("rows"))
            net.prepare("custom")
        elif action == "review":
            ticket = payload.get("ticket")
            row = net.history.get(ticket) if isinstance(ticket, str) else None
            agents = {a.name: a for a in net.agents}
            if (
                not row
                or row["requester"] not in agents
                or not net.review(
                    agents[row["requester"]],
                    agents[row["worker"]],
                    payload.get("stars"),
                    ticket,
                )
            ):
                raise ValueError(
                    "Review requires an unused verified assignment and a rating of 1 to 5."
                )
        elif action == "run":
            net.start()
        elif action == "reset":
            self.net = Network()
            net.db.close()
        elif action in ATTACKS:
            net.attack(action)
        else:
            raise ValueError("Invalid action")
        return self.net.state()
