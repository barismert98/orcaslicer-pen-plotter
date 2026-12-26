"""The page shown in the Pen Plotter tab: text, paper and pen settings, and a bed preview."""

PAGE_HTML = r"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
:root { --surface: color-mix(in srgb, var(--orca-fg) 5%, var(--orca-bg));
  --surface-2: color-mix(in srgb, var(--orca-fg) 10%, var(--orca-bg));
  --line: color-mix(in srgb, var(--orca-border) 75%, transparent); --warn: #d9822b; --err: #e5484d; }
* { box-sizing: border-box; }
[hidden] { display: none !important; }
html, body { height: 100%; margin: 0; }
body { background: var(--orca-bg); color: var(--orca-fg); font: 13px/1.45 var(--orca-font); }
.app { height: 100vh; display: grid; gap: 12px; padding: 12px; grid-template-columns: 320px minmax(0, 1fr); }
.side { display: flex; flex-direction: column; gap: 10px; overflow-y: auto; min-height: 0; }
.main { display: flex; flex-direction: column; gap: 10px; min-height: 0; min-width: 0; }
.card { background: var(--surface); border: 1px solid var(--line); border-radius: 6px; padding: 12px; }
h1 { font-size: 18px; margin: 0; } h2 { font-size: 13px; margin: 0 0 8px; }
summary { cursor: pointer; font-weight: 600; }
.muted { opacity: .72; font-size: 12px; } .row { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
.stack { display: flex; flex-direction: column; gap: 8px; }
.grid2 { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 6px 8px; }
.grid2 input, .grid2 select { width: 100%; }
label { display: flex; flex-direction: column; gap: 2px; font-size: 12px; }
input, select, textarea { background: var(--orca-bg); color: inherit; border: 1px solid var(--line); border-radius: 4px;
  font: inherit; padding: 4px 6px; min-width: 0; }
textarea { min-height: 110px; resize: vertical; }
button { background: var(--surface-2); color: inherit; border: 1px solid var(--line); border-radius: 6px;
  height: 28px; padding: 0 10px; font: inherit; cursor: pointer; }
button.primary { background: var(--orca-accent); border-color: var(--orca-accent); color: #fff; font-weight: 600; }
button:disabled { opacity: .5; cursor: default; }
.banner { border-radius: 6px; padding: 8px 10px; font-size: 12px; }
.setup { border-color: var(--warn); }
.banner.warn { background: color-mix(in srgb, var(--warn) 18%, transparent); border: 1px solid var(--warn); }
.msg.err { color: var(--err); } .msg.ok { color: var(--orca-accent); }
#preview { flex: 1; min-height: 240px; display: flex; }
#preview svg { width: 100%; height: 100%; }
.stats { display: flex; gap: 16px; flex-wrap: wrap; font-size: 12px; }
</style>
</head>
<body>
<div class="app">
  <div class="side">
    <div class="card stack">
      <h1>Pen Plotter</h1>
      <div class="muted" id="printer">Reading the printer preset...</div>
      <div class="banner warn" id="warning" hidden></div>
    </div>
    <div class="card stack setup" id="setupCard" hidden>
      <h2>Set up the pen first</h2>
      <div class="muted">The plugin does not know yet where your pen meets the paper. This takes three short steps and is saved for this printer.</div>
      <button class="primary" id="setupGo">Set up the pen</button>
    </div>
    <div class="card stack">
      <h2>Text</h2>
      <textarea id="text" spellcheck="false">Merhaba!</textarea>
      <div class="grid2">
        <label>Font<select id="font"><option value="script">Script</option><option value="simplex">Simplex</option></select></label>
        <label>Align<select id="align"><option value="left">Left</option><option value="center">Center</option><option value="right">Right</option></select></label>
        <label>Height (mm)<input id="height_mm" type="number" min="2" max="60" step="0.5" value="8"></label>
        <label>Line spacing<input id="line_spacing" type="number" min="1" max="4" step="0.1" value="1.6"></label>
      </div>
    </div>
    <div class="card stack">
      <h2>Paper</h2>
      <div class="grid2">
        <label>Size<select id="paper"><option value="a4">A4</option><option value="a5" selected>A5</option><option value="a6">A6</option><option value="postcard">Postcard</option><option value="custom">Custom</option></select></label>
        <label>Orientation<select id="orientation"><option value="portrait">Portrait</option><option value="landscape">Landscape</option></select></label>
        <label id="customW" hidden>Width (mm)<input id="custom_w" type="number" min="50" max="400" value="120"></label>
        <label id="customH" hidden>Height (mm)<input id="custom_h" type="number" min="50" max="400" value="80"></label>
        <label>Margin (mm)<input id="margin" type="number" min="0" max="50" step="1" value="10"></label>
        <label>Draw speed (mm/s)<input id="draw_speed" type="number" min="5" max="100" step="5" value="40"></label>
      </div>
      <div class="row"><span class="muted">Move paper:</span>
        <button data-move="-5,0">&larr;</button><button data-move="5,0">&rarr;</button>
        <button data-move="0,5">Back</button><button data-move="0,-5">Front</button><button id="centerBtn">Reset</button></div>
      <label class="row" style="flex-direction:row"><input id="outline" type="checkbox"> Trace the paper outline first (pen up)</label>
    </div>
    <div class="card stack">
      <button class="primary" id="build">Open in OrcaSlicer</button>
      <div class="msg muted" id="msg">The printer homes without the pen, then pauses: fit the pen, tape the paper where the preview shows it, then resume on the printer.</div>
    </div>
    <details class="card" id="penPanel">
      <summary>Pen setup and calibration</summary>
      <div class="stack" style="margin-top:8px">
        <label>Pen<select id="penChoice"></select></label>
        <div class="muted">Each pen keeps its own calibration on this printer. On the X1 Carbon the printed holder takes every pen in the list.</div>
        <h2>1. Measure the pen</h2>
        <div class="muted">Fit the pen in its holder. With a ruler, measure how far the pen tip sits below the nozzle tip and type it in "Tip below nozzle". Then press Save.</div>
        <div class="grid2">
          <label>Offset X (mm)<input id="offset_x" type="number" step="0.1"></label>
          <label>Offset Y (mm)<input id="offset_y" type="number" step="0.1"></label>
          <label>Tip below nozzle (mm)<input id="protrusion" type="number" step="0.5" min="2"></label>
          <label>Spring travel (mm)<input id="spring_travel" type="number" step="0.5"></label>
          <label>Press depth (mm)<input id="press_depth" type="number" step="0.1"></label>
          <label>Lift between strokes (mm)<input id="pen_up_lift" type="number" step="0.5"></label>
        </div>
        <button id="penSave">Save pen settings</button>
        <div class="muted" id="touchState"></div>
        <h2>2. Touch test</h2>
        <div class="muted">Draws ten short lines in the middle of the paper, each a little lower than the last, numbered with tally ticks. Press "Draw touch test", then Print plate in OrcaSlicer. The printer homes, then pauses: fit the pen, tape the paper where the preview shows it, and resume on the printer. When it is done, type the number of the first line that left a mark and press "Use line".</div>
        <div class="row"><button id="touchBuild">Draw touch test</button>
          <input id="touchLine" type="number" min="1" max="10" style="width:64px"><button id="touchSet">Use line</button></div>
        <h2>3. Offset cross</h2>
        <div class="muted">Draws a cross at the paper's center, the same way. Fold the paper in half both ways to find its real center, then type how far the cross is from it (+X right, +Y away from you) and press "Correct offset". You can skip this step if the cross lands close enough.</div>
        <div class="row"><button id="offsetBuild">Draw offset cross</button></div>
        <div class="row"><input id="dx" type="number" step="0.1" placeholder="dX" style="width:72px">
          <input id="dy" type="number" step="0.1" placeholder="dY" style="width:72px"><button id="offsetSet">Correct offset</button></div>
        <div class="msg muted" id="penMsg"></div>
      </div>
    </details>
  </div>
  <div class="main">
    <div class="card" id="preview"></div>
    <div class="card stats"><span id="time"></span><span id="length"></span><span id="overhang"></span><span id="replaced"></span></div>
    <div class="card stack" id="reasonCard" hidden><div class="msg" id="reason"></div>
      <div><button id="reasonGo" hidden>Set up the pen</button></div></div>
  </div>
</div>
<script>
var el = function (id) { return document.getElementById(id); };
var send = function (m) { window.orca.postMessage(m); };
var state = { center: null, last: null, timer: null };
var DESIGN_FIELDS = ["text", "font", "align", "height_mm", "line_spacing", "paper", "orientation", "custom_w", "custom_h", "margin", "draw_speed"];
var PEN_FIELDS = ["offset_x", "offset_y", "protrusion", "spring_travel", "press_depth", "pen_up_lift"];

function design() {
  var d = {};
  DESIGN_FIELDS.forEach(function (k) { d[k] = el(k).value; });
  d.outline = el("outline").checked;
  if (state.center) { d.center_x = state.center[0]; d.center_y = state.center[1]; }
  return d;
}
function withCmd(cmd, extra) { var d = design(); d.cmd = cmd; for (var k in extra || {}) d[k] = extra[k]; return d; }
function schedule() { clearTimeout(state.timer); state.timer = setTimeout(function () { send(withCmd("preview")); }, 300); }
function msg(text, kind, target) { var m = el(target || "msg"); m.textContent = text; m.className = "msg " + (kind || "muted"); }
function openPenSetup() {
  var panel = el("penPanel");
  panel.open = true;
  // Scroll the side column itself: smooth scrollIntoView is not reliable in OrcaSlicer's page.
  var side = document.querySelector(".side");
  side.scrollTop = panel.offsetTop - side.offsetTop;
}
function showPen(pen) {
  var calibrated = pen.touch_z !== null;
  el("setupCard").hidden = calibrated;
  if (!calibrated) el("penPanel").open = true;
  PEN_FIELDS.forEach(function (k) { el(k).value = pen[k]; });
  el("touchState").textContent = pen.touch_z === null ? "Touch height: not measured yet. Run the touch test first."
    : "Touch height: nozzle Z " + pen.touch_z.toFixed(2) + " mm.";
}
function showPens(groups, selected) {
  var choice = el("penChoice"); choice.innerHTML = "";
  groups.forEach(function (group) {
    var optgroup = document.createElement("optgroup"); optgroup.label = group.label;
    group.pens.forEach(function (pen) {
      var option = document.createElement("option"); option.value = pen.id; option.textContent = pen.name;
      optgroup.appendChild(option);
    });
    choice.appendChild(optgroup);
  });
  choice.value = selected;
}
function fileReply(m, what, target) {
  if (!m.ok) { msg(m.reason, "err", target); return; }
  var minutes = Math.max(1, Math.round(m.seconds / 60));
  msg(m.opened ? what + " opened in OrcaSlicer (about " + minutes + " min). Check the preview, then send it with Print plate."
    : what + " saved, but OrcaSlicer could not be asked to open it. Open it with File > Open: " + m.path, m.opened ? "ok" : "err", target);
}

function svgEl(name, attrs) {
  var n = document.createElementNS("http://www.w3.org/2000/svg", name);
  for (var k in attrs) n.setAttribute(k, attrs[k]);
  return n;
}
function poly(points, flipY) { return points.map(function (p) { return p[0] + "," + (flipY - p[1]); }).join(" "); }
function drawPreview(m) {
  var box = el("preview"); box.innerHTML = "";
  var r = m.paper_rect_bed, xs = m.bed.map(function (p) { return p[0]; }), ys = m.bed.map(function (p) { return p[1]; });
  var x0 = Math.min.apply(null, xs.concat([r[0]])) - 10, x1 = Math.max.apply(null, xs.concat([r[0] + r[2]])) + 10;
  var y0 = Math.min.apply(null, ys.concat([r[1]])) - 10, y1 = Math.max.apply(null, ys.concat([r[1] + r[3]])) + 10;
  var svg = svgEl("svg", { viewBox: x0 + " " + (-y1) + " " + (x1 - x0) + " " + (y1 - y0) });
  svg.appendChild(svgEl("polygon", { points: poly(m.bed, 0), fill: "#8a8f98", "fill-opacity": "0.35", stroke: "#8a8f98" }));
  m.excluded.forEach(function (a) {
    svg.appendChild(svgEl("polygon", { points: poly(a, 0), fill: "#e5484d", "fill-opacity": "0.35", stroke: "#e5484d", "stroke-width": "0.5" }));
  });
  svg.appendChild(svgEl("rect", { x: r[0], y: -(r[1] + r[3]), width: r[2], height: r[3], fill: "#ffffff", "fill-opacity": "0.92",
    stroke: "#5b6170", "stroke-width": "0.6", "stroke-dasharray": (m.overhang.left + m.overhang.right + m.overhang.front + m.overhang.back) > 0 ? "3 2" : "" }));
  var w = m.writing_box;
  svg.appendChild(svgEl("rect", { x: r[0] + w[0], y: -(r[1] + w[3]), width: w[2] - w[0], height: w[3] - w[1], fill: "none",
    stroke: "#9aa3b5", "stroke-width": "0.3", "stroke-dasharray": "1 1" }));
  var ink = svgEl("g", { fill: "none", stroke: m.ok ? "#1f3b73" : "#a33", "stroke-width": "0.45", "stroke-linecap": "round", "stroke-linejoin": "round" });
  m.strokes.forEach(function (flat) {
    var pts = [];
    for (var i = 0; i < flat.length; i += 2) pts.push((flat[i] + r[0]) + "," + (-(flat[i + 1] + r[1])));
    ink.appendChild(svgEl("polyline", { points: pts.join(" ") }));
  });
  svg.appendChild(ink);
  box.appendChild(svg);
}
function showPreview(m) {
  if (m.bed) { drawPreview(m); state.last = m; }
  el("time").textContent = m.seconds ? "About " + Math.max(1, Math.round(m.seconds / 60)) + " min" : "";
  el("length").textContent = m.draw_mm ? "Pen line " + (m.draw_mm / 1000).toFixed(2) + " m" : "";
  var o = m.overhang || {}, off = ["left", "right", "front", "back"].filter(function (k) { return o[k] > 0; });
  el("overhang").textContent = off.length ? "Paper hangs off the bed: " + off.map(function (k) { return k + " " + Math.round(o[k]) + " mm"; }).join(", ") : "";
  el("replaced").textContent = m.replaced && m.replaced.length ? "Not in the font, left as spaces: " + m.replaced.join(" ") : "";
  showReason(m.reason, m.ok, m.calibrated === false);
  el("build").disabled = !m.ok;
}
function showReason(text, ok, needsSetup) {
  el("reasonCard").hidden = !text;
  el("reason").textContent = text || "";
  el("reason").className = "msg " + (ok ? "" : "err");
  el("reasonGo").hidden = !needsSetup;
}

window.orca.onMessage(function (m) {
  if (m.type === "init") {
    if (!m.ok) { msg(m.reason, "err"); return; }
    el("printer").textContent = "Printer: " + m.printer + (m.tested ? " (tested)" : "");
    el("warning").hidden = !m.warning; el("warning").textContent = m.warning;
    showPens(m.pens, m.selected_pen); showPen(m.pen); schedule();
  } else if (m.type === "preview") {
    if (m.bed) showPreview(m); else { showReason(m.reason, false, false); el("build").disabled = true; }
  } else if (m.type === "build") { fileReply(m, "The drawing", "msg");
  } else if (m.type === "calibrate_touch") { fileReply(m, "The touch test", "penMsg");
  } else if (m.type === "calibrate_offset") { fileReply(m, "The offset cross", "penMsg");
  } else if (m.type === "pen_select") {
    if (!m.ok) { msg(m.reason, "err", "penMsg"); return; }
    showPen(m.pen); msg("", "muted", "penMsg"); state.center = null; schedule();
  } else if (m.type === "touch_set" || m.type === "offset_adjust" || m.type === "pen_save") {
    if (!m.ok) { msg(m.reason, "err", "penMsg"); return; }
    showPen(m.pen); msg("Pen settings saved for this pen on this printer.", "ok", "penMsg"); schedule();
  }
});

DESIGN_FIELDS.forEach(function (k) { el(k).addEventListener("input", schedule); });
el("outline").addEventListener("change", schedule);
el("paper").addEventListener("change", function () {
  var custom = el("paper").value === "custom"; el("customW").hidden = !custom; el("customH").hidden = !custom;
  state.center = null; schedule();
});
el("orientation").addEventListener("change", function () { state.center = null; schedule(); });
document.querySelectorAll("[data-move]").forEach(function (b) {
  b.addEventListener("click", function () {
    var d = b.dataset.move.split(",").map(Number), c = state.center || (state.last && state.last.center) || [0, 0];
    state.center = [c[0] + d[0], c[1] + d[1]]; schedule();
  });
});
el("centerBtn").addEventListener("click", function () { state.center = null; schedule(); });
el("setupGo").addEventListener("click", openPenSetup);
el("reasonGo").addEventListener("click", openPenSetup);
el("build").addEventListener("click", function () { msg("Writing the job...", "muted"); send(withCmd("build")); });
el("touchBuild").addEventListener("click", function () { send(withCmd("calibrate_touch")); });
el("offsetBuild").addEventListener("click", function () { send(withCmd("calibrate_offset")); });
el("touchSet").addEventListener("click", function () { send({ cmd: "touch_set", line: el("touchLine").value }); });
el("offsetSet").addEventListener("click", function () { send({ cmd: "offset_adjust", dx: el("dx").value || 0, dy: el("dy").value || 0 }); });
el("penChoice").addEventListener("change", function () { send({ cmd: "pen_select", pen: el("penChoice").value }); });
el("penSave").addEventListener("click", function () {
  var m = { cmd: "pen_save" }; PEN_FIELDS.forEach(function (k) { m[k] = el(k).value; }); send(m);
});
send({ cmd: "init" });
</script>
</body>
</html>
"""
