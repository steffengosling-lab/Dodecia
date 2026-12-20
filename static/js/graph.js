/* Connection graph: a small force layout drawn as SVG. No libraries. */
(function () {
  var dataEl = document.getElementById("graph-data");
  if (!dataEl) return;
  var data = JSON.parse(dataEl.textContent);
  var svg = document.getElementById("graph"), panel = document.getElementById("graph-panel");
  var NS = "http://www.w3.org/2000/svg", W = 1000, H = 620;

  var nodes = data.nodes, byId = {};
  nodes.forEach(function (n) {
    byId[n.id] = n;
    n.r = Math.max(30, Math.min(64, 16 + n.title.length * 3.4));
    n.vx = 0; n.vy = 0; n.pinned = false; n.nbrs = [];
  });
  var edges = data.edges.filter(function (e) { return byId[e.a] && byId[e.b]; });
  edges.forEach(function (e) { e.s = byId[e.a]; e.t = byId[e.b]; e.s.nbrs.push({ node: e.t, edge: e }); e.t.nbrs.push({ node: e.s, edge: e }); });

  // Start from the map coordinates when every place has them, otherwise on a circle.
  var haveXY = nodes.every(function (n) { return n.x !== null && n.y !== null; });
  if (haveXY && nodes.length > 1) {
    var xs = nodes.map(function (n) { return n.x; }), ys = nodes.map(function (n) { return n.y; });
    var x0 = Math.min.apply(null, xs), x1 = Math.max.apply(null, xs), y0 = Math.min.apply(null, ys), y1 = Math.max.apply(null, ys);
    nodes.forEach(function (n) {
      n.px = 90 + (x1 === x0 ? 0.5 : (n.x - x0) / (x1 - x0)) * (W - 180);
      n.py = 90 + (y1 === y0 ? 0.5 : (n.y - y0) / (y1 - y0)) * (H - 180);
    });
  } else {
    nodes.forEach(function (n, i) {
      var a = (i / nodes.length) * Math.PI * 2;
      n.px = W / 2 + Math.cos(a) * (H / 2 - 110); n.py = H / 2 + Math.sin(a) * (H / 2 - 110);
    });
  }
  nodes.forEach(function (n) { n.x = n.px; n.y = n.py; });

  function el(name, attrs, parent) {
    var e = document.createElementNS(NS, name);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  var edgeLayer = el("g", {}, svg), nodeLayer = el("g", {}, svg);
  edges.forEach(function (e) {
    e.g = el("g", { "class": "g-edge" + (e.hidden ? " is-hidden" : "") }, edgeLayer);
    e.line = el("line", {}, e.g);
    e.label = el("text", { "class": "g-edge-label", "text-anchor": "middle" }, e.g);
    e.label.textContent = e.text;
  });
  nodes.forEach(function (n) {
    n.g = el("g", { "class": "g-node" + (n.level < 2 ? " is-hidden" : "") + (n.current ? " is-current" : ""), tabindex: 0 }, nodeLayer);
    n.circle = el("circle", { r: n.r, style: "--h:" + n.hue }, n.g);
    n.text = el("text", { "text-anchor": "middle", dy: "0.35em" }, n.g);
    n.text.textContent = n.title;
    n.g.addEventListener("keydown", function (ev) { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); select(n); } });
  });

  function draw() {
    edges.forEach(function (e) {
      e.line.setAttribute("x1", e.s.x); e.line.setAttribute("y1", e.s.y);
      e.line.setAttribute("x2", e.t.x); e.line.setAttribute("y2", e.t.y);
      e.label.setAttribute("x", (e.s.x + e.t.x) / 2); e.label.setAttribute("y", (e.s.y + e.t.y) / 2 - 5);
    });
    nodes.forEach(function (n) { n.g.setAttribute("transform", "translate(" + n.x + "," + n.y + ")"); });
  }

  function step() {
    var i, j, a, b, dx, dy, d, f, min, energy = 0;
    for (i = 0; i < nodes.length; i++) for (j = i + 1; j < nodes.length; j++) {
      a = nodes[i]; b = nodes[j];
      dx = b.x - a.x; dy = b.y - a.y; d = Math.sqrt(dx * dx + dy * dy) || 0.01;
      min = a.r + b.r + 36;
      f = 9000 / (d * d) + (d < min ? (min - d) * 0.06 : 0);
      dx /= d; dy /= d;
      a.vx -= dx * f; a.vy -= dy * f; b.vx += dx * f; b.vy += dy * f;
    }
    edges.forEach(function (e) {
      dx = e.t.x - e.s.x; dy = e.t.y - e.s.y; d = Math.sqrt(dx * dx + dy * dy) || 0.01;
      f = (d - (150 + (e.s.r + e.t.r) / 2)) * 0.02; dx /= d; dy /= d;
      e.s.vx += dx * f; e.s.vy += dy * f; e.t.vx -= dx * f; e.t.vy -= dy * f;
    });
    nodes.forEach(function (n) {
      n.vx += (W / 2 - n.x) * 0.004; n.vy += (H / 2 - n.y) * 0.004;
      if (n.pinned || n === dragging) { n.vx = 0; n.vy = 0; return; }
      n.vx *= 0.8; n.vy *= 0.8;
      n.x = Math.max(n.r + 4, Math.min(W - n.r - 4, n.x + n.vx));
      n.y = Math.max(n.r + 4, Math.min(H - n.r - 4, n.y + n.vy));
      energy += Math.abs(n.vx) + Math.abs(n.vy);
    });
    return energy;
  }

  var running = false, dragging = null;
  function run() {
    if (running) return;
    running = true;
    (function frame() {
      var energy = step();
      draw();
      if (energy > 0.05 || dragging) requestAnimationFrame(frame); else running = false;
    })();
  }
  for (var k = 0; k < (haveXY ? 40 : 300); k++) step();  // settle before the first paint
  draw();

  // Highlight a place and its routes
  function highlight(n) {
    var near = {};
    if (n) { near[n.id] = true; n.nbrs.forEach(function (x) { near[x.node.id] = true; }); }
    nodes.forEach(function (m) { m.g.classList.toggle("is-dim", !!n && !near[m.id]); });
    edges.forEach(function (e) { e.g.classList.toggle("is-dim", !!n && e.s !== n && e.t !== n); e.g.classList.toggle("is-lit", !!n && (e.s === n || e.t === n)); });
  }

  var selected = null;
  function select(n) {
    selected = n; highlight(n);
    nodes.forEach(function (m) { m.g.classList.toggle("is-selected", m === n); });
    panel.textContent = "";
    var h = document.createElement("h2"); h.textContent = n.title; panel.appendChild(h);
    var p = document.createElement("p"); p.className = "muted";
    p.textContent = n.biome + (n.current ? " · the party is here" : "") + (data.gm ? (n.level >= 2 ? " · known to the party" : " · hidden from the party") : "");
    panel.appendChild(p);
    var h3 = document.createElement("h3"); h3.textContent = "Connected to"; panel.appendChild(h3);
    var ul = document.createElement("ul"); ul.className = "entry-list compact";
    n.nbrs.forEach(function (x) {
      var li = document.createElement("li"), b = document.createElement("button");
      b.type = "button"; b.className = "link-button"; b.textContent = x.node.title;
      b.addEventListener("click", function () { select(x.node); });
      li.appendChild(b);
      if (x.edge.text) { var s = document.createElement("span"); s.className = "muted"; s.textContent = " " + x.edge.text; li.appendChild(s); }
      ul.appendChild(li);
    });
    if (!n.nbrs.length) { var li = document.createElement("li"); li.className = "empty"; li.textContent = "No routes known yet."; ul.appendChild(li); }
    panel.appendChild(ul);
    if (n.url) { var a = document.createElement("a"); a.className = "button"; a.href = n.url; a.textContent = data.gm ? "Open in the GM table" : "Open the entry"; panel.appendChild(a); }
    var actions = document.getElementById("gm-actions");
    if (actions) {
      var box = actions.cloneNode(true); box.hidden = false; box.removeAttribute("id");
      var move = box.querySelector("#gm-move"), rev = box.querySelector("#gm-reveal");
      move.removeAttribute("id"); rev.removeAttribute("id");
      move.elements.location.value = n.id;
      rev.action = rev.action.replace(/\/0\/$/, "/" + n.id + "/");
      panel.appendChild(box);
    }
  }

  // Pointer handling: drag to move, click to select, double-click to release
  function toSvg(ev) {
    var pt = svg.createSVGPoint(); pt.x = ev.clientX; pt.y = ev.clientY;
    return pt.matrixTransform(svg.getScreenCTM().inverse());
  }
  nodes.forEach(function (n) {
    var moved = 0, start = null;
    n.g.addEventListener("pointerdown", function (ev) {
      n.g.setPointerCapture(ev.pointerId); dragging = n; moved = 0; start = toSvg(ev); n.g.classList.add("is-dragging"); run();
    });
    n.g.addEventListener("pointermove", function (ev) {
      if (dragging !== n) return;
      var p = toSvg(ev); moved += Math.abs(p.x - start.x) + Math.abs(p.y - start.y); start = p;
      n.x = Math.max(n.r, Math.min(W - n.r, p.x)); n.y = Math.max(n.r, Math.min(H - n.r, p.y)); draw();
    });
    n.g.addEventListener("pointerup", function () {
      if (dragging !== n) return;
      dragging = null; n.g.classList.remove("is-dragging");
      if (moved > 6) n.pinned = true; else select(n);
      run();
    });
    n.g.addEventListener("dblclick", function () { n.pinned = false; run(); });
    n.g.addEventListener("mouseenter", function () { if (!selected) highlight(n); });
    n.g.addEventListener("mouseleave", function () { highlight(selected); });
  });

  var start = nodes.filter(function (n) { return n.current; })[0];
  if (start) select(start);
})();
