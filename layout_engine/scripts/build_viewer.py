#!/usr/bin/env python3
"""Build the offline single-file layout viewer. Author: Jamie McGhee."""
from __future__ import annotations

import os

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]  # layout_engine/
REPO_ROOT = ROOT.parent
# Benchmark data directory: data/layout_engine/ in this repository (override with PAPER6_LAYOUT_OUT).
LAYOUT_DATA = Path(os.environ.get("PAPER6_LAYOUT_OUT", REPO_ROOT / "data" / "layout_engine")).resolve()


def main():
    data = json.loads((LAYOUT_DATA / "benchmark_results.json").read_text(encoding="utf-8"))
    payload = json.dumps(data, separators=(",", ":"), sort_keys=True)
    html = r'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Chiral Hex Layout Viewer</title>
<style>
body { margin: 0; font-family: sans-serif; background: #10141c; color: #e8eef7; }
header { padding: 12px 16px; background: #182131; border-bottom: 1px solid #2c3b55; }
h1 { margin: 0 0 4px; font-size: 20px; }
.sub { color: #b7c4d8; font-size: 13px; }
.controls { display: flex; flex-wrap: wrap; gap: 10px; padding: 10px 16px; align-items: center; }
label { font-size: 13px; }
button, select { background: #24344d; color: #e8eef7; border: 1px solid #3d5274; border-radius: 4px; padding: 4px 8px; }
#badges { display: flex; flex-wrap: wrap; gap: 6px; padding: 0 16px 8px; }
.badge { font-size: 12px; padding: 3px 8px; border-radius: 10px; background: #1d4d38; }
.badge.bad { background: #6b2430; }
#wrap { display: flex; gap: 12px; padding: 0 16px 16px; overflow: auto; }
canvas { max-width: 100%; height: auto; }
canvas { background: #0b0f16; border: 1px solid #2c3b55; }
#tip { min-width: 240px; font-size: 13px; line-height: 1.4; color: #d5deea; }
</style>
</head>
<body>
<header>
  <h1>Chiral Hex 3D Layout Viewer</h1>
  <div class="sub">Author: Jamie McGhee (Private Offline Workbench)</div>
</header>
<div class="controls">
  <label>Layout <select id="layout"></select></label>
  <label>Floor
    <select id="floor">
      <option value="stack">stacked z=0/1/2</option>
      <option value="0">z = 0</option>
      <option value="1">z = 1</option>
      <option value="2">z = 2</option>
    </select>
  </label>
  <label><input type="checkbox" class="cls" value="clock" checked> Clock/Reset</label>
  <label><input type="checkbox" class="cls" value="data" checked> Data</label>
  <label><input type="checkbox" class="cls" value="branch" checked> Branch</label>
  <label><input type="checkbox" class="cls" value="ram" checked> RAM</label>
  <label>Highlight <select id="net"><option value="">(none)</option></select></label>
</div>
<div id="badges"></div>
<div id="wrap">
  <canvas id="cv" width="1100" height="820"></canvas>
  <div id="tip">Hover a site to inspect (q, r, z), net, hop count and skew/pulse status.</div>
</div>
<script>
const DATA = __PAYLOAD__;
const COLORS = {clock: "#f0c14a", data: "#4ea1ff", branch: "#e07ad6", ram: "#5ddea0"};
const layoutSel = document.getElementById("layout");
const floorSel = document.getElementById("floor");
const netSel = document.getElementById("net");
const canvas = document.getElementById("cv");
const ctx = canvas.getContext("2d");
const tip = document.getElementById("tip");
DATA.benchmarks.forEach((b, i) => {
  const o = document.createElement("option");
  o.value = String(i); o.textContent = b.title || b.name;
  layoutSel.appendChild(o);
});
function bench() { return DATA.benchmarks[Number(layoutSel.value) || 0]; }
function enabledClasses() {
  return new Set([...document.querySelectorAll(".cls")].filter(x => x.checked).map(x => x.value));
}
function axialXY(q, r, size) {
  const x = size * Math.sqrt(3) * (q + r / 2);
  const y = size * 1.5 * r;
  return [x, y];
}
let hit = [];
function draw() {
  const b = bench();
  const floor = floorSel.value;
  const classes = enabledClasses();
  const highlight = netSel.value;
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  hit = [];
  const floors = floor === "stack" ? [0, 1, 2] : [Number(floor)];
  const Lq = b.footprint[0], Lr = b.footprint[1];
  const size = Math.max(1.4, Math.min(4.2, 300 / Math.max(Lq, Lr)));
  floors.forEach((z, fi) => {
    const ox = 40 + fi * 16;
    const oy = 36 + fi * 18;
    ctx.fillStyle = "#8ea0b8";
    ctx.font = "12px sans-serif";
    ctx.fillText("z = " + z, ox, oy - 12);
    const occ = new Map();
    (b.clock_cells || []).forEach(c => {
      if (c[2] === z) occ.set(c[0] + "," + c[1], {kind: "clockmod", name: "CLK"});
    });
    b.modules.forEach(m => m.cells.forEach(c => {
      if (c.z === z) occ.set(c.q + "," + c.r, {kind: "mod", name: m.name, role: c.role});
    }));
    b.nets.forEach(n => {
      if (!classes.has(n.cls)) return;
      n.paths.forEach(path => path.forEach((c, idx) => {
        if (c[2] !== z) return;
        const key = c[0] + "," + c[1];
        const prev = occ.get(key);
        if (prev && prev.kind === "mod") return;
        occ.set(key, {kind: "wire", name: n.name, cls: n.cls, hop: idx, skew: n.skew, budget: n.skew_budget, margin: n.pulse_margin});
      }));
    });
    for (let r = 0; r < Lr; r++) {
      for (let q = 0; q < Lq; q++) {
        const [x, y] = axialXY(q, r, size);
        const px = ox + x + size * 2;
        const py = oy + y + size * 2;
        const info = occ.get(q + "," + r);
        let col = z === 2 ? "#1a2230" : "#17202c";
        if (info) {
          if (info.kind === "clockmod") col = "#6d5a2a";
          else if (info.kind === "mod") col = "#d9e2ef";
          else col = COLORS[info.cls] || "#aaa";
          if (highlight && info.name !== highlight && info.kind === "wire") col = "#2a3548";
          if (highlight && info.name === highlight) col = "#ffffff";
        }
        ctx.beginPath();
        for (let k = 0; k < 6; k++) {
          const ang = Math.PI / 180 * (60 * k - 30);
          const hx = px + size * 0.92 * Math.cos(ang);
          const hy = py + size * 0.92 * Math.sin(ang);
          if (k === 0) ctx.moveTo(hx, hy); else ctx.lineTo(hx, hy);
        }
        ctx.closePath();
        const stackedEmpty = floor === "stack" && !info && z !== 0;
        if (stackedEmpty) {
          ctx.strokeStyle = "rgba(142, 160, 184, 0.28)";
          ctx.lineWidth = 1;
          ctx.stroke();
        } else {
          ctx.fillStyle = col;
          ctx.fill();
        }
        hit.push({px, py, q, r, z, info, size});
      }
    }
  });
  const badges = document.getElementById("badges");
  const items = [
    ["routed", b.routed],
    ["0 violations", b.violations === 0],
    ["verifier", b.verify_ok],
    ["simulation", b.simulation_ok],
    ["z=2 leak " + b.z2_leak_cells, b.z2_leak_cells === 0],
    ["skew " + b.max_hop_skew, true],
    ["pulse margin " + b.min_pulse_width_margin, b.min_pulse_width_margin >= 0]
  ];
  badges.innerHTML = items.map(([t, ok]) => '<span class="badge' + (ok ? '' : ' bad') + '">' + t + '</span>').join("");
}
function refillNets() {
  const b = bench();
  netSel.innerHTML = '<option value="">(none)</option>';
  b.nets.slice().sort((a, c) => a.name.localeCompare(c.name)).forEach(n => {
    const o = document.createElement("option");
    o.value = n.name; o.textContent = n.name + " [" + n.cls + "]";
    netSel.appendChild(o);
  });
}
layoutSel.addEventListener("change", () => { tip.textContent = "Hover a site to inspect (q, r, z), net, hop count and skew/pulse status."; refillNets(); draw(); });
floorSel.addEventListener("change", () => { tip.textContent = "Hover a site to inspect (q, r, z), net, hop count and skew/pulse status."; draw(); });
netSel.addEventListener("change", draw);
document.querySelectorAll(".cls").forEach(x => x.addEventListener("change", draw));
canvas.addEventListener("mousemove", (ev) => {
  const rect = canvas.getBoundingClientRect();
  const mx = (ev.clientX - rect.left) * (canvas.width / rect.width);
  const my = (ev.clientY - rect.top) * (canvas.height / rect.height);
  let best = null, bd = 1e9;
  for (const h of hit) {
    const d = (h.px - mx) ** 2 + (h.py - my) ** 2;
    if (d < bd) { bd = d; best = h; }
  }
  if (!best || bd > (best.size * 1.2) ** 2) {
    tip.textContent = "Hover a site to inspect (q, r, z), net, hop count and skew/pulse status.";
    return;
  }
  const info = best.info;
  let extra = "empty";
  if (info) {
    extra = info.kind + " " + info.name + (info.role ? " / " + info.role : "");
    if (info.kind === "wire") extra += " | hop " + info.hop + " | skew " + info.skew + " / budget " + info.budget + " | pulse margin " + info.margin;
  }
  tip.textContent = "(" + best.q + ", " + best.r + ", " + best.z + ") — " + extra;
});
refillNets();
draw();
</script>
</body>
</html>
'''
    html = html.replace("__PAYLOAD__", payload)
    if "http://" in html or "https://" in html or ("/" + "workspace/") in html:
        raise SystemExit("viewer contains forbidden URL or path")
    out = Path(os.environ.get("PAPER6_VIEWER_OUT", REPO_ROOT / "rebuilt_figures" / "layout_engine" / "ChiralHex_Layout_Viewer.html"))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(html.encode("utf-8"))
    print(out, out.stat().st_size)


if __name__ == "__main__":
    main()
