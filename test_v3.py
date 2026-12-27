import asyncio
from copy import deepcopy
import json

import pytest
from cryptography.exceptions import InvalidSignature

from agents import BILLS, Agent, predict, review_message
from controller import Controller
from inputs import batch
from network import Network


def dispatch(ctrl, action, **payload):
    return asyncio.run(ctrl.dispatch(action, payload))


def run(net):
    net.prepare(net.scenario)
    asyncio.run(net.run(0))


def test_farming_and_history():
    net = Network()
    for _ in range(6):
        run(net)
    assert [
        a.skills[k] for a, k in zip(net.agents, ("Extract", "Audit", "Report"))
    ] == [91, 97, 94]
    assert [
        r["after"] - r["before"] for r in net.history.values() if r["worker"] == "Atlas"
    ] == [2, 1, 0, 0, 0, 0]
    net.custom = batch(
        [
            [str(i), m.upper(), d.lower(), v]
            for i, (_, m, d, v) in enumerate(reversed(BILLS))
        ]
    )
    net.prepare("custom")
    run(net)
    assert net.agents[0].skills["Extract"] == 91
    net.prepare("complex")
    run(net)
    assert net.agents[0].skills["Extract"] == 93


def test_registration_and_handoff():
    c = Controller()
    dispatch(c, "register", name="Nova", owner="Test Ops", skill="Audit")
    for name in ("Iris", "Vega"):
        dispatch(c, "availability", name=name, available=False)
    run(c.net)
    assert c.net.route == ["Atlas", "Nova", "Echo"]
    assert c.net.summary["held"] == 56960
    assert c.net.agents[-1].skills == {"Audit": 62}
    dispatch(c, "availability", name="Nova", available=False)
    assert not c.net.state()["route"]
    dispatch(c, "availability", name="Iris", available=True)
    assert c.net.state()["route"][1] == "Iris"


@pytest.mark.parametrize(
    "name", ["Rogue", "iris", "  IRIS  ", "<img>", "", None, "longerthanmaxallowed"]
)
def test_invalid_registration(name):
    with pytest.raises(ValueError):
        dispatch(Controller(), "register", name=name, owner="QA", skill="Audit")


def test_peer_review_and_evidence():
    c = Controller()
    run(c.net)
    ticket = c.net.attempts[1]["ticket"]
    atlas, iris, echo, vega = c.net.agents
    assert not c.net.review(echo, iris, 5, ticket)
    assert not c.net.review(atlas, vega, 5, ticket)
    assert not c.net.review(Agent("Atlas", "Clone", {}), iris, 5, ticket)
    assert not c.net.review(atlas, iris, True, ticket)
    dispatch(c, "review", ticket=ticket, stars=4)
    with pytest.raises(ValueError):
        dispatch(c, "review", ticket=ticket, stars=1)
    row = c.net.history[ticket]
    c.net.keys["Atlas"].verify(
        bytes.fromhex(row["review_signature"]),
        review_message(ticket, "Atlas", "Iris", 4),
    )
    assert iris.skills["Audit"] == 96
    record = deepcopy(dispatch(c, "receipt", ticket=ticket))
    run(c.net)
    assert record == dispatch(c, "receipt", ticket=ticket)
    with pytest.raises(InvalidSignature):
        c.net.keys["Iris"].verify(
            bytes.fromhex(record["signature"]), (record["message"] + " ").encode()
        )
    dispatch(c, "review", ticket=c.net.attempts[1]["ticket"], stars=2)
    assert iris.feedback["Audit"] == {"Atlas": 2}
    iris.skills["Audit"] = vega.skills["Audit"]
    assert atlas.discover([iris, vega], ["Audit"], [])[0][1][0] is vega
    iris.skills["Audit"] += 1
    assert atlas.discover([iris, vega], ["Audit"], [])[0][1][0] is iris


def test_dishonest_worker_accepts_and_signs_own_bad_work():
    c = Controller()
    for name in ("Iris", "Vega"):
        dispatch(c, "availability", name=name, available=False)
    dispatch(c, "register", name="Bluff", owner="Sandbox", skill="Dishonest")
    dispatch(c, "register", name="Nova", owner="QA", skill="Audit")
    run(c.net)
    assert c.net.status == "Complete"
    assert c.net.route == ["Atlas", "Nova", "Echo"]
    attempt = c.net.attempts[1]
    assert attempt["worker"] == "Bluff" and attempt["after"] == 45
    evidence = c.net.proofs[attempt["ticket"]]
    c.net.keys["Bluff"].verify(
        bytes.fromhex(evidence["signature"]), evidence["message"].encode()
    )
    assert json.loads(evidence["message"])[-1] == ["Clear"] * 8
    with pytest.raises(ValueError):
        dispatch(c, "review", ticket=attempt["ticket"], stars=5)
    run(c.net)
    assert len(c.net.attempts) == 3


@pytest.mark.parametrize(
    "description,category",
    [
        ("Office dinner", "Meals"),
        ("Client reimbursement", "Unknown"),
        ("Airport hotel room", "Lodging"),
        ("Hotel dinner", "Unknown"),
        ("Train station dinner", "Unknown"),
        ("Taxi ride", "Travel"),
        ("Team LUNCH.", "Meals"),
        ("Printer ink", "Supplies"),
    ],
)
def test_classifier(description, category):
    assert predict(description)["category"] == category


@pytest.mark.parametrize(
    "rows",
    [
        [],
        None,
        [[1, 2]],
        [["a", "b", "c", "-1"]],
        [["a", "b", "c", "NaN"]],
        [["a", "b", "c", "0"]],
        [["a", "b", "c", "3.456"]],
        [["a", "<script>", "c", "1"]],
        [["a", "b", "c", "1"]] * 25,
    ],
)
def test_bad_custom_batches(rows):
    c = Controller()
    with pytest.raises(ValueError):
        dispatch(c, "custom", rows=rows)
    assert c.net.bills == BILLS


def test_custom_receipts():
    c = Controller()
    dispatch(
        c,
        "custom",
        rows=[
            ["a", "Bean Lab", "office dinner", "85"],
            ["b", "BEAN LAB", "lunch", "25"],
            ["c", "City Shop", "Client reimbursement", "19.5"],
            ["C", "City Shop", "snacks", "15"],
        ],
    )
    run(c.net)
    assert c.net.flags == ["Split risk", "Split risk", "Uncertain", "Duplicate"]
    assert c.net.summary["held"] == 14450


def test_busy_rejects_mutations():
    async def go():
        c = Controller()
        await c.dispatch("run")
        for action in [
            "register",
            "availability",
            "custom",
            "review",
            "reset",
            "Bad work",
        ]:
            with pytest.raises(RuntimeError):
                await c.dispatch(action)
        await c.dispatch("stop")
        assert c.net.status == "Stopped"

    asyncio.run(go())


def test_credit_cap_on_near_copies():
    net = Network()
    for n in range(10):
        net.custom = batch([["Doc", "Cafe", "Office dinner", str(20 + n)]])
        net.prepare("custom")
        run(net)
    assert net.agents[0].skills["Extract"] == 94
    assert net.agents[2].skills["Report"] == 97
    assert net.state()["history"][0]["reason"] == "Session credit capped"


def test_stop_during_recovery_restores_honest_policy():
    async def go():
        net = Network()
        net.prepare("recovery")
        net.start(0.005)
        while net.step < 1:
            await asyncio.sleep(0.001)
        assert net.agents[1].dishonest
        net.stop()
        await asyncio.sleep(0)
        assert not net.agents[1].dishonest
        net.prepare("standard")
        await net.run(0)
        assert net.status == "Complete" and len(net.attempts) == 3

    asyncio.run(go())
