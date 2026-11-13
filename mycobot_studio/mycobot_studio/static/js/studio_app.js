/* myCobot Studio front end: robot model, Blockly workspace, jog panel, vision and speech panels, console. */
const $ = (s) => document.querySelector(s);
const $$ = (s) => Array.from(document.querySelectorAll(s));

let lastStatus = null;
let logSeq = 0;

function toast(msg, bad = true) {
  const t = $("#toast");
  t.textContent = msg;
  t.className = bad ? "show bad" : "show";
  clearTimeout(t._h);
  t._h = setTimeout(() => (t.className = ""), 3500);
}

async function api(path, data) {
  const opts = data === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) };
  const r = await fetch("/api/" + path, opts);
  const j = await r.json().catch(() => ({}));
  if (!r.ok) { toast(j.error || r.statusText); throw new Error(j.error || r.statusText); }
  return j;
}
const cmd = (name, ...args) => api("cmd", { name, args }).catch(() => {});

// ------------------------------------------------------------ Blockly
const ws = Blockly.inject("blocklyDiv", {
  toolbox: TOOLBOX, trashcan: true, renderer: "zelos",
  grid: { spacing: 20, length: 3, colour: "#e3e6ea", snap: true },
  zoom: { controls: true, wheel: true, startScale: 0.8 },
  move: { scrollbars: true, drag: true, wheel: false },
});

function generate() {
  const code = python.pythonGenerator.workspaceToCode(ws);
  $("#code").value = code;
  return code;
}
let saveTimer;
ws.addChangeListener((e) => {
  if (e.isUiEvent) return;
  generate();
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => localStorage.setItem("mcstudio.ws", JSON.stringify(Blockly.serialization.workspaces.save(ws))), 400);
});
function loadWorkspace(state) {
  Blockly.serialization.workspaces.load(state, ws);
  generate();
}
// A camera-less robot gets a starter without the AiKit blocks (they would fail at run time).
let starterLoaded = false;
function starterFor(p) {
  return p && p.has_camera ? STARTER : (window.STARTER_NO_CAMERA || STARTER);
}
try {
  const saved = localStorage.getItem("mcstudio.ws");
  loadWorkspace(saved ? JSON.parse(saved) : STARTER);
  starterLoaded = !saved;
} catch (e) { loadWorkspace(STARTER); starterLoaded = true; }

// ------------------------------------------------------------ robot model (profile)
let profile = null;
let profiles = [];
function applyProfile(p) {
  profile = window.STUDIO_PROFILE = p;
  $("#model").value = p.id;
  $("#aboutModel").value = p.id;
  $("#baud").innerHTML = p.baud_options.map((b) => `<option>${b}</option>`).join("");
  $("#baud").value = String(p.default_baud);
  const row = (kind, i, label) =>
    `<div class="jr"><span>${label}</span><button data-${kind}="${i}" data-dir="-1">−</button><b id="${kind === "joint" ? "j" : "c"}${i}">—</b><button data-${kind}="${i}" data-dir="1">+</button></div>`;
  $("#jointRows").innerHTML = Array.from({ length: p.joint_count }, (_, k) => row("joint", k + 1, "J" + (k + 1))).join("");
  $("#axisRows").innerHTML = p.coord_axes.map((a, k) => row("axis", k + 1, a)).join("");
  $("#limitsLine").textContent = "limits: " + p.angle_min.map((lo, i) => `J${i + 1} ${lo}…${p.angle_max[i]}`).join("  ");
  $$("[data-tool=pump]").forEach((e) => (e.hidden = !p.supports_pump));
  $$("[data-tool=gripper]").forEach((e) => (e.hidden = !p.supports_gripper));
  $$("[data-tool=led]").forEach((e) => (e.hidden = !p.has_led));
  $("#visionPanel").hidden = !p.has_camera;
  if (!p.has_camera) { showCamera(false); api("camera/stop", {}).catch(() => {}); }
  else if (!camOn) setCamera(true);                 // the camera belongs to the model: open it with it
  if (starterLoaded) { loadWorkspace(starterFor(p)); starterLoaded = false; }
  ws.updateToolbox(window.toolboxForProfile(p));
  $("#aikitNote").hidden = p.supports_aikit_picking;
  $("#aikitNote").textContent = `AiKit pick poses are not set up for the ${p.name}: the camera detects and recognises, but the arm will not pick. See docs/ROBOT_PROFILES.md to add them.`;
  $("#modelNote").hidden = p.verified;
  $("#modelNote").textContent = `${p.name}: profile not yet verified on real hardware. ${p.notes}`;
  refreshPorts();
}
async function loadProfiles() {
  const r = await api("profiles");
  profiles = r.profiles;
  $("#aboutModel").innerHTML = $("#model").innerHTML = profiles.map((p) => `<option value="${p.id}">${p.name}</option>`).join("");
  applyProfile(profiles.find((p) => p.id === r.current) || profiles[0]);
  updateModelSelectors();
}
let changingModel = false;
function updateModelSelectors() {
  $("#aboutModel").disabled = $("#model").disabled =
    !profile || changingModel || Boolean(lastStatus?.runner.running);
}

$("#aboutModel").onchange = $("#model").onchange = async (e) => {
  if (lastStatus?.robot.connected && !confirm("Changing the robot model disconnects the arm. Continue?")) { $("#aboutModel").value = $("#model").value = profile.id; return; }
  changingModel = true;
  updateModelSelectors();
  try { applyProfile(await api("profile", { id: e.target.value })); await loadVisCfg(); toast("Robot model: " + profile.name, false); }
  catch (err) { /* api reports the error. */ }
  finally {
    $("#aboutModel").value = $("#model").value = profile.id;
    changingModel = false;
    updateModelSelectors();
  }
};

// ------------------------------------------------------------ connection
async function refreshPorts() {
  const ports = await api("ports");
  const sel = $("#port");
  const cur = sel.value;
  sel.innerHTML = ports.map((p) => `<option value="${p.device}">${p.device} - ${p.desc}</option>`).join("") || "<option value=''>no serial ports</option>";
  const hint = new RegExp(profile?.port_hint || "CH9102|CH340|CP210|USB", "i");
  const pref = ports.find((p) => profile?.default_port && p.device === profile.default_port) || ports.find((p) => p.device !== "SIMULATED" && hint.test(p.desc));
  sel.value = cur && ports.some((p) => p.device === cur) ? cur : pref ? pref.device : sel.value;
}
$("#refreshPorts").onclick = refreshPorts;
$("#connect").onclick = async () => {
  if (lastStatus?.robot.connected) { await api("disconnect", {}); return; }
  const b = $("#connect"); b.disabled = true;
  try {
    if (!$("#port").value) {
      await refreshPorts();
      toast($("#port").value ? "Select the robot’s port, then click Connect." : "No serial ports found. Plug in the robot and refresh the port list.");
      $("#port").focus();
      return;
    }
    await api("connect", { port: $("#port").value, baud: +$("#baud").value });
    toast("Connected", false);
  }
  catch (e) {} finally { b.disabled = false; }
};
$("#quitApp").onclick = async () => {
  if (!confirm("Quit myCobot Studio? The camera and the serial port are released.")) return;
  await api("shutdown", {}).catch(() => {});
  document.body.innerHTML = "<p style='padding:40px;font:16px system-ui'>myCobot Studio has stopped. You can close this tab.</p>";
};

// ------------------------------------------------------------ jog panel
const jogSpeed = () => +$("#jogSpeed").value;
$("#jogSpeed").oninput = () => ($("#jogSpeedVal").textContent = jogSpeed());
// Rows are rebuilt when the model changes, so listen on the containers.
$("#jointRows").onclick = (e) => {
  const b = e.target.closest("[data-joint]"); if (!b) return;
  cmd("jog_increment", +b.dataset.joint, +b.dataset.dir * +$("#stepDeg").value, jogSpeed());
};
$("#axisRows").onclick = (e) => {
  const b = e.target.closest("[data-axis]"); if (!b) return;
  const c = lastStatus?.robot.coords;
  if (!c) return toast("No coordinates yet");
  const i = +b.dataset.axis;
  cmd("send_coord", i, +(c[i - 1] + +b.dataset.dir * +$("#stepMm").value).toFixed(1), jogSpeed());
};
$("#btnZero").onclick = () => cmd("go_pose", "zero", jogSpeed());
$("#btnObserve").onclick = () => cmd("go_pose", "observe", jogSpeed());
$("#btnRelease").onclick = () => cmd("release_all_servos");
$("#btnPowerOn").onclick = () => cmd("power_on");
$("#btnPumpOn").onclick = () => cmd("pump_on");
$("#btnPumpOff").onclick = () => cmd("pump_off");
$("#btnGripOpen").onclick = () => cmd("gripper_open");
$("#btnGripClose").onclick = () => cmd("gripper_close");
$("#ledColor").oninput = (e) => {
  const h = e.target.value;
  cmd("set_color", parseInt(h.substr(1, 2), 16), parseInt(h.substr(3, 2), 16), parseInt(h.substr(5, 2), 16));
};
$("#btnCapture").onclick = () => {
  const a = lastStatus?.robot.angles;
  if (!a) return toast("No angles yet");
  const sh = (n) => ({ shadow: { type: "math_number", fields: { NUM: n } } });
  // The block has six joint inputs; shorter arms get 0 in the unused ones (the server ignores them).
  const inputs = Object.fromEntries(["J1", "J2", "J3", "J4", "J5", "J6"].map((k, i) => [k, sh(a[i] ?? 0)]));
  inputs.SPEED = sh(jogSpeed());
  const blk = Blockly.serialization.blocks.append({ type: "mc_send_angles", inputs }, ws);
  const m = ws.getMetrics();
  blk.moveBy(m.viewLeft / ws.scale + 30, m.viewTop / ws.scale + 30);
  toast("Added a 'move joints' block with the current pose", false);
};

// ------------------------------------------------------------ vision panel
const video = $("#video");
let camOn = false;
function showCamera(on) {
  camOn = on;
  if (on && !video.src.includes("/video")) video.src = "/video?t=" + Date.now();
  if (!on) video.src = "";
  $("#btnCam").textContent = on ? "Camera off" : "Camera on";
}
function setCamera(on) {
  showCamera(on);
  api(on ? "camera/start" : "camera/stop", {}).catch(() => showCamera(false));
}
$("#btnCam").onclick = () => setCamera(!camOn);

// USB camera selection: the server closes the current camera and opens the chosen index.
function fillCameras(list, current) {
  const sel = $("#camIndex");
  const known = new Map(list.map((c) => [String(c.index), c.name]));
  if (!known.has(String(current))) known.set(String(current), "USB camera " + current);
  sel.innerHTML = Array.from(known, ([i, n]) => `<option value="${i}">${n}</option>`).join("");
  sel.value = String(current);
}
$("#btnCamScan").onclick = async () => {
  const b = $("#btnCamScan"); b.disabled = true; b.textContent = "Scanning…";
  try { fillCameras(await api("cameras"), lastStatus?.vision.camera_index ?? +$("#camIndex").value); }
  finally { b.disabled = false; b.textContent = "Scan"; }
};
$("#camIndex").onchange = async (e) => {
  try {
    await api("camera/select", { index: +e.target.value });
    showCamera(false); showCamera(true);          // reconnect the MJPEG stream to the new camera
    toast("Using USB camera " + e.target.value, false);
  } catch (err) {}
};
const visBin = () => $("#visBin").value || undefined;
$("#visStart").onclick = () => { if (!camOn) setCamera(true); api("vision/start", { mode: $("#visMode").value, auto: true, bin: visBin() }); };
$("#visOnce").onclick = () => { if (!camOn) setCamera(true); api("vision/start", { mode: $("#visMode").value, auto: false, bin: visBin() }); };
$("#visStop").onclick = () => api("vision/stop", {});

let visCfg = null;
async function loadVisCfg() {
  visCfg = await api("vision/config");
  fillCameras([], visCfg.camera_index);
  showModeCfg();
}
function showModeCfg() {
  const m = visCfg?.modes[$("#visMode").value];
  if (!m) return;
  $("#camX").value = m.camera_x; $("#camY").value = m.camera_y; $("#pickZ").value = m.pick_z;
  $("#releaseZ").value = visCfg.release_z ?? "";
}
$("#teachRelease").onclick = async () => {
  if (!confirm("Is the pump holding a cube just above the floor of a bin? Its current height becomes the release height for all bins.")) return;
  const r = await api("vision/teach_release", {}).catch(() => null);
  if (!r) return;
  await loadVisCfg();
  toast(`Release height taught: z = ${r.release_z} mm`, false);
};
$("#visMode").onchange = showModeCfg;
$("#saveVisCfg").onclick = async () => {
  const mode = $("#visMode").value;
  const body = { modes: { [mode]: { camera_x: +$("#camX").value, camera_y: +$("#camY").value, pick_z: +$("#pickZ").value, check_z: +$("#pickZ").value + (mode === "color" ? 3 : 0) } },
                 release_z: $("#releaseZ").value === "" ? null : +$("#releaseZ").value };
  visCfg = await api("vision/config", body);
  toast("Vision settings saved", false);
};
$("#teachOffset").onclick = async () => {
  const mode = $("#visMode").value;
  if (!confirm("Is the pump tip sitting ON the cube that was just detected? The " + mode + " x/y offsets and pick height will be set from the arm's current position.")) return;
  const r = await api("vision/teach", { mode }).catch(() => null);
  if (!r) return;
  await loadVisCfg();
  const f = (v) => (v > 0 ? "+" : "") + v;
  toast(`Offset taught: x ${f(r.dx)}, y ${f(r.dy)}, z ${f(r.dz)} mm`, false);
};
$("#visDry").onclick = () => { if (!camOn) setCamera(true); api("vision/start", { mode: $("#visMode").value, auto: false, dry_run: true }); };

// ------------------------------------------------------------ speech panel
async function loadSpeech() {
  const s = await api("speech").catch(() => null);
  if (!s) return;
  $("#spLang").innerHTML = Object.entries(s.languages).map(([k, v]) => `<option value="${k}">${v}</option>`).join("");
  $("#spLang").value = s.language;
  $("#spTwiVoice").replaceChildren(...Object.entries(s.twi_voices).map(([id, label]) => {
    const available = s.twi_voice_available[id] !== false;
    const option = new Option(available ? label : label + " — setup required", id);
    option.disabled = !available && id !== s.twi_engine;
    return option;
  }));
  $("#spTwiVoice").value = s.twi_engine;
  $("#spAnnounce").checked = !!s.announce_picks;
  $("#spEnabled").checked = !!s.enabled;
  $("#spKeyState").textContent = s.ghananlp_key_set ? "key saved" : "no key";
}
async function saveSpeech(extra = {}) {
  const body = { language: $("#spLang").value, twi_engine: $("#spTwiVoice").value, announce_picks: $("#spAnnounce").checked, enabled: $("#spEnabled").checked, ...extra };
  await api("speech", body);
  await loadSpeech();
}
$("#spLang").onchange = () => saveSpeech();
$("#spTwiVoice").onchange = () => {
  $("#spLang").value = "tw";
  return saveSpeech();
};
$("#spAnnounce").onchange = () => saveSpeech();
$("#spEnabled").onchange = () => saveSpeech();
$("#spSave").onclick = async () => { const key = $("#spKey").value.trim(); await saveSpeech(key ? { ghananlp_key: key } : {}); $("#spKey").value = ""; toast("Speech settings saved", false); };
$("#spSay").onclick = async () => { const r = await api("say", { text: $("#spText").value }).catch(() => null); if (r) toast("Said: " + (r.spoken || "(nothing)"), false); };

// ------------------------------------------------------------ run / save
$("#run").onclick = () => api("run", { code: generate() }).catch(() => {});
$("#stopProg").onclick = () => api("stop", {});
$("#clearWs").onclick = () => { if (confirm("Clear the workspace?")) ws.clear(); };
$("#download").onclick = () => {
  const blob = new Blob([JSON.stringify(Blockly.serialization.workspaces.save(ws), null, 1)], { type: "application/json" });
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = ($("#wsName").value || "program") + ".json"; a.click();
};
$("#upload").onchange = async (e) => {
  const f = e.target.files[0]; if (!f) return;
  try { loadWorkspace(JSON.parse(await f.text())); toast("Loaded " + f.name, false); } catch (err) { toast("Not a workspace file"); }
  e.target.value = "";
};
$("#copyCode").onclick = () => navigator.clipboard.writeText($("#code").value).then(() => toast("Python copied", false));
async function refreshSaved() {
  const names = await api("workspaces");
  const groups = { "Grippers (no camera)": (n) => n.startsWith("gripper_"),
                   "Cubes (colour)": (n) => n.startsWith("cubes_"), "Cards (shape)": (n) => n.startsWith("cards_"),
                   "QR cubes (ArUco id)": (n) => n.startsWith("qr_"), "Picture cards + speech": (n) => n.startsWith("images_"), "Other": () => true };
  let html = "<option value=''>saved programs…</option>";
  const used = new Set();
  for (const [label, test] of Object.entries(groups)) {
    const items = names.filter((n) => !used.has(n) && test(n));
    items.forEach((n) => used.add(n));
    if (items.length) html += `<optgroup label="${label}">` + items.map((n) => `<option>${n}</option>`).join("") + "</optgroup>";
  }
  $("#savedList").innerHTML = html;
}
$("#saveWs").onclick = async () => {
  const name = $("#wsName").value.trim(); if (!name) return toast("Give the program a name first");
  await fetch("/api/workspaces/" + encodeURIComponent(name), { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(Blockly.serialization.workspaces.save(ws)) });
  toast("Saved " + name, false); refreshSaved();
};
$("#savedList").onchange = async (e) => {
  const name = e.target.value; if (!name) return;
  loadWorkspace(await api("workspaces/" + encodeURIComponent(name)));
  $("#wsName").value = name;
};
$("#deleteWs").onclick = async () => {
  const name = $("#savedList").value; if (!name || !confirm("Delete " + name + "?")) return;
  await fetch("/api/workspaces/" + encodeURIComponent(name), { method: "DELETE" }); refreshSaved();
};

// ------------------------------------------------------------ status + log polling
const fmt = (arr, d = 1) => (arr ? arr.map((v) => (+v).toFixed(d)).join("  ") : "—");
async function poll() {
  try {
    const s = await api("status");
    lastStatus = s;
    const r = s.robot;
    $("#connect").textContent = r.connected ? "Disconnect" : "Connect";
    $("#connState").textContent = r.connected ? `● ${r.port}` : "○ not connected";
    $("#connState").className = r.connected ? "badge ok" : "badge";
    updateModelSelectors();
    const show = (id, v) => { const el = $(id); if (el) el.textContent = (+v).toFixed(1); };
    if (r.angles) r.angles.forEach((v, i) => show("#j" + (i + 1), v));
    if (r.coords) r.coords.forEach((v, i) => show("#c" + (i + 1), v));
    $("#anglesLine").textContent = "angles: " + fmt(r.angles);
    $("#coordsLine").textContent = "coords: " + fmt(r.coords);
    if (r.error) $("#connState").textContent = "⚠ " + r.error;
    const v = s.vision;
    $("#visState").textContent = `${v.mode ? v.mode + " · " : ""}${v.state}${v.detail ? " · " + v.detail : ""}  (picks: ${v.picks})`;
    $("#visLast").textContent = v.last ? `last: ${v.last.label} → zone ${v.last.zone} at x=${v.last.x} y=${v.last.y}` : "";
    if (profile?.has_camera && v.camera !== camOn) showCamera(v.camera); // a block program may have switched the camera
    if (profile?.has_camera && document.activeElement !== $("#camIndex") && $("#camIndex").value !== String(v.camera_index)) fillCameras([], v.camera_index);
    $("#runState").textContent = s.runner.running ? `running ${s.runner.elapsed}s` : "idle";
    $("#runState").className = s.runner.running ? "badge run" : "badge";
    $("#run").disabled = s.runner.running;
    if (s.log_seq > logSeq) {
      const items = await api("log?since=" + logSeq);
      const pre = $("#console");
      for (const it of items) { pre.textContent += `[${it.t}] ${it.msg}\n`; logSeq = it.n; }
      pre.scrollTop = pre.scrollHeight;
    }
  } catch (e) { $("#connState").textContent = "server unreachable"; $("#connState").className = "badge bad"; }
  setTimeout(poll, 600);
}
$("#clearLog").onclick = () => ($("#console").textContent = "");

// ------------------------------------------------------------ init
function initModels() {
  loadProfiles().catch(() => {
    $("#model").options[0].textContent = "Loading robot models… retrying";
    $("#aboutModel").options[0].textContent = "Loading robot models… retrying";
    setTimeout(initModels, 3000);
  });
}
initModels();
loadVisCfg();
loadSpeech();
refreshSaved();
poll();
window.addEventListener("resize", () => Blockly.svgResize(ws));
