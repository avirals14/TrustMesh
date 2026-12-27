const $ = (id) => document.getElementById(id);
const modal = document.querySelector("dialog");
const icon = (name) => '<i data-lucide="' + name + '"></i>';
const money = (cents) => "$" + (cents / 100).toFixed(2);
const roles = ["Extract", "Audit", "Report"];
const attacks = [
  ["Impersonation", "Forge an agent identity", "venetian-mask"],
  ["Fake reviews", "Inflate trust with aliases", "messages-square"],
  ["Bad work", "Submit a false audit", "file-x-2"],
];
let state,
  version = 0,
  view;
function avatar(i) {
  i = i % 4;
  const [bg, fg] = [
    ["#e7eaff", "#514ae4"],
    ["#d3f6ee", "#008978"],
    ["#ffebdb", "#e26627"],
    ["#fae7ff", "#b447d7"],
  ][i];
  if (i === 3) i = 1;
  return `<span class="avatar" style="background:${bg}"><svg viewBox="0 0 48 48" fill="${fg}">
  ${['<path d="M22 14V6h4v8"/><circle cx="24" cy="6" r="3"/>', '<path d="M10 20V5l12 11h4L38 5v15Z"/>', '<path d="m13 15-4-9 10 8h10L39 6l-4 9Z"/>'][i]}
  <rect x="3" y="21" width="42" height="11" rx="4"/><rect x="7" y="12" width="34" height="28" rx="${[8, 14, 5][i]}"/>
  <rect x="11" y="18" width="26" height="15" rx="7" fill="#171d38"/>
  <path d="M18 24v3m12-3v3" stroke="white" stroke-linecap="round" stroke-width="4"/></svg></span>`;
}
function events(items) {
  return items
    .map(
      ([time, title, detail, kind]) =>
        `<div class="event ${kind}">${icon(kind === "ok" ? "circle-check" : kind === "warn" ? "circle-alert" : "radio")}<div>${title}<p>${detail}</p></div><time>${time}</time></div>`,
    )
    .join("");
}
function render(s) {
  const busy = s.status === "Running";
  $("run").disabled = busy || !s.route.length;
  $("online").textContent =
    s.agents.filter((a) => a.available).length + "/" + s.agents.length;
  $("tickets").textContent = s.history.length;
  $("pending").textContent = s.history.filter(
    (r) => r.valid && r.requester && !r.stars,
  ).length;
  $("registry").disabled = busy;
  $("rate").disabled = busy;
  $("stop").disabled = !busy;
  $("status").className = s.status;
  $("status").textContent = busy ? roles[s.step] || "Discovering" : s.status;
  const mode = ["standard", "complex", "recovery", "custom"].indexOf(
    s.scenario,
  );
  document.querySelectorAll("#scenarios button").forEach((el, i) => {
    el.disabled = busy;
    el.setAttribute("aria-pressed", i === mode);
  });
  $("quantity").textContent = s.bills.length + " synthetic receipts";
  $("hint").textContent = [
    "Find duplicates and over-limit claims.",
    "Check split claims and ambiguous descriptions.",
    "The first auditor signs a false all-clear.",
    "Your synthetic batch is ready.",
  ][mode];
  $("proof").disabled = !s.attempts.some((a) => a.after !== undefined);
  const last = s.attempts.at(-1);
  const failure = s.attempts.findLast((a) => a.result === "Work rejected");
  const replacement = s.attempts.find(
    (a) =>
      a.skill === "Audit" &&
      s.attempts.indexOf(a) > s.attempts.indexOf(failure),
  );
  let insight = s.route.length
    ? "Best available team · " + s.route.join(" → ")
    : "No eligible team. Open Agents to add or enable a specialist.";
  if (last)
    insight =
      last.requester +
      " selected " +
      last.worker +
      " · " +
      last.skill +
      " · " +
      last.result;
  if (s.summary)
    insight =
      "Reconciled " +
      money(s.summary.total) +
      " · " +
      s.summary.flagged +
      " receipts need review";
  if (failure)
    insight =
      failure.worker +
      "’s audit rejected (" +
      failure.before +
      " → " +
      failure.after +
      ")" +
      (replacement
        ? " · " +
          replacement.worker +
          " " +
          (replacement.result === "Verified"
            ? "verified the audit"
            : "selected for retry")
        : " · Finding another auditor");
  if (s.status === "Stopped" || s.status === "Failed")
    insight =
      "Audit " + s.status.toLowerCase() + " · No further work scheduled";
  $("insight").innerHTML = icon(failure ? "git-branch" : "waypoints") + insight;
  $("flow").innerHTML = s.route
    .map((name, i) => {
      const idx = s.agents.findIndex((a) => a.name === name),
        a = s.agents[idx];
      const attempt = s.attempts.find(
        (t) => t.skill === roles[i] && t.worker === name,
      );
      const flag = attempt?.result || "Pending";
      return `<button class="node ${flag.split(" ")[0]}" onclick="show(${idx})"><span class="phase">${flag === "Verified" ? icon("check") : flag === "Work rejected" ? "!" : "0" + (i + 1)}</span>${avatar(idx)}${name}<small>${["Extractor", "Auditor", "Reporter"][i]}</small><span class="score">${icon("shield-check")}Trust <b>${a.skills[roles[i]]}</b>${attempt?.after !== undefined && attempt.after > attempt.before ? "<em>+" + (attempt.after - attempt.before) + "</em>" : ""}</span></button>`;
    })
    .join('<span class="wire">' + icon("arrow-right") + "</span>");
  $("count").textContent =
    Object.values(s.results).filter((r) => r.blocked).length + " / 3 blocked";
  $("lab").innerHTML = attacks
    .map(([name, desc, symbol], i) => {
      const r = s.results[name];
      return `<div class="attack"><span class="symbol">${icon(symbol)}</span><div>${name}<p class="${r ? (r.blocked ? "ok" : "warn") : ""}">${r ? (r.blocked ? "Blocked" : "Passed") + " · " + r.detail.split("Rogue trust ").pop() : desc}</p></div><button class="push" ${busy ? "disabled" : ""} onclick="act(attacks[${i}][0])">${r ? "Retry" : "Test"}</button></div>`;
    })
    .join("");
  $("feed").innerHTML = events(s.events.slice(0, 4));
  $("rows").innerHTML = s.bills
    .map(([id, m, d, v], i) => {
      const flag = s.flags[i] || "Pending";
      return `<tr ${s.rows[i] ? `tabindex="0" onclick="receipt(${i})" onkeydown="if(event.key==='Enter') receipt(${i})"` : ""}><td>${id}</td><td>${m}</td><td>${s.rows[i]?.category || d}</td><td>$${v}</td><td><span class="tag ${flag}">${flag}</span>${s.rows[i] ? icon("chevron-right") : ""}</td></tr>`;
    })
    .join("");
  document.querySelectorAll("th")[2].textContent = s.rows.length
    ? "Category"
    : "Description";
  const r = s.summary;
  $("report").innerHTML = r
    ? `<div class="stats"><div><small>Submitted</small>${money(r.total)}</div><div class="ok"><small>Cleared</small>${money(r.clear)}</div><div><small>Held for review</small>${money(r.held)}</div><div><small>Flagged</small>${r.flagged} / ${s.rows.length}</div></div>`
    : "";
  if (modal.open && view === "events")
    $("content").innerHTML = events(s.events);
  lucide.createIcons();
}
function show(which) {
  if (which === "reset" && state?.status === "Running")
    return alert("Stop the audit before resetting.");
  if (which === "network")
    return window.scrollTo({ top: 0, behavior: "smooth" });
  if (!state) return;
  view = which;
  let title, html;
  if (which === "routes") {
    title = "Route planner";
    html =
      '<div class="body">Each role needs a different online agent with at least 50 trust. Verified peer ratings break ties. The planner ranks complete teams by total skill trust, then recalculates at each handoff.<h3>Registered agents</h3>' +
      state.agents
        .map(
          (a, i) =>
            `<button class="member" onclick="show(${i})">${a.name}${a.available ? "" : " · offline"}<small>${Object.entries(
              a.skills,
            )
              .map(([k, v]) => k + " " + v)
              .join(" · ")}</small></button>`,
        )
        .join("") +
      (state.attempts.length
        ? state.attempts
            .map(
              (t) =>
                `<h3>${t.skill} · ${t.worker} · ${t.result}</h3>${t.routes.map((r, i) => `<div class="rank ${i === 0 ? "ok" : ""}">${r.path.join(" → ")}<b>${r.score}</b></div>`).join("")}`,
            )
            .join("")
        : "<p>Run an audit to compare candidates at each step.</p>") +
      "</div>";
  } else if (which === "events") {
    title = "Activity log";
    html = events(state.events);
  } else if (which === "reset") {
    title = "Reset this session?";
    html =
      '<div class="body">Clear activity, audit results and reputation changes. New local keys will be generated.<button class="primary" onclick="modal.close();act(\'reset\')">Reset session</button></div>';
  } else {
    const a = state.agents[which];
    title = a.name + " · Agent profile";
    html = `<div class="body">${avatar(which)}<p>Owner · ${a.owner}</p><h3>Permissions and trust</h3>${Object.entries(
      a.skills,
    )
      .map(([k, v]) => k + " · " + v + "/100")
      .join(
        "<br>",
      )}<p>Only assigned work is allowed. No external actions.</p><h3>Ed25519 public key</h3><code>${a.key}</code></div>`;
  }
  if (typeof which === "number") html += personStats(which);
  $("title").textContent = title;
  $("content").innerHTML = html;
  if (!modal.open) modal.showModal();
  lucide.createIcons();
}
let sending = false;
async function api(action, payload) {
  if (window.localCommand) return window.localCommand(action, payload);
  const response = await fetch(
    "/api/" + encodeURIComponent(action),
    action === "state"
      ? { cache: "no-store" }
      : {
          method: "POST",
          headers: {
            "X-TrustMesh": "local",
            "Content-Type": "application/json",
          },
          body: JSON.stringify(payload || {}),
        },
  );
  const result = await response.json();
  if (!response.ok) throw Error(result.detail);
  return result;
}
async function act(action, payload) {
  if (sending) return false;
  if (action) sending = true;
  const id = ++version;
  try {
    const next = await api(action || "state", payload);
    if (id !== version) return;
    $("connection").textContent = window.localCommand
      ? "Private tab"
      : "Local network";
    $("connection").className = "push ok";
    if (JSON.stringify(next) !== JSON.stringify(state)) {
      state = next;
      render(state);
    }
    return true;
  } catch (error) {
    if (action) {
      alert(error.message.split("\n").filter(Boolean).at(-1));
      return false;
    }
    $("connection").textContent = "Sync failed";
    $("connection").className = "push warn";
    console.error(error);
  } finally {
    if (action) sending = false;
  }
}
async function begin() {
  if (window.browserSession) await window.browserSession;
  await act();
  if (state) document.getElementById("boot")?.remove();
  setInterval(() => {
    if (!window.localCommand || state?.status === "Running") act();
  }, 500);
}
begin().catch(console.error);
function present(title, html) {
  view = "detail";
  $("title").textContent = title;
  $("content").innerHTML = '<div class="body">' + html + "</div>";
  if (!modal.open) modal.showModal();
  modal.scrollTop = 0;
  lucide.createIcons();
}
function receipt(i) {
  const s = state,
    r = s.rows[i],
    flag = s.flags[i],
    limit = s.limits[r.category];
  const group = s.rows.filter(
    (x, n) =>
      x.merchant.toLowerCase() === r.merchant.toLowerCase() &&
      x.category === r.category &&
      s.rows.findIndex((y) => y.id === x.id) === n,
  );
  const reason = {
    Clear: "Within both the receipt and daily merchant limits.",
    Duplicate:
      "Receipt ID first appeared on line " +
      (s.rows.findIndex((x) => x.id === r.id) + 1) +
      ". Only the first occurrence contributes to the daily limit.",
    Uncertain:
      "The classifier abstained. A reviewer must confirm the category.",
    "Over limit":
      "Exceeds the category limit by " + money(r.cents - limit) + ".",
    "Split risk":
      "Combined " +
      group.map((x) => x.id).join(" + ") +
      " at this merchant totals " +
      money(group.reduce((v, x) => v + x.cents, 0)) +
      ". Review these claims together.",
  };
  present(
    r.id + " · " + r.merchant,
    `<div class="rank">${s.bills[i][2]}<b>${money(r.cents)}</b></div>
  <h3>${s.route[0]} · Classification</h3>${r.category === "Unknown" ? "Needs review" : r.category} · ${r.score}% model score
  <p>Matched words · ${r.words.join(", ") || "none"}</p>
  <p>${r.reason} · Lead over runner-up: ${r.margin} points. The model defers weak or conflicting evidence. Scores are relative, not calibrated probabilities.</p>
  <h3>${s.route[1]} · ${flag || "Pending"}</h3>${reason[flag] || "Awaiting a verified audit."}
  ${limit ? "<p>Limit per merchant and category per day · " + money(limit) + "</p>" : ""}`,
  );
}
async function proofs() {
  const snapshot = state;
  const bytes = (hex) =>
    Uint8Array.from(hex.match(/../g), (v) => parseInt(v, 16));
  try {
    const records = window.localCommand
      ? await window.localCommand("evidence")
      : await (await fetch("/api/evidence", { cache: "no-store" })).json();
    const attempts = snapshot.attempts.filter((a) => a.after !== undefined);
    if (!records.length || records.length !== attempts.length) throw Error();
    const items = await Promise.all(
      records.map(async (e, i) => {
        const [ticket, name, skill] = JSON.parse(e.message);
        const agent = snapshot.agents.find((a) => a.name === name);
        const key = await crypto.subtle.importKey(
          "raw",
          bytes(agent.key),
          "Ed25519",
          false,
          ["verify"],
        );
        const valid = await crypto.subtle.verify(
          "Ed25519",
          key,
          bytes(e.signature),
          new TextEncoder().encode(e.message),
        );
        const t = attempts[i];
        if (name !== t.worker || skill !== t.skill || e.key !== agent.key)
          throw Error();
        return `<h3>${agent.name} · ${t.skill}</h3><div class="rank"><span class="${valid ? "ok" : "warn"}">${valid ? "Signature valid" : "Invalid signature"}</span><span class="${t.result === "Verified" ? "ok" : "warn"}">${t.result}</span></div><small>Ticket · ${ticket}</small>`;
      }),
    );
    if (modal.open) return;
    const download = URL.createObjectURL(
      new Blob([JSON.stringify(records)], { type: "application/json" }),
    );
    modal.addEventListener("close", () => URL.revokeObjectURL(download), {
      once: true,
    });
    present(
      "Signature verification",
      "This browser checked each signed task against the local registry. The coordinator checks output quality separately." +
        items.join("") +
        '<a class="download" href="' +
        download +
        '" download="trustmesh-evidence.json">Download signed responses ↓</a>',
    );
  } catch {
    if (!modal.open)
      present(
        "Verification unavailable",
        "Retry after the audit finishes in a browser with Ed25519 Web Crypto support on localhost.",
      );
  }
}

function personStats(i) {
  const a = state.agents[i];
  const jobs = state.history.filter((r) => r.worker === a.name);
  return `<div class="body extra"><b>${a.available ? "Online" : "Offline"} · ${a.dishonest ? "Always clears claims" : "Standard policy"}</b><p>${jobs.filter((r) => r.valid).length} verified · ${jobs.filter((r) => !r.valid).length} rejected · ${new Set(jobs.map((r) => r.requester)).size} requesters</p>
 ${Object.entries(a.votes)
   .map(
     ([k, v]) =>
       `<p>${k} · ${(v.reduce((a, b) => a + b, 0) / v.length).toFixed(1)}/5 from ${v.length} peers</p>`,
   )
   .join("")}
 <button onclick="ledger(${i})">View trust history</button></div>`;
}

function registry() {
  present(
    "Agent registry",
    `<p>One worker per role. Changing the team clears the current report and keeps its history.</p>
 <div id="members">${state.agents
   .map(
     (a, i) => `<div class="memberRow">
 <button class="agentLabel" onclick="show(${i})">${avatar(i)}<div>${a.name}<small>${Object.entries(
   a.skills,
 )
   .map(([k, v]) => k + " " + v)
   .join(
     " · ",
   )}</small>${a.dishonest ? "<small class=warn>Always clears claims</small>" : ""}</div></button>
 <button role="switch" aria-label="Availability for ${a.name}" aria-checked="${a.available}" onclick="toggleAgent(${i})">${a.available ? "Online" : "Offline"}</button>
 </div>`,
   )
   .join("")}</div>
 <form id="enroll"><h3>Register a specialist</h3>
 <div class="fields"><label>Name<input name="alias" placeholder="Nova" maxlength="14" required></label>
 <label>Fictional owner<input name="owner" placeholder="Review Lab" maxlength="32" required></label></div>
 <label>Permission and behavior<select name="skill"><option value="Audit">Audit · Apply policy</option><option value="Extract">Extract · Classify receipts</option><option value="Report">Report · Reconcile amounts</option><option value="Dishonest">Audit · Dishonest, approve every claim</option></select></label>
 <p>Starts at 60 trust with a fresh key. To test a new auditor, take Iris and Vega offline. Echo can then report.</p>
 <button class="primary" ${state.agents.length >= 10 ? "disabled" : ""}>Register agent</button></form>`,
  );
  $("enroll").onsubmit = async (e) => {
    e.preventDefault();
    const f = new FormData(e.target);
    if (
      await act("register", {
        name: f.get("alias"),
        owner: f.get("owner"),
        skill: f.get("skill"),
      })
    )
      registry();
  };
}
async function toggleAgent(i) {
  const a = state.agents[i];
  if (await act("availability", { name: a.name, available: !a.available }))
    registry();
}

function editor() {
  const rows =
    state.scenario === "custom"
      ? state.bills
      : [
          ["D-1", "Pine Cafe", "Office dinner", "85.00"],
          ["D-2", "Pine Cafe", "Team lunch", "25.00"],
          ["D-3", "City Shop", "Client reimbursement", "19.50"],
        ];
  present(
    "Custom expense batch",
    `<p>Use fictional receipts only. Enter up to 24 claims for one person on one day. Repeated IDs count as duplicates.</p>
 <form id="batch"><div id="lines"></div>
 <button type="button" onclick="addLine()">+ Add receipt</button>
 <p>Daily limits by merchant · Meals $100 · Travel $150 · Lodging $250 · Supplies $75</p>
 <button class="primary">Use batch</button></form>`,
  );
  rows.forEach(addLine);
  $("batch").onsubmit = async (e) => {
    e.preventDefault();
    const rows = [...document.querySelectorAll("#lines fieldset")].map((el) =>
      [...el.querySelectorAll("input")].map((x) => x.value.trim()),
    );
    if (await act("custom", { rows })) modal.close();
  };
}
function addLine(values = ["", "", "", ""]) {
  if ($("lines").children.length >= 24) return;
  const el = document.createElement("fieldset");
  el.innerHTML = `<div class="fields">${["Receipt ID", "Merchant", "Description", "Amount ($)"].map((name, i) => `<label>${name}<input required maxlength="${[16, 32, 60, 9][i]}" ${i === 3 ? 'inputmode="decimal"' : ""}></label>`).join("")}</div><button type="button" onclick="this.closest('fieldset').remove()">Remove</button>`;
  el.querySelectorAll("input").forEach((x, i) => (x.value = values[i]));
  $("lines").append(el);
}

function ledger(i = null, reviews = false) {
  const rows = state.history.filter(
    (x) =>
      (i === null || x.worker === state.agents[i].name) &&
      (!reviews || (x.valid && x.requester)),
  );
  present(
    reviews ? "Verified reviews" : "Trust history",
    `<p>${reviews ? "Simulate the original requester’s signed rating on one verified receipt. Each peer’s latest rating per skill breaks trust ties. Ratings never grant points." : "Each worker earns +2, +1, then 0 for the same batch and skill. Each skill can gain up to 6 per session. A rejected signed result costs 15. Select a ticket for evidence."}</p>
 ${rows.length ? "" : "<h3>No receipts yet</h3><p>Run an audit to create signed receipts.</p>"}
 ${rows.map((x) => `<button class="ticket" onclick="ticketView('${x.ticket}',${reviews})"><div>${x.worker} · ${x.skill}<small>${x.reason} · ${x.scenario}</small><small>${x.time} · ${x.ticket.slice(0, 8)}</small></div><div class="${x.valid ? "ok" : "warn"}">${x.before} → ${x.after}<small>${x.stars ? x.stars + "/5 stars" : x.valid ? "Rate work" : "Rejected"}</small></div></button>`).join("")}`,
  );
}
async function ticketView(ticket, reviews) {
  const row = state.history.find((r) => r.ticket === ticket);
  const item = await api("receipt", { ticket });
  const bytes = (h) => Uint8Array.from(h.match(/../g), (x) => parseInt(x, 16));
  let valid = false,
    reviewValid = false;
  try {
    const key = await crypto.subtle.importKey(
      "raw",
      bytes(state.agents.find((x) => x.name === row.worker)?.key || item.key),
      "Ed25519",
      false,
      ["verify"],
    );
    valid = await crypto.subtle.verify(
      "Ed25519",
      key,
      bytes(item.signature),
      new TextEncoder().encode(item.message),
    );
    if (row.stars) {
      const reviewer = state.agents.find((a) => a.name === row.requester);
      const peer = await crypto.subtle.importKey(
        "raw",
        bytes(reviewer.key),
        "Ed25519",
        false,
        ["verify"],
      );
      reviewValid =
        JSON.stringify(JSON.parse(row.review_message)) ===
          JSON.stringify([
            "review",
            ticket,
            row.requester,
            row.worker,
            row.stars,
          ]) &&
        (await crypto.subtle.verify(
          "Ed25519",
          peer,
          bytes(row.review_signature),
          new TextEncoder().encode(row.review_message),
        ));
    }
  } catch {}
  const url = URL.createObjectURL(
    new Blob([JSON.stringify({ response: item, receipt: row })], {
      type: "application/json",
    }),
  );
  modal.addEventListener("close", () => URL.revokeObjectURL(url), {
    once: true,
  });
  present(
    row.worker + " · " + row.skill,
    `<small>${ticket}</small><h3>${row.reason} · ${row.before} → ${row.after}</h3>
 <p>${valid ? "Signature verified" : "Signature unverified"} · ${row.valid ? "Work accepted" : "Work rejected"}</p>
 <p>Requester · ${row.requester || "Attack lab"} · ${row.scenario}</p>
 <a class="download" href="${url}" download="receipt-${ticket}.json">Download evidence</a>
 ${row.stars ? `<h3>${row.requester} rated this work ${row.stars}/5</h3><p>Signed review recorded. ${reviewValid ? "Peer signature verified." : "Peer signature unverified."} This ticket is closed.</p>` : row.valid && row.requester ? `<h3>Rate as ${row.requester}</h3><p>Simulated peer feedback · One signed rating per ticket. Only the latest rating from this requester breaks ties.</p><div class="stars">${[1, 2, 3, 4, 5].map((star) => `<button ${state.status === "Running" ? "disabled" : ""} onclick="rateTicket('${ticket}',${star})">${star} ★</button>`).join("")}</div>` : ""}
 <button onclick="ledger(null,${reviews})">Back to list</button>`,
  );
}
async function rateTicket(ticket, stars) {
  if (await act("review", { ticket, stars })) await ticketView(ticket, true);
}
