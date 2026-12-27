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
  $("run").disabled = busy;
  $("stop").disabled = !busy;
  $("status").className = s.status;
  $("status").textContent = busy ? roles[s.step] || "Discovering" : s.status;
  const mode = ["standard", "complex", "recovery"].indexOf(s.scenario);
  document.querySelectorAll("#scenarios button").forEach((el, i) => {
    el.disabled = busy;
    el.setAttribute("aria-pressed", i === mode);
  });
  $("quantity").textContent = s.bills.length + " synthetic receipts";
  $("hint").textContent = [
    "Find duplicates and over-limit claims.",
    "Check split claims and ambiguous descriptions.",
    "The first auditor will sign a false all-clear.",
  ][mode];
  $("proof").disabled = !s.attempts.some((a) => a.after !== undefined);
  const last = s.attempts.at(-1);
  const failure = s.attempts.find((a) => a.result === "Work rejected");
  const replacement = s.attempts.find(
    (a) => a.skill === "Audit" && a !== failure,
  );
  let insight = s.route.length
    ? "Best available team · " + s.route.join(" → ")
    : "No eligible team. Reset the session to restore trust.";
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
      '<div class="body">Each role needs a different agent with at least 50 trust. The planner ranks complete teams by total skill trust, then recalculates at each handoff.<h3>Registered agents</h3>' +
      state.agents
        .map(
          (a, i) =>
            `<button class="member" onclick="show(${i})">${a.name}<small>${Object.entries(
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
  $("title").textContent = title;
  $("content").innerHTML = html;
  if (!modal.open) modal.showModal();
  lucide.createIcons();
}
async function act(action) {
  const id = ++version;
  try {
    let next;
    if (window.localCommand) {
      next = await window.localCommand(action || "state");
    } else {
      const response = await fetch(
        "/api/" + encodeURIComponent(action || "state"),
        action
          ? { method: "POST", headers: { "X-TrustMesh": "local" } }
          : { cache: "no-store" },
      );
      if (!response.ok) throw Error(response.status);
      next = await response.json();
    }
    if (id !== version) return;
    $("connection").textContent = window.localCommand
      ? "Private tab"
      : "Local network";
    $("connection").className = "push ok";
    if (JSON.stringify(next) !== JSON.stringify(state)) {
      state = next;
      render(state);
    }
  } catch (error) {
    $("connection").textContent = "Sync failed";
    $("connection").className = "push warn";
    console.error(error);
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
  modal.showModal();
  lucide.createIcons();
}
function receipt(i) {
  const s = state,
    r = s.rows[i],
    flag = s.flags[i],
    limit = s.limits[r.category];
  const group = s.rows.filter(
    (x, n) =>
      x.merchant === r.merchant &&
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
      ". Review both claims together.",
  };
  present(
    r.id + " · " + r.merchant,
    `<div class="rank">${s.bills[i][2]}<b>${money(r.cents)}</b></div>
  <h3>${s.route[0]} · Classification</h3>${r.category === "Unknown" ? "Needs review" : r.category} · ${r.score}% model score
  <p>Matched words · ${r.words.join(", ") || "none"}</p>
  <p>Naive Bayes abstains below 35%. This score compares four categories and is not a calibrated accuracy estimate.</p>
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
