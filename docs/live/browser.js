const worker = new Worker("worker.js");
const pending = new Map();
let requestId = 0;
window.browserSession = new Promise((resolve, reject) => {
  function fail(error) {
    console.error(error);
    document.getElementById("loadMessage").textContent =
      "Couldn’t load the Python runtime. Check your connection and retry.";
    document.getElementById("retry").hidden = false;
    reject(error);
  }
  worker.onerror = fail;
  worker.onmessage = ({ data: msg }) => {
    if (msg.progress)
      document.getElementById("loadMessage").textContent = msg.progress;
    else if (msg.ready) resolve();
    else if (msg.id) {
      const p = pending.get(msg.id);
      pending.delete(msg.id);
      if (msg.error) p.reject(Error(msg.error));
      else p.resolve(msg.data);
    } else fail(msg.error);
  };
});
window.localCommand = (action, payload = null) =>
  new Promise((resolve, reject) => {
    const id = ++requestId;
    pending.set(id, { resolve, reject });
    worker.postMessage({ id, action: [action, payload] });
  });
