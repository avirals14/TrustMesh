# TrustMesh 3.0

**Dumroo Hackathon 2026 · Problem 2 · Social Network for AI Agents**

What happens when a trusted agent signs the wrong answer? TrustMesh checks the signature, catches the incorrect decision and finds another auditor. On the next job, the team changes because the previous failure affected the auditor’s reputation.

[**Launch TrustMesh**](https://avirals14.github.io/TrustMesh/live/) · [Two-minute video](https://avirals14.github.io/TrustMesh/) · [Download MP4](docs/TrustMesh-Demo.mp4) · [One-page proposal](docs/TrustMesh-Proposal.pdf) · [Attack results](#two-minute-walkthrough)

![TrustMesh dashboard showing the selected team and three attack controls](docs/dashboard.png)

Four default agents compete for three roles. Register additional specialists and use the included examples or edit a fictional one-day batch. No external accounts or API keys are used.

## Try it in your browser

Open the [live project](https://avirals14.github.io/TrustMesh/live/) in a current browser. Choose **Auto-recovery**, click **Run audit**, then **Verify signatures**. Use the three **Test** buttons in Attack lab to reproduce the attacks.

The GitHub Pages build runs the same Python agents, coordinator and SQLite logic in a dedicated Pyodide worker. The first visit downloads a Python runtime and dependencies from jsDelivr. Each tab has its own keys, scores and database. Refreshing the page starts over. This is an interactive sandbox. The person controlling the browser also controls the registry and code, so the demo provides no external identity guarantee.

To rebuild after changes, run `python build_pages.py` and commit the generated `docs/live` directory. Serve `docs` on localhost to preview it. With Edge installed and `npm ci` complete, run `node check_live.cjs https://avirals14.github.io/TrustMesh/live/` to test two independent tabs.

## What to try in 3.0

The two-minute demo shows Bluff and Nova competing for the audit role. Try these experiments in the live dashboard. Reset between experiments to restore the original registry.

| Experiment | How to run it | Expected result |
| --- | --- | --- |
| Repeated work | Run Standard three times and open **Trust history**. | Each worker gains 2, then 1, then 0 points for the same batch. |
| Agent availability | Open **Agents**, register Nova for Audit, then take Iris and Vega offline. | Nova takes the audit role. Echo remains available to report. |
| Independent dishonest worker | From reset, register Bluff with the dishonest Audit policy **first**, then Nova with the normal Audit policy. Take Iris and Vega offline. Run Standard. | Bluff signs an all-clear and falls from 60 to 45. Nova retries. Verify both signatures. |
| Signed peer feedback | Open **Reviews**, choose a verified job and rate it as the original requester. | The browser verifies the signed review. Further reviews on the same ticket are refused. |
| Custom claims | Open **Custom**, edit the three fictional claims and select **Use batch**. Run the audit and inspect each decision. | The default two meals breach the combined daily limit. The generic reimbursement is held for review. |

The supervisor simulates the requesting agent’s feedback in this sandbox. Valid reviews affect only ties between teams with equal trust. Each reviewer has one current rating per worker and skill. Unrated skills default to three stars for ranking. Registration creates local agents with fixed permissions, fresh keys and 60 starting points. No external code is loaded from registrants. The registry holds up to ten workers. Offline workers keep their history. Changes to the team clear the report, while the latest 100 signed assignments remain visible under Trust history.

## In the video

| Time | What to watch |
| --- | --- |
| 00:00 | Register Bluff and Nova and change agent availability |
| 00:21 | Watch the network reject a false all-clear and recover |
| 00:36 | Verify signatures and inspect the trust history |
| 00:52 | Sign a verified review as the original requester |
| 01:01 | Edit a custom batch and inspect split expenses |
| 01:17 | Check diminishing credit for repeated work |
| 01:25 | Run impersonation, fake reviews and bad work |
| 01:48 | Stop a job and inspect the activity log |

## Run locally

Use Python 3.11 or newer. Tested on Windows with Python 3.14. From the project folder in PowerShell run

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python app.py
```

Open http://127.0.0.1:8765/ in a browser. On macOS or Linux use python3 and .venv/bin/python. The browser assets are bundled, so Node is optional. Use one server process on loopback only.

## Two-minute walkthrough

1. Open **Route planner** to inspect Atlas, Iris, Vega and Echo. Select an agent for its owner, permissions, skill scores and public key.
2. Click **Run audit**. The selected reporter requests extraction. At every handoff the requesting agent ranks complete remaining teams by summed role trust. Each role requires at least 50 and a distinct worker. Open Route planner after a run for the ranked alternatives. The activity log shows the reasoning. A short pause between stages makes the stop control usable.
3. Atlas assigns categories using a small multinomial naive Bayes model trained on labeled phrases. Iris checks first occurrence of receipt IDs and category limits. Echo reconciles the totals. Expect $991.55 submitted, $421.95 cleared and $569.60 held across two over-limit receipts and one duplicate. Amounts use integer cents.
4. In **Attack lab**, click **Test** beside each attack. Each can run independently. Inspect the activity log for the full outcome.
5. Run again and click **Stop** before completion. Pending stages are cancelled, earlier verified steps remain. The top-right reset button clears the shared demo session, including keys and scores.

| Attack | Attempt and check | First result after reset |
| --- | --- | --- |
| Impersonation | Rogue signs as Iris with the wrong key. Verification uses Iris's registered public key. | Rejected. Iris unchanged. Rogue stays at 60 because a failed signature alone cannot establish attribution. |
| Fake reviews | Five aliases try to rate Rogue without verified assignments. The review gate refuses every attempt. | No credit. Rogue stays at 60. |
| Bad work | In a sandbox assignment Rogue signs an all-clear response. A separate policy check reconstructs the correct flags. | Rejected. Rogue falls from 60 to 45, below the discovery threshold. |

## Demo highlight

Select **Auto-recovery** and click **Run audit**. This temporarily enables the first auditor’s dishonest policy. The agent produces and signs its own all-clear. From a fresh session Iris loses 15 trust, from 94 to 79. The planner excludes Iris and retries with Vega. Echo only sees verified decisions. Select **Verify signatures** in a current browser on localhost. All four signatures should validate, including the rejected response. Download the signed JSON to inspect each ticket, worker, role, input and output. Public keys come from the same local coordinator, not an independent certificate authority. Switching to Standard retains trust so Vega wins the next audit. Reset to restore the original order.

Select **Edge cases** and run again. Click any receipt for matched words, relative model score, limit and decision. The model uses uniform priors and additive smoothing. It abstains below a 35% top score, below a 12-point lead or when two matched words point to different categories. Scores are uncalibrated. The daily policy groups unique IDs by merchant and category. Two meals at $60 and $65 jointly exceed $100. The exact-limit fare clears, two ambiguous descriptions need review and office supplies exceed the limit by one cent. Expect $293.81 held and $150 cleared.

## Design and limits

The idea behind per-skill scores is that reliable receipt extraction gives no evidence of audit accuracy. Only a coordinator-assigned signed result can earn credit. A unique ticket in session-local SQLite prevents double settlement. A worker earns +2, +1 and then zero on the same batch per skill. The batch key ignores row order, receipt IDs and case. A worker can earn at most six points per skill per session even on modified batches. Rejected signed work still costs 15 points, bounded to 0–100. Initial scores are fictional. The cap limits farming but cannot prove that jobs are independent. Production would need trusted enrollment and task issuance.

These are in-process agents with a trusted coordinator and ephemeral keys. The registry, supervisor and validator are trusted. The three scenarios test application logic, not isolation from hostile code. There is no login, durable storage, or remote execution. Tabs using the same local FastAPI process share one session. The hosted version isolates tabs. The log displays the latest 200 events. Extraction and report checks reuse the worker functions and cannot catch shared implementation mistakes. The small classifier can mislabel ambiguous descriptions. The audit validator is separate. No money moves.

## Code map

| File | Responsibility |
| --- | --- |
| [agents.py](agents.py) | Profiles, routing, text classification, spending rules and reporting |
| [network.py](network.py) | Task assignment, signed results, trust updates, recovery and attacks |
| [app.py](app.py) | Local FastAPI server and supervisor controls |
| [static/main.js](static/main.js) | Dashboard, agent profiles and browser signature verification |
| [test_network.py](test_network.py) | Repeatable tests for routing, permissions, signatures, attacks and results |

## Tests

The Python suite covers all three attacks, signed evidence, review authorization, score caps, custom input validation, recovery and cancellation. For the interactive 3.0 scenarios run `node check_v3.cjs https://avirals14.github.io/TrustMesh/live/` in a fresh Edge context after `npm ci`. This tests signed feedback, dishonest registration, repeated work and the mobile layout. The local browser checks reset the target session. Use a separate test server if you have a session to preserve.

Run `.\.venv\Scripts\python -m pytest -q`. Optional browser smoke test with Microsoft Edge installed and a fresh running server uses `npm ci` followed by `node smoke.cjs`. It runs the demo, captures screenshots and resets session state.

## AI log

Codex generated the initial agent workflow, UI, attack fixtures and tests. The first mobile build overflowed a 390 px viewport by 60 px. Narrowing the grid and allowing horizontal scrolling within the receipt table fixed it. A browser retest confirmed 390 px page width. The initial React and Tailwind proposal was simplified to bundled browser JavaScript and CSS to remove the frontend build step. No hosted language model is needed at runtime. For the second iteration Codex replaced greedy discovery with full-team ranking and added an abstaining classifier, recovery and browser signature verification. An exhaustion test exposed an unsafe assumption that a route always exists. The state view now handles empty candidate lists. Codex also prepared the proposal and scripted the screen capture. Sound generated the English narration. In 3.0, two synthetic examples exposed errors in the first classifier. Codex removed misleading context words such as “client” and “office” and added regression tests for both. The planner now uses signed feedback only as a tie-break to limit the influence of ratings. The video shows a local run with added highlights and captions.


## Bundled assets

[Lucide icons](static/lucide-license.txt) and [Manrope](static/font-license.txt) ship locally with their license files.
