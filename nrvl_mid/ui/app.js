const $ = (id) => document.getElementById(id);
const items = new Map();
const api = () => window.pywebview.api;
const LABEL = { waiting: "Waiting", working: "◌ Working", done: "✓ Done", empty: "! Empty", failed: "✕ Failed", stopped: "■ Stopped" };
let selected = null, busy = false, toastTimer;

function toast(message) {
  $("toast").textContent = message;
  $("toast").hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => ($("toast").hidden = true), 2500);
}

function addItems(added) {
  document.body.classList.remove("over");
  if (!added.length) return toast("No new supported files found");
  for (const file of added) {
    const li = document.createElement("li");
    const button = document.createElement("button");
    button.innerHTML = '<span class="tag"></span><span class="text"><b></b><small></small></span><span class="st"></span>';
    button.querySelector(".tag").textContent = file.ext;
    button.querySelector("b").textContent = file.name;
    button.title = file.name;
    button.onclick = () => select(file.id);
    li.append(button);
    $("list").append(li);
    items.set(file.id, { button });
    setStatus(file.id, "waiting", "");
  }
  document.body.classList.remove("empty");
  if (selected === null) select(added[0].id);
  pump();
}

function setStatus(id, status, message) {
  const item = items.get(id);
  item.status = status;
  item.message = message;
  item.button.className = status === "empty" ? "empty-result" : status;
  item.button.querySelector("small").textContent = message;
  item.button.querySelector(".st").textContent = LABEL[status];
  const counts = {};
  for (const i of items.values()) counts[i.status] = (counts[i.status] || 0) + 1;
  $("counts").textContent = Object.entries(counts).map(([k, n]) => `${n} ${k}`).join(" · ");
  if (id === selected) select(id);
}

// One file at a time, so status is accurate and large batches stay responsive.
async function pump() {
  if (busy || installing) return;
  busy = true;
  let speechDeclined = false;
  $("clear").disabled = $("install").disabled = true;
  $("stop").hidden = false;
  for (let next; (next = [...items].find(([, i]) => i.status === "waiting")); ) {
    const id = next[0];
    setStatus(id, "working", "Converting…");
    try {
      let result = await api().convert(id);
      if (result.status === "need_model" && !speechDeclined) {
        if (await askForModel()) result = await api().convert(id);
        else speechDeclined = true;
      }
      if (result.status === "need_model") result = { status: "failed", message: "Speech model not downloaded" };
      items.get(id).info = result.info;
      setStatus(id, result.status, result.message);
    } catch {
      setStatus(id, "failed", "Unexpected error");
    }
  }
  busy = false;
  $("clear").disabled = $("install").disabled = false;
  $("stop").hidden = true;
}

function progressItem(id, text) {
  const item = items.get(id);
  if (item?.status === "working") item.button.querySelector("small").textContent = item.message = text;
}

function stopAll() {
  for (const [id, item] of items) if (item.status === "waiting") setStatus(id, "stopped", "Stopped");
  api().stop();
}

function modelProgress(percent) {
  $("modelBar").value = percent;
  $("modelStatus").textContent = `Downloading… ${percent}%`;
}

// Resolves true once the model is there.
function askForModel() {
  $("modelBar").hidden = true;
  $("modelStatus").textContent = "";
  $("modelYes").disabled = false;
  $("model").showModal();
  return new Promise((resolve) => {
    const close = (ok) => { $("model").close(); resolve(ok); };
    $("modelNo").onclick = () => { api().stop(); close(false); };
    $("model").oncancel = () => { api().stop(); resolve(false); };
    $("modelYes").onclick = async () => {
      $("modelYes").disabled = true;
      $("modelBar").hidden = false;
      modelProgress(0);
      const error = await api().download_model();
      if (!error) return close(true);
      $("modelStatus").textContent = error;
      $("modelYes").disabled = false;
    };
  });
}

async function select(id) {
  selected = id;
  for (const [key, i] of items) i.button.setAttribute("aria-current", key === id);
  const item = items.get(id);
  const done = item.status === "done";
  $("copy").disabled = $("reveal").disabled = $("saveAs").disabled = !done;
  $("info").textContent = done ? item.info : "";
  if (!done) {
    $("rendered").textContent = item.message || "Waiting to convert";
    $("source").textContent = "";
    return;
  }
  const preview = await api().preview(id);
  if (selected !== id) return;
  $("rendered").innerHTML = preview.html; // safe: rendered with raw HTML disabled
  $("source").textContent = preview.markdown;
  $("rendered").scrollTop = $("source").scrollTop = 0;
}

function tab(source) {
  $("source").hidden = !source;
  $("rendered").hidden = source;
  $("tabSource").setAttribute("aria-pressed", source);
  $("tabPreview").setAttribute("aria-pressed", !source);
}

$("pickFiles").onclick = $("add").onclick = () => api().choose_files();
$("pickFolder").onclick = $("addFolder").onclick = () => api().choose_folder();
$("tabPreview").onclick = () => tab(false);
$("tabSource").onclick = () => tab(true);
$("copy").onclick = () => api().copy(selected).then(() => toast("Copied"), () => toast("Could not copy"));
$("reveal").onclick = async () => (await api().reveal(selected)) || toast("The file was moved or deleted");
$("openOut").onclick = async () => (await api().open_output(selected)) || toast("Nothing saved yet");
$("saveAs").onclick = async () => { const m = await api().save_as(selected); if (m) toast(m); };
$("clear").onclick = async () => {
  await api().clear();
  items.clear();
  selected = null;
  $("list").textContent = $("counts").textContent = "";
  document.body.classList.add("empty");
};
$("stop").onclick = stopAll;
$("merge").onclick = async () => {
  const ids = [...items].filter(([, i]) => i.status === "done").map(([id]) => id);
  if (!ids.length) return toast("Nothing converted yet");
  const message = await api().merge(ids);
  if (message) toast(message);
};
let watching = false;
$("watch").onclick = async () => {
  const name = watching ? await api().unwatch() : await api().watch();
  if (!watching && !name) return;
  watching = !watching;
  $("watch").textContent = watching ? `Stop watching ${name}` : "Watch a folder…";
};
$("dest").onchange = async ({ target }) => {
  if (target.value === "source") return api().use_source_dir();
  if (target.value !== "pick") return;
  const name = await api().choose_out_dir();
  let option = $("chosen");
  // Cancelled: the previous destination stays.
  if (!name) return (target.value = option ? "chosen" : "source");
  if (!option) {
    option = new Option("", "chosen");
    option.id = "chosen";
    target.add(option, 1);
  }
  option.textContent = `Folder: ${name}`;
  target.value = "chosen";
};
$("aboutBtn").onclick = async () => {
  $("version").textContent = await api().version();
  $("about").showModal();
};
$("repo").onclick = () => api().open_repo();
$("closeAbout").onclick = () => $("about").close();
$("licensesBtn").onclick = async () => {
  $("licenses").textContent = await api().licenses();
  $("licenses").hidden = false;
};

// Updates.
let installing = false;

function updateProgress(percent, text) {
  $("bar").value = percent;
  $("updateStatus").textContent = percent < 100 ? `${text}… ${percent}%` : `${text}…`;
}

async function checkForUpdate(manual) {
  if (manual) $("checkStatus").textContent = "Checking…";
  const result = await api().check_update();
  if (result.status !== "available") {
    if (manual) $("checkStatus").textContent = result.status === "current" ? "You have the latest version." : "Could not check. Are you online?";
    return;
  }
  $("checkStatus").textContent = "";
  $("current").textContent = await api().version();
  $("updateTitle").textContent = `Version ${result.version} is available`;
  $("updateBtn").textContent = `Update to ${result.version}`;
  $("updateBtn").hidden = false;
  $("notes").innerHTML = result.html; // safe: rendered with raw HTML disabled
  $("install").hidden = !result.installable;
  $("download").hidden = result.installable;
  $("about").close();
  $("update").showModal();
}

$("checkUpdate").onclick = () => checkForUpdate(true);
$("updateBtn").onclick = () => $("update").showModal();
$("later").onclick = () => $("update").close();
$("download").onclick = () => api().open_download_page();
$("install").onclick = async () => {
  installing = true;
  $("install").disabled = $("later").disabled = true;
  $("bar").hidden = false;
  updateProgress(0, "Downloading");
  const error = await api().install_update();
  if (!error) return;
  installing = false;
  $("install").disabled = $("later").disabled = false;
  $("bar").hidden = true;
  $("updateStatus").textContent = error;
  $("download").hidden = false;
};
$("update").addEventListener("cancel", (e) => installing && e.preventDefault());
$("autoCheck").onchange = (e) => api().set_auto_check(e.target.checked);
window.addEventListener("pywebviewready", async () => {
  $("autoCheck").checked = await api().auto_check();
  if ($("autoCheck").checked) checkForUpdate(false);
});
$("notes").onclick = (e) => e.target.closest("a") && e.preventDefault();

// Links in a converted document must not navigate the app away.
$("rendered").onclick = (e) => e.target.closest("a") && e.preventDefault();
document.addEventListener("dragover", (e) => { e.preventDefault(); document.body.classList.add("over"); });
document.addEventListener("dragleave", (e) => e.relatedTarget || document.body.classList.remove("over"));
document.addEventListener("drop", (e) => { e.preventDefault(); document.body.classList.remove("over"); });
