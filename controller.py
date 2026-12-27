"""Commands shared by FastAPI and the isolated in-browser demo."""
from network import ATTACKS, Network


class Controller:
    def __init__(self):
        self.net = Network()

    async def dispatch(self, action):
        net = self.net
        if action == "state":
            return net.state()
        if action == "evidence":
            return net.evidence
        if net.status == "Running":
            if action != "stop":
                raise RuntimeError("Stop the active audit first")
            net.stop()
        elif action in ("standard", "complex", "recovery"):
            net.prepare(action)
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

