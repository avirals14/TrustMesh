import asyncio
import pytest
from agents import BILLS, extract, audit, valid_flags
from network import Network, ATTACKS


def test_audit():
    net = Network()
    asyncio.run(net.run(0))
    assert net.status == "Complete"
    assert net.summary == {"total": 99155, "clear": 42195, "held": 56960, "flagged": 3}
    assert net.flags.count("Duplicate") == 1
    assert net.agents[1].skills == {"Audit": 96, "Extract": 70}


@pytest.mark.parametrize("name", ATTACKS)
def test_attack(name):
    net = Network()
    net.attack(name)
    assert net.results[name]["blocked"]
    assert net.rogue.skills["Audit"] == (45 if name == "Bad work" else 60)
    assert net.agents[1].skills["Audit"] == 94


def test_permissions_and_discovery():
    a, b, c, d = agents = Network().agents
    assert a.discover(agents, ["Audit"], [])[0][1][0] is b
    b.skills["Audit"] = 49
    assert a.discover(agents, ["Audit"], [])[0][1][0] is d
    with pytest.raises(PermissionError):
        a.work("Audit", [])


def test_replay():
    net = Network()
    worker = net.agents[1]
    rows = extract(BILLS)
    args = ("ticket", worker, "Audit", rows, *worker.respond("ticket", "Audit", rows))
    assert net.settle(*args) == "Verified"
    assert net.settle(*args) == "Already settled"
    assert worker.skills["Audit"] == 96


def test_limits():
    rows = extract(
        [
            ("A", "Cafe", "Team lunch", "100.00"),
            ("B", "Bistro", "Team lunch", "100.01"),
            ("C", "Misc", "Unclassified", "1.00"),
        ]
    )
    assert audit(rows) == ["Clear", "Over limit", "Uncertain"]
    assert not valid_flags(rows, ["Clear"] * 3)


def test_stop():
    async def scenario():
        net = Network()
        net.start()
        await asyncio.sleep(0)
        net.stop()
        with pytest.raises(asyncio.CancelledError):
            await net.job
        assert net.status == "Stopped" and not net.rows

    asyncio.run(scenario())


def test_recovery_changes_next_team():
    net = Network()
    net.prepare("recovery")
    asyncio.run(net.run(0))
    assert net.status == "Complete"
    assert net.route == ["Atlas", "Vega", "Echo"]
    assert net.attempts[1]["result"] == "Work rejected"
    assert net.agents[1].skills["Audit"] == 79
    assert net.summary["held"] == 56960
    assert len(net.evidence) == 4
    net.prepare("standard")
    asyncio.run(net.run(0))
    assert net.route[1] == "Vega"


def test_edge_cases():
    net = Network()
    net.prepare("complex")
    asyncio.run(net.run(0))
    assert net.flags == [
        "Clear",
        "Uncertain",
        "Uncertain",
        "Split risk",
        "Split risk",
        "Over limit",
    ]
    assert net.summary["clear"] == 15000
    assert net.summary["held"] == 29381


def test_planner_reserves_specialist():
    agents = Network().agents
    agents[1].skills["Extract"] = 99
    agents[3].skills["Audit"] = 51
    routes = agents[2].discover(agents, ["Extract", "Audit", "Report"], [])
    assert [a.name for a in routes[0][1]] == ["Atlas", "Iris", "Echo"]


def test_exhausted_routes_halt():
    net = Network()
    for agent in net.agents:
        agent.skills.pop("Report", None)
    asyncio.run(net.run(0))
    assert net.status == "Failed" and not net.summary
    assert net.state()["route"] == []


def test_evidence_checks_out():
    import json

    net = Network()
    net.prepare("recovery")
    asyncio.run(net.run(0))
    for item in net.evidence:
        _, worker, *_ = json.loads(item["message"])
        net.keys[worker].verify(
            bytes.fromhex(item["signature"]), item["message"].encode()
        )
