// Each tab owns its Python runtime, ephemeral signing keys and SQLite database.
const root = "https://cdn.jsdelivr.net/pyodide/v0.29.3/full/";
async function start() {
  importScripts(root + "pyodide.js");
  const py = await loadPyodide({ indexURL: root });
  postMessage({ progress: "Loading signing tools and SQLite…" });
  const files = ["inputs.py", "agents.py", "network.py", "controller.py"];
  await Promise.all([
    py.loadPackage(["cryptography", "sqlite3"]),
    ...files.map(async (name) => {
      const res = await fetch(name);
      if (!res.ok) throw Error(name);
      py.FS.writeFile(name, await res.text());
    }),
  ]);
  postMessage({ progress: "Creating a private agent session…" });
  py.runPython(`
import json
from controller import Controller
session = Controller()
async def dispatch(command):
    action, payload = json.loads(command)
    return json.dumps(await session.dispatch(action, payload))
`);
  const dispatch = py.globals.get("dispatch");
  onmessage = async ({ data: { id, action } }) => {
    try {
      postMessage({
        id,
        data: JSON.parse(await dispatch(JSON.stringify(action))),
      });
    } catch (err) {
      postMessage({ id, error: String(err) });
    }
  };
  postMessage({ ready: true });
}
start().catch((err) => postMessage({ error: String(err) }));
