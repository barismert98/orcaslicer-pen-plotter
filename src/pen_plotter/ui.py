"""The page shown in the Pen Plotter tab: pen setup, text and paper, a bed preview and the steps at the printer."""

# The README and docs/PLUGIN.md carry both lists word for word (tests/test_plugin.py compares them). The tab shows
# only one at a time: until the user has said that the printer waited at the pause, nothing tells them to fit a pen.
SEND_WINDOW = "If the send window offers bed leveling, flow calibration or timelapse, turn them off."
REHEARSAL_STEPS = (
    ("Leave everything off.", "No pen, no holder and no paper, for the whole run. Empty the bed and let the printer cool."),
    ("Print plate.", SEND_WINDOW + " Keep your hands out from here to the end."),
    ("Fit nothing. Watch the pause.", "The printer should home, stop over the bed and say that it is paused. Wait two "
                                      "minutes, then resume. If it goes on before you resume, switch the printer off."),
    ("Say what it did.", "Watch the run to its end, then answer the question in the tab, under Pen setup, step 4. Two minutes are a "
                         "first look, not a proof: with a pen, too, watch the screen before you reach in."),
)
PRINTER_STEPS = (
    ("Pen and holder off.", "Empty the bed and let the printer cool. The printer homes first, and a fitted pen would hit the bed."),
    ("Print plate.", SEND_WINDOW + " Keep your hands out while the printer homes, moves over the bed and pauses."),
    ("Fit the pen, then resume.", "Go on only if the printer says it is paused and waits for you to resume. If you are not sure, "
                                  "cancel the job and fit nothing. Tape the paper flat where the tab's preview shows it, then put the "
                                  "holder back at your tape mark. The job asks the printer to stop with the pen over the paper, near "
                                  "its front edge. Nobody has seen yet where it really stops. If the tip hangs over the paper, it must "
                                  "be about 10 mm above it. If it is clearly closer, take the holder off, cancel the job and measure "
                                  "again. If it hangs anywhere else, you cannot check the height: take the holder off, cancel the job "
                                  "and do not draw. Otherwise take your hands out and resume. Stay and watch."),
    ("Take it all off.", "When the job has ended and nothing moves, remove the pen, holder, paper and tape before anything else "
                         "runs on the printer."),
)
STEPS_MARK, REHEARSAL_MARK = "<!--printer steps-->", "<!--rehearsal steps-->"

_PAGE = r"""<!doctype html>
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
.app { height: 100vh; display: grid; grid-template-columns: 356px minmax(0, 1fr); }
.side { display: flex; flex-direction: column; min-height: 0; border-right: 1px solid var(--line); }
.scroll { flex: 1; min-height: 0; overflow-y: auto; display: flex; flex-direction: column; gap: 12px; padding: 14px; }
/* In a small window this side scrolls, so the steps at the printer can always be reached. */
.main { display: flex; flex-direction: column; min-height: 0; min-width: 0; overflow-y: auto; }
.main > * { flex-shrink: 0; }
h1 { font-size: 18px; margin: 0; } h2 { font-size: 13px; margin: 0; }
summary { cursor: pointer; font-weight: 600; font-size: 12px; }
.muted { opacity: .75; font-size: 12px; }
.row { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
.stack { display: flex; flex-direction: column; gap: 8px; }
.step { border-top: 1px solid var(--line); padding-top: 12px; }
.grid2 { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 6px 8px; }
.grid2 input, .grid2 select { width: 100%; }
label { display: flex; flex-direction: column; gap: 2px; font-size: 12px; }
label.check { flex-direction: row; gap: 6px; align-items: flex-start; }
label.check input { margin: 2px 0 0; }
input, select, textarea { background: var(--orca-bg); color: inherit; border: 1px solid var(--line); border-radius: 4px;
  font: inherit; padding: 4px 6px; min-width: 0; }
textarea { min-height: 96px; resize: vertical; }
/* OrcaSlicer styles a plain `button` after this sheet, so every button rule here needs the higher weight of .app. */
.app button { background: var(--surface-2); color: var(--orca-fg); border: 1px solid var(--line); border-radius: 6px;
  min-height: 28px; padding: 3px 10px; font: inherit; cursor: pointer; }
.app button.primary { background: var(--orca-accent); border-color: var(--orca-accent); color: var(--orca-accent-fg, #fff); font-weight: 600; }
.app button.big { min-height: 38px; padding: 6px 20px; white-space: nowrap; }
.app button:disabled { opacity: .5; cursor: default; }
:focus-visible { outline: 2px solid var(--orca-accent); outline-offset: 1px; }
.banner { border-radius: 6px; padding: 8px 10px; font-size: 12px; display: flex; flex-direction: column; gap: 6px;
  background: color-mix(in srgb, var(--warn) 14%, transparent); border: 1px solid var(--warn); }
.views { display: grid; grid-template-columns: 1fr 1fr; gap: 4px; background: var(--surface-2); border-radius: 8px; padding: 3px; }
.app .views button { border: 0; background: transparent; color: var(--orca-fg); }
.app .views button[aria-selected="true"] { background: var(--orca-bg); font-weight: 600; box-shadow: 0 0 0 1px var(--line); }
.msg { font-size: 12px; } .msg.err { color: var(--err); } .msg.ok { color: color-mix(in srgb, var(--orca-accent) 65%, var(--orca-fg)); }
#penMsg { border-top: 1px solid var(--line); padding: 10px 14px; opacity: 1; overflow-wrap: anywhere; }
#penMsg:empty { display: none; }
.main > .banner { margin: 10px 16px; }
#preview { flex: 1; min-height: 200px; display: flex; padding: 12px; background: var(--surface); }
#preview svg { width: 100%; height: 100%; }
.legend { display: flex; gap: 4px 14px; flex-wrap: wrap; padding: 0 16px 8px; background: var(--surface); font-size: 12px; }
.legend i { display: inline-block; width: 14px; height: 10px; margin-right: 5px; border: 1px solid #5b6170; vertical-align: -1px; }
.every { border-top: 1px solid var(--line); padding: 10px 16px; }
.every ol { list-style: none; margin: 6px 0 0; padding: 0; display: grid; grid-template-columns: 1fr 1fr 2.4fr 1fr; gap: 12px 16px; }
.every li { font-size: 12px; min-width: 0; } .every b { display: block; font-size: 13px; }
.bar { display: flex; gap: 20px; align-items: center; border-top: 1px solid var(--line); padding: 10px 16px; background: color-mix(in srgb, var(--orca-fg) 5%, var(--orca-bg));
  position: sticky; bottom: 0; }
.bar .texts { flex: 1; min-width: 0; } .stats { display: flex; gap: 16px; flex-wrap: wrap; }
@media (max-width: 1000px) { .every ol { grid-template-columns: 1fr 1fr; } }
</style>
</head>
<body>
<div class="app">
  <div class="side"><div class="scroll">
    <div class="stack">
      <h1>Pen Plotter <span class="muted">experimental</span></h1>
      <div class="muted" id="printer">Reading the printer preset...</div>
      <div class="banner" id="notice" hidden><span id="noticeText"></span>
        <label class="check" id="acceptRow" hidden><input id="accept" type="checkbox"> I understand, and I will watch the whole run.</label></div>
    </div>
    <div class="views" role="tablist">
      <button id="viewPen" role="tab">Pen setup</button><button id="viewDrawing" role="tab">Drawing</button></div>

    <div class="stack" id="penPanel" role="tabpanel">
      <div class="stack">
        <div class="banner" id="oldNote" hidden>This pen was saved by version 0.2.1 or earlier. Those versions could save a height that nobody had measured, and correcting the offset doubled the error. The old numbers are not used: please set the pen up again.</div>
        <h2>1. Print a pen holder</h2>
        <div class="stack" id="holderX1c">
          <div class="muted">A clip for the X1 Carbon's front cover, designed for barrels of 7.5 to 13.5 mm. Nobody has printed or fitted one yet. Print it as it lies, in PLA, without supports: OrcaSlicer estimates 24 minutes and 6.9 g. If it asks how to open the file, choose Import geometry only. Then tie the pen into the groove with two rubber bands or cable ties. Leave the holder off the printer until step 2.</div>
          <div class="row"><button id="holderOpen">Open the holder model</button></div>
        </div>
        <div class="muted" id="holderOther" hidden>The supplied holder was designed for the X1 Carbon. For this printer you need a holder of your own that keeps the pen still, lets it spring up by 1.5 mm or more and comes off by hand. Leave it off the printer until step 2. In step 2, also enter where the pen tip sits from the nozzle, under More pen settings.</div>
      </div>
      <div class="stack step">
        <h2>2. Measure the pen</h2>
        <label>Pen<select id="penChoice"></select></label>
        <div class="muted">With the pen and holder still off, lower the bed far enough to clear the pen, let the printer cool and switch it off. <span id="slideOn">Slide the holder onto the front cover, just above where its front starts to curve, with the pen on the right.</span><span id="fitOwn" hidden>Fit your holder with the pen.</span> Move the toolhead slowly by hand into all four corners: the pen and the holder must not touch the lid, the door or the frame. If the pen comes near the lid, take the lid off. Measure how far the pen tip sits below the nozzle tip and save it here. Mark where the holder sits with a strip of tape. Then take the holder off again.</div>
        <div class="row"><label>Tip below nozzle (mm)<input id="protrusion" type="number" step="0.5" min="2" style="width:130px"></label>
          <button id="penSave" style="align-self:flex-end">Save</button></div>
        <details id="penMore"><summary>More pen settings</summary>
          <div class="grid2" style="margin-top:8px">
            <label>Offset X (mm)<input id="offset_x" type="number" step="0.1"></label>
            <label>Offset Y (mm)<input id="offset_y" type="number" step="0.1"></label>
            <label>Spring travel (mm)<input id="spring_travel" type="number" step="0.5"></label>
            <label>Press depth (mm)<input id="press_depth" type="number" step="0.1"></label>
            <label>Lift between strokes (mm)<input id="pen_up_lift" type="number" step="0.5"></label>
          </div>
          <div class="muted" style="margin-top:6px">Offset: where the pen tip sits from the nozzle, +X to the right, +Y away from you. The X1 Carbon holder is designed for 1.5 mm of spring travel. Press Save after a change.</div>
        </details>
      </div>
      <div class="stack step">
        <h2>3. Choose the paper</h2>
        <div class="muted">Set the size and orientation of the sheet you will use. The whole sheet must lie flat on the bed. Both tests below draw in the middle of it.</div>
        <div id="paperInPen"></div>
      </div>
      <div class="stack step">
        <h2>4. Rehearse with nothing fitted</h2>
        <div class="muted">Nobody has seen yet whether a printer waits at the pause. This run is your first look at yours. It makes the same moves as the touch test, with no pen, no holder and no paper. The steps for it are under the preview.</div>
        <div class="row"><button id="rehearseBuild">Open the rehearsal</button></div>
        <div class="muted">Answer after you have printed the rehearsal; the tab cannot see whether you did. Did the printer stop, say that it is paused, and wait until you resumed?</div>
        <div class="row"><button id="waitedYes">Yes, it waited</button><button id="waitedNo">No, or not sure</button></div>
        <div class="muted" id="rehearsedState"></div>
        <div class="muted">The answer is kept for the printer preset. The tab cannot tell machines apart: for a second printer with the same preset, open the rehearsal again.</div>
      </div>
      <div class="stack step">
        <h2>5. Draw the touch test</h2>
        <div class="muted">After the rehearsal, the steps under the preview change to those for a job with the pen: follow them. The test draws ten short lines, each 0.15 mm lower than the last, with 1 to 10 small ticks beside them. If line 1 already marks, the holder shifts or the pen presses hard, switch the printer off. Otherwise, let it finish. Then choose the first line that left a mark. If the test failed, say so here too: that clears the saved height.</div>
        <div class="row"><button id="touchBuild">Open the touch test</button></div>
        <div class="row"><label>First line that left a mark<select id="touchLine"><option value="">Choose</option></select></label>
          <button id="touchSet" style="align-self:flex-end">Use this line</button></div>
        <div class="muted" id="touchState"></div>
      </div>
      <div class="stack step">
        <h2>6. Draw the offset cross</h2>
        <div class="muted">Where the pen sits beside the nozzle is still an estimate. This draws a cross in a 40 mm square at the paper's center, with the same four steps at the printer. Place the paper as exactly as you can: an error there ends up in the correction.</div>
        <div class="muted">Take the paper off, fold it in half both ways and unfold it. Lay it with the drawing up and <b>the short line outside the square toward you</b>: that is the side that was at the front of the printer. Type how far the center of the cross is from where the folds meet: +X to the right, +Y away from you, 0 if it is on the fold.</div>
        <div class="row"><button id="offsetBuild">Open the offset cross</button></div>
        <div class="row"><input id="dx" type="number" step="0.1" placeholder="X mm" aria-label="Cross offset X in mm" style="width:80px">
          <input id="dy" type="number" step="0.1" placeholder="Y mm" aria-label="Cross offset Y in mm" style="width:80px"><button id="offsetSet">Correct the offset</button></div>
      </div>
    </div>

    <div class="stack" id="drawPanel" role="tabpanel" hidden>
      <h2>Text</h2>
      <textarea id="text" spellcheck="false" aria-label="Text to draw">Hello!</textarea>
      <div class="grid2">
        <label>Font<select id="font"><option value="script">Script</option><option value="simplex">Simplex</option></select></label>
        <label>Align<select id="align"><option value="left">Left</option><option value="center">Center</option><option value="right">Right</option></select></label>
        <label>Height (mm)<input id="height_mm" type="number" min="2" max="60" step="0.5" value="8"></label>
        <label>Line spacing<input id="line_spacing" type="number" min="0.8" max="4" step="0.1" value="1.6"></label>
      </div>
      <div class="stack step">
        <h2>Paper</h2>
        <div id="paperInDrawing"><div class="stack" id="paperBlock">
        <div class="grid2">
          <label>Size<select id="paper"><option value="a4">A4</option><option value="a5" selected>A5</option><option value="a6">A6</option><option value="postcard">Postcard</option><option value="custom">Custom</option></select></label>
          <label>Orientation<select id="orientation"><option value="portrait">Portrait</option><option value="landscape">Landscape</option></select></label>
          <label id="customW" hidden>Width (mm)<input id="custom_w" type="number" min="50" max="400" value="120"></label>
          <label id="customH" hidden>Height (mm)<input id="custom_h" type="number" min="50" max="400" value="80"></label>
          <label>Margin (mm)<input id="margin" type="number" min="0" max="50" step="1" value="10"></label>
        </div>
        <div class="row"><span class="muted">Move paper:</span>
          <button data-move="-5,0" aria-label="Move paper left">&larr;</button><button data-move="5,0" aria-label="Move paper right">&rarr;</button>
          <button data-move="0,5">Back</button><button data-move="0,-5">Front</button><button id="centerBtn">Reset</button></div>
        </div></div>
        <div class="grid2"><label>Draw speed (mm/s)<input id="draw_speed" type="number" min="5" max="100" step="5" value="40"></label></div>
        <label class="check"><input id="outline" type="checkbox"> Trace the paper's edge first, pen up, as far as the pen reaches</label>
      </div>
    </div>
    </div>
    <div class="msg" id="penMsg" role="status"></div>
  </div>

  <div class="main">
    <div id="preview"></div>
    <div class="legend">
      <span><i style="background:#fff"></i>Paper</span>
      <span><i style="border-style:dashed;border-color:var(--orca-accent)"></i>Estimated reach of the pen</span>
      <span id="legendPause"><i style="border:2px solid var(--warn);border-radius:50%;width:11px;height:11px"></i>Pen tip at the pause, as planned</span>
      <span id="legendExcluded" hidden><i style="background:#e5484d59;border-color:#e5484d"></i>Kept clear</span>
      <span id="corner"></span></div>
    <div class="every" id="rehearsalSteps">
      <h2>At the printer, for the rehearsal: fit nothing</h2>
      <ol>
        <!--rehearsal steps-->
      </ol>
    </div>
    <div class="every" id="penSteps" hidden>
      <h2>At the printer, for every job with the pen</h2>
      <ol>
        <!--printer steps-->
      </ol>
    </div>
    <div class="banner" id="ask" role="alertdialog" aria-labelledby="askText" hidden><span id="askText"></span>
      <div class="row"><button class="primary" id="askGo">Close that project and open the pen job</button><button id="askCancel">Cancel</button></div></div>
    <div class="bar">
      <div class="texts">
        <div class="stats"><span id="time"></span><span id="length"></span><span id="replaced"></span></div>
        <div class="msg" id="reason"></div>
        <div class="msg muted" id="msg" role="status">Save your open project first: the pen job takes its place in OrcaSlicer.</div>
      </div>
      <button class="big" id="reasonGo" hidden>Set up the pen</button>
      <button class="primary big" id="build" disabled>Open in OrcaSlicer</button>
    </div>
  </div>
</div>
<script>
var el = function (id) { return document.getElementById(id); };
var state = { center: null, last: null, timer: null, printer: null, startTried: false, pen: null, penDirty: false, measuredAgain: false, rehearsed: false, rehearsalOpened: false, rehearsalUnseen: false, job: null, barNamesJob: false, asked: null };
var send = function (m) { m.printer = state.printer; m.accept_untried = el("accept").checked; window.orca.postMessage(m); };
var DESIGN_FIELDS = ["text", "font", "align", "height_mm", "line_spacing", "paper", "orientation", "custom_w", "custom_h", "margin", "draw_speed"];
var PEN_FIELDS = ["offset_x", "offset_y", "protrusion", "spring_travel", "press_depth", "pen_up_lift"];
var NO_LINE = "none", TOUCH_LINES = 10;
var LOOK_EVERY_MS = 2000, PATIENT_LOOKS = 8, MAX_LOOKS = 300;
var WHAT = { build: "The drawing", rehearse: "The rehearsal", calibrate_touch: "The touch test", calibrate_offset: "The offset cross" };

function design() {
  var d = {};
  DESIGN_FIELDS.forEach(function (k) { d[k] = el(k).value; });
  d.outline = el("outline").checked;
  if (state.center) { d.center_x = state.center[0]; d.center_y = state.center[1]; }
  return d;
}
function withCmd(cmd) { var d = design(); d.cmd = cmd; return d; }
function schedule() { clearTimeout(state.timer); state.timer = setTimeout(function () { send(withCmd("preview")); }, 300); }
function msg(text, kind, target) { var m = el(target || "msg"); m.textContent = text; m.className = "msg " + (kind || "muted"); }
function showView(name) {
  var pen = name === "pen";
  el("penPanel").hidden = !pen; el("drawPanel").hidden = pen;
  el(pen ? "paperInPen" : "paperInDrawing").appendChild(el("paperBlock"));  // both tests use the paper too
  el("viewPen").setAttribute("aria-selected", pen); el("viewDrawing").setAttribute("aria-selected", !pen);
}
function openPenSetup() { showView("pen"); document.querySelector(".scroll").scrollTop = 0; }
function accepted() { return state.startTried || el("accept").checked; }
function refreshButtons() {
  var ready = accepted() && !state.penDirty, measured = !!(state.pen && state.pen.measured), calibrated = !!(state.pen && state.pen.touch_z !== null);
  el("rehearseBuild").disabled = !ready || !measured;
  el("waitedYes").disabled = el("waitedNo").disabled = !(state.rehearsalOpened || state.rehearsalUnseen || state.rehearsed);
  el("rehearsedState").textContent = state.rehearsed ? "Your answer: the printer waited at the pause." : state.rehearsalOpened ? "Not answered yet. Until then, the tab makes no job with a pen." : state.rehearsalUnseen ? "The tab cannot see here whether OrcaSlicer opened the rehearsal. Answer only if you opened it and printed it." : measured ? "Open the rehearsal first. You can answer once the tab has seen it open in OrcaSlicer." : "Save your own measurement in step 2 first.";
  el("rehearsalSteps").hidden = state.rehearsed; el("penSteps").hidden = !state.rehearsed;
  el("touchBuild").disabled = !ready || !measured || !state.rehearsed;
  el("touchSet").disabled = state.penDirty || !measured || !state.rehearsed;
  el("offsetBuild").disabled = !ready || !calibrated || !state.rehearsed;
  el("offsetSet").disabled = state.penDirty || !calibrated;
  el("build").disabled = !ready || !(state.last && state.last.ok);
  if (state.penDirty) el("touchState").textContent = "Press Save to use the new pen numbers.";
  else if (!measured) el("touchState").textContent = "Save your own measurement in step 2 first.";
  else if (!calibrated) el("touchState").textContent = "No touch height saved for this pen.";
  else el("touchState").textContent = "Saved touch height: " + state.pen.touch_z.toFixed(2) + " mm, based on the line you chose.";
  showReason();
}
function showReason() {
  var m = state.last, text = "", setup = false;
  if (state.printer && !accepted()) text = "Tick the box under the printer's name to go on.";
  else if (state.penDirty) { text = "The pen settings have changes that are not saved."; setup = true; }
  else if (m && m.reason) { text = m.reason; setup = m.fits; }
  else if (state.pen && !state.pen.offset_checked) { text = "Where the pen lands is still an estimate. Better draw the offset cross first: Pen setup, step 6."; setup = true; }
  el("reason").textContent = text;
  el("reason").className = "msg " + (setup ? "" : "err");
  el("reasonGo").hidden = !setup || !el("penPanel").hidden;
}
function showPen(pen, old) {
  state.pen = pen; el("oldNote").hidden = !old; state.penDirty = state.measuredAgain = false;
  PEN_FIELDS.forEach(function (k) { el(k).value = pen[k]; });
  if (!pen.measured) el("protrusion").value = "";
  el("touchLine").value = "";
  refreshButtons();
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
function showInit(m) {
  if (!m.ok) { msg(m.reason, "err"); return; }
  if (state.printer !== m.printer) { state.center = null; forgetJob(""); el("accept").checked = false; }
  state.printer = m.printer; state.startTried = m.start_tried; takeRehearsal(m);
  el("printer").textContent = "Printer: " + m.printer;
  el("notice").hidden = false; el("noticeText").textContent = m.notice; el("acceptRow").hidden = m.start_tried;
  el("penMore").open = !m.start_tried;
  el("holderX1c").hidden = !m.start_tried; el("holderOther").hidden = m.start_tried; el("slideOn").hidden = !m.start_tried; el("fitOwn").hidden = m.start_tried;
  showPens(m.pens, m.selected_pen); showPen(m.pen, m.old_settings);
  showView(!m.rehearsed || m.pen.touch_z === null || !m.pen.offset_checked ? "pen" : "drawing"); schedule();
}
function askFirst(cmd, text) { state.asked = cmd; el("askText").textContent = text || ""; el("ask").hidden = !cmd; if (cmd) el("askGo").focus(); }
function openJob(cmd, replace) {
  askFirst(null); msg("Writing the job...");
  var m = withCmd(cmd); m.replace_plate = !!replace; send(m);
}
// The reply only says that OrcaSlicer was handed the file. Whether it loaded shows a moment later, in its window title.
function fileReply(m) {
  state.job = null;
  if (m.rehearsed !== undefined) { takeRehearsal(m); schedule(); }
  if (m.ask_replace) { msg(""); askFirst(m.type, m.reason); return; }
  if (!m.ok) { msg(m.reason, "err"); schedule(); return; }
  state.barNamesJob = true;
  // A file that has to be opened by hand is looked for too, but its path stays on screen until it is seen open.
  state.job = { name: m.job, what: WHAT[m.type], empty: m.type === "rehearse", minutes: Math.max(1, Math.round(m.seconds / 60)), looks: 0, open: false, byHand: !m.opened };
  lookLater();
  if (!m.opened) {
    msg(WHAT[m.type] + " is saved, but it could not be opened by itself. In OrcaSlicer, choose File > Open Project and pick the file below. If it asks how to open it, choose Open as project. " + m.path, "err");
    return;
  }
  msg("OrcaSlicer is opening " + lower(state.job.what) + ". If it asks how, choose Open as project, then OK.");
}
function lower(what) { return what.charAt(0).toLowerCase() + what.slice(1); }
function look() { if (state.job) send({ cmd: "job_state", job: state.job.name }); }
function lookLater() { clearTimeout(state.lookTimer); state.lookTimer = setTimeout(look, LOOK_EVERY_MS); }
function jobStateReply(m) {
  var job = state.job;
  if (!job || m.job !== job.name) return;
  if (m.rehearsed !== undefined) { takeRehearsal(m); refreshButtons(); }
  if (m.loaded === null) {
    if (!job.byHand) msg("OrcaSlicer was handed " + lower(job.what) + ". Press Print plate only if its window title says " + job.name + ".gcode."); state.job = null;
  } else if (m.loaded) {
    job.open = true;
    msg(job.what + " is open in OrcaSlicer (about " + job.minutes + " min). The plate in its Preview looks empty, because OrcaSlicer does not draw pen lines. " + (job.empty ? "Fit nothing for this whole run: no pen, no holder, no paper. Empty the bed" : "Take the pen and holder off and empty the bed") + ", then press Print plate there. To print normally afterwards, press Prepare and answer Yes.", "ok");
  } else if (job.open) {
    msg(job.what + " is no longer open in OrcaSlicer."); state.job = null;
  } else {
    job.looks += 1;
    if (job.looks >= PATIENT_LOOKS && !job.byHand) msg(job.what + " has not opened in OrcaSlicer, so do not press Print plate there. If OrcaSlicer is asking something, answer that first: whether to save your project, or how to open the file (Open as project, then OK). If it is not asking, press the button here again.", "err");
    if (job.looks < MAX_LOOKS) lookLater();
  }
}
function forgetJob(text) { state.job = null; if (state.barNamesJob) msg(text); state.barNamesJob = false; }
function takeRehearsal(m) { state.rehearsed = m.rehearsed; state.rehearsalOpened = m.rehearsal_opened; state.rehearsalUnseen = m.rehearsal_unseen; }
function rehearsedReply(m) {
  if (!m.ok) { msg(m.reason, "err", "penMsg"); schedule(); return; }
  takeRehearsal(m); refreshButtons(); schedule();
  // The bar may still say that a job is open and how to print it, which no longer fits the steps above it.
  forgetJob(m.rehearsed ? "The rehearsal is over. Do not print it again: open the touch test instead." : "Do not print a pen job that is still open in OrcaSlicer. To look again, open the rehearsal.");
  if (m.rehearsed) msg("Your answer is saved. Next is step 5, the touch test. The steps under the preview are now those for a job with the pen.", "ok", "penMsg");
  else msg(m.reason, "err", "penMsg");
}
function holderReply(m) {
  if (!m.ok) { msg(m.reason, "err", "penMsg"); return; }
  msg(m.opened ? "OrcaSlicer is opening the holder. If it asks how, choose Import geometry only, then OK." + (m.occupied ? " It lands on what is already on the plate: in Prepare, press Shift+A to move them apart." : "") + " Slice it and print it like any other model."
    : "The holder is saved, but it could not be opened by itself. In OrcaSlicer, choose File > Import and pick: " + m.path, m.opened ? "ok" : "err", "penMsg");
}

function svgEl(name, attrs) {
  var n = document.createElementNS("http://www.w3.org/2000/svg", name);
  for (var k in attrs) n.setAttribute(k, attrs[k]);
  return n;
}
function poly(points) { return points.map(function (p) { return p[0] + "," + (-p[1]); }).join(" "); }
function low(points, axis) { return Math.min.apply(null, points.map(function (p) { return p[axis]; })); }
function high(points, axis) { return Math.max.apply(null, points.map(function (p) { return p[axis]; })); }
// The pen reaches the bed's own shape moved by the pen's offset, as far as that is still on the bed.
function drawReach(svg, bed, moved) {
  [["onBed", bed, moved], ["underPen", moved, bed]].forEach(function (part) {
    var clip = svgEl("clipPath", { id: part[0] });
    clip.appendChild(svgEl("polygon", { points: poly(part[1]) })); svg.appendChild(clip);
    svg.appendChild(svgEl("polygon", { points: poly(part[2]), "clip-path": "url(#" + part[0] + ")", fill: "none",
      style: "stroke: var(--orca-accent)", "stroke-width": "1.2", "stroke-dasharray": "4 3" }));
  });
}
function drawPreview(m) {
  var box = el("preview"); box.innerHTML = "";
  var r = m.paper_rect_bed;
  var x0 = Math.min(low(m.bed, 0), r[0]) - 6, x1 = Math.max(high(m.bed, 0), r[0] + r[2]) + 6;
  var y0 = Math.min(low(m.bed, 1), r[1]) - 16, y1 = Math.max(high(m.bed, 1), r[1] + r[3]) + 6;
  var svg = svgEl("svg", { viewBox: x0 + " " + (-y1) + " " + (x1 - x0) + " " + (y1 - y0), role: "img", "aria-label": "The bed from above, with the paper and the drawing" });
  svg.appendChild(svgEl("polygon", { points: poly(m.bed), fill: "#8a8f98", "fill-opacity": "0.3", stroke: "#8a8f98" }));
  svg.appendChild(svgEl("rect", { x: r[0], y: -(r[1] + r[3]), width: r[2], height: r[3], fill: "#ffffff", "fill-opacity": "0.94", stroke: "#5b6170", "stroke-width": "0.6" }));
  m.excluded.forEach(function (a) {
    svg.appendChild(svgEl("polygon", { points: poly(a), fill: "#e5484d", "fill-opacity": "0.35", stroke: "#e5484d", "stroke-width": "0.5" }));
  });
  var w = m.writing_box;
  svg.appendChild(svgEl("rect", { x: r[0] + w[0], y: -(r[1] + w[3]), width: w[2] - w[0], height: w[3] - w[1], fill: "none",
    stroke: "#9aa3b5", "stroke-width": "0.3", "stroke-dasharray": "1 1" }));
  drawReach(svg, m.bed, m.bed.map(function (p) { return [p[0] + m.pen_offset[0], p[1] + m.pen_offset[1]]; }));
  var ink = svgEl("g", { fill: "none", stroke: m.fits ? "#1f3b73" : "#c22", "stroke-width": "0.6", "stroke-linecap": "round", "stroke-linejoin": "round" });
  m.strokes.forEach(function (flat) {
    var pts = [];
    for (var i = 0; i < flat.length; i += 2) pts.push((flat[i] + r[0]) + "," + (-(flat[i + 1] + r[1])));
    ink.appendChild(svgEl("polyline", { points: pts.join(" ") }));
  });
  svg.appendChild(ink);
  if (m.pen_at_pause) svg.appendChild(svgEl("circle", { cx: m.pen_at_pause[0], cy: -m.pen_at_pause[1], r: "3", fill: "none", style: "stroke: var(--warn)", "stroke-width": "1.4" }));
  var front = svgEl("text", { x: (low(m.bed, 0) + high(m.bed, 0)) / 2, y: -y0 - 3, "text-anchor": "middle", "font-size": "7", style: "fill: var(--orca-fg)" });
  front.textContent = "Front of the printer";
  svg.appendChild(front);
  box.appendChild(svg);
}
function cornerText(m) {
  var dx = Math.round(m.paper_rect_bed[0] - low(m.bed, 0)), dy = Math.round(m.paper_rect_bed[1] - low(m.bed, 1));
  return "Paper's front left corner: " + Math.abs(dx) + " mm to the " + (dx < 0 ? "left" : "right") + " of and " + Math.abs(dy) + " mm " + (dy < 0 ? "in front of" : "behind") + " the bed's front left corner";
}
function showPreview(m) {
  if (m.printer && m.printer !== state.printer) { send({ cmd: "init" }); return; }
  state.last = m;
  if (m.bed) {
    drawPreview(m); el("corner").textContent = cornerText(m); el("legendExcluded").hidden = !m.excluded.length; el("legendPause").hidden = !m.pen_at_pause;
    el("time").textContent = m.seconds ? "About " + Math.max(1, Math.round(m.seconds / 60)) + " min" : "";
    el("length").textContent = m.draw_mm ? "Pen line " + (m.draw_mm / 1000).toFixed(2) + " m" : "";
    el("replaced").textContent = m.replaced.length ? "Not in the font, left as spaces: " + m.replaced.join(" ") : "";
  }
  refreshButtons();
}

window.orca.onMessage(function (m) {
  if (m.type === "init") showInit(m);
  else if (m.type === "preview") showPreview(m);
  else if (WHAT[m.type]) fileReply(m);
  else if (m.type === "rehearsed") rehearsedReply(m);
  else if (m.type === "job_state") jobStateReply(m);
  else if (m.type === "holder") holderReply(m);
  else if (m.type === "pen_select" || m.type === "touch_set" || m.type === "offset_adjust" || m.type === "pen_save") {
    if (!m.ok) { msg(m.reason, "err", "penMsg"); schedule(); return; }
    if (m.type === "pen_select" || m.type === "pen_save") state.center = null;
    if (m.type === "offset_adjust") { el("dx").value = ""; el("dy").value = ""; }
    showPen(m.pen, m.old_settings); schedule();
    if (m.failure) msg(m.failure, "err", "penMsg");
    else if (m.type === "touch_set") msg("Touch height saved. Next is step 6, the offset cross, before your first drawing.", "ok", "penMsg");
    else if (m.type === "offset_adjust") msg("Saved. Open the cross once more on a new sheet to check it, then go to Drawing.", "ok", "penMsg");
    else msg(m.type === "pen_select" ? "" : "Saved for this pen and printer preset." + (m.pen.touch_z === null ? " Before you draw, this measurement needs a new touch test." : ""), "ok", "penMsg");
  }
});

DESIGN_FIELDS.forEach(function (k) { el(k).addEventListener("input", schedule); });
PEN_FIELDS.forEach(function (k) { el(k).addEventListener("input", function () { state.penDirty = true; refreshButtons(); }); });
el("protrusion").addEventListener("input", function () { state.measuredAgain = true; });  // the same number may be a new reading
el("outline").addEventListener("change", schedule);
el("accept").addEventListener("change", refreshButtons);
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
el("viewPen").addEventListener("click", function () { showView("pen"); showReason(); });
el("viewDrawing").addEventListener("click", function () { showView("drawing"); msg("", "", "penMsg"); showReason(); });
el("reasonGo").addEventListener("click", function () { openPenSetup(); showReason(); });
el("build").addEventListener("click", function () { openJob("build"); });
el("askGo").addEventListener("click", function () { openJob(state.asked, true); });
el("askCancel").addEventListener("click", function () { askFirst(null); msg("Nothing was opened."); });
el("holderOpen").addEventListener("click", function () { send({ cmd: "holder" }); });
el("rehearseBuild").addEventListener("click", function () { openJob("rehearse"); });
el("waitedYes").addEventListener("click", function () { send({ cmd: "rehearsed", waited: true }); });
el("waitedNo").addEventListener("click", function () { send({ cmd: "rehearsed", waited: false }); });
el("touchBuild").addEventListener("click", function () { openJob("calibrate_touch"); });
el("offsetBuild").addEventListener("click", function () { openJob("calibrate_offset"); });
el("touchSet").addEventListener("click", function () {
  var line = el("touchLine").value;
  if (!line) msg("Choose the first line that left a mark.", "err", "penMsg");
  else send({ cmd: "touch_set", line: line });
});
el("offsetSet").addEventListener("click", function () { send({ cmd: "offset_adjust", dx: el("dx").value, dy: el("dy").value }); });
el("penChoice").addEventListener("change", function () { send({ cmd: "pen_select", pen: el("penChoice").value }); });
el("penSave").addEventListener("click", function () {
  if (!el("protrusion").value) { msg("Type how far the pen tip sits below the nozzle.", "err", "penMsg"); return; }
  var m = { cmd: "pen_save", measured_again: state.measuredAgain }; PEN_FIELDS.forEach(function (k) { m[k] = el(k).value; }); send(m);
});
// Another printer may have been selected while a different tab was open.
window.addEventListener("focus", function () { schedule(); look(); });
document.addEventListener("visibilitychange", function () { if (!document.hidden) { schedule(); look(); } });
for (var number = 1; number <= TOUCH_LINES; number++) el("touchLine").add(new Option("Line " + number, number));
el("touchLine").add(new Option("No line marked, or test stopped", NO_LINE));
send({ cmd: "init" });
</script>
</body>
</html>
"""


def _items(steps) -> str:
    return "".join(f"<li><b>{number}. {title}</b> {text}</li>" for number, (title, text) in enumerate(steps, start=1))


PAGE_HTML = _PAGE.replace(REHEARSAL_MARK, _items(REHEARSAL_STEPS)).replace(STEPS_MARK, _items(PRINTER_STEPS))
