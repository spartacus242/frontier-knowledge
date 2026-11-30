// The hero's map: the known as a lit region in the dark, split into fields, with real questions from history on
// its edge. Tap a ? to read the question and when it was asked; tap the haze to see how it was answered. The known
// grows there, and the questions that answer led to appear on the edge, sometimes in another field. Some answers
// settle a question in another field at once. Open questions stay on the edge: they are still unanswered today.
// The questions live in history.js. Plain SVG, no libraries. Respects prefers-reduced-motion.
(function () {
  var svg = document.getElementById('edge');
  var DATA = window.FK_HISTORY;
  if (!svg || !DATA || !DATA.length) return;
  var NS = 'http://www.w3.org/2000/svg';
  var W = 600, H = 540, CX = 300, CY = 270, R0 = 150, FIT = 178;
  var still = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  var FIELDS = [
    { id: 'math', name: 'Mathematics', label: 'MATH', color: '#ffd36e' },
    { id: 'physics', name: 'Physics', label: 'PHYSICS', color: '#ff9b57' },
    { id: 'astro', name: 'Astronomy', label: 'ASTRONOMY', color: '#8fb8ff' },
    { id: 'chem', name: 'Chemistry', label: 'CHEMISTRY', color: '#62d6b4' },
    { id: 'earth', name: 'Earth science', label: 'EARTH', color: '#d9ab7c' },
    { id: 'bio', name: 'Biology', label: 'BIOLOGY', color: '#a9dc6a' },
    { id: 'med', name: 'Medicine', label: 'MEDICINE', color: '#ff8f8f' },
    { id: 'comp', name: 'Computing', label: 'COMPUTING', color: '#c4a7ff' }
  ];
  var NF = FIELDS.length, SPAN = 2 * Math.PI / NF, FI = {};
  FIELDS.forEach(function (f, i) { f.i = i; f.mid = -Math.PI / 2 + i * SPAN; FI[f.id] = f; });

  var byId = {}, parents = {};
  DATA.forEach(function (n) { byId[n.id] = n; });
  DATA.forEach(function (n) {
    (n.leads || []).concat(n.settles || []).forEach(function (c) { (parents[c] = parents[c] || []).push(n.id); });
  });
  var roots = DATA.filter(function (n) { return n.root; }).sort(function (a, b) { return a.year - b.year; });

  // Seeded random, so the picture is the same on every visit until someone plays with it.
  var seed;
  function rnd() { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; }
  function mk(tag, attrs, parent) {
    var n = document.createElementNS(NS, tag);
    for (var k in attrs) n.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(n);
    return n;
  }
  function wrap(a) { a = a % (2 * Math.PI); return a < 0 ? a + 2 * Math.PI : a; }
  function gap(a, b) { var d = Math.abs(wrap(a) - wrap(b)); return Math.min(d, 2 * Math.PI - d); }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }

  // ---- the shape of the known ----
  var bumps, scale;
  function radius(t, target) {
    var r = R0 * (1 + 0.05 * Math.sin(3 * t + 0.5) + 0.035 * Math.sin(5 * t + 1.3) + 0.02 * Math.sin(7 * t + 2.1));
    for (var i = 0; i < bumps.length; i++) {
      var b = bumps[i], d = gap(t, b.t);
      r += (target ? b.A : b.a) * Math.exp(-d * d / (2 * b.w * b.w));
    }
    return r;
  }
  function maxRadius(target) { var m = 0; for (var i = 0; i < 96; i++) m = Math.max(m, radius(i / 96 * 2 * Math.PI, target)); return m; }
  function at(t, r) { return [CX + Math.cos(t) * r, CY + Math.sin(t) * r]; }
  function shapePath(a0, a1, n) {
    var d = '', first = true;
    for (var i = 0; i <= n; i++) {
      var t = a0 + (a1 - a0) * i / n, p = at(t, radius(t) * scale);
      d += (first ? 'M' : 'L') + p[0].toFixed(1) + ' ' + p[1].toFixed(1); first = false;
    }
    return d;
  }

  // ---- static layers ----
  var defs = mk('defs', {}, svg);
  var g1 = mk('radialGradient', { id: 'kg', cx: '50%', cy: '50%', r: '50%' }, defs);
  mk('stop', { offset: '0%', 'stop-color': '#ffd08a', 'stop-opacity': '0.9' }, g1);
  mk('stop', { offset: '60%', 'stop-color': '#f4a340', 'stop-opacity': '0.5' }, g1);
  mk('stop', { offset: '100%', 'stop-color': '#b4540a', 'stop-opacity': '0.3' }, g1);
  var blur = mk('filter', { id: 'soft', x: '-30%', y: '-30%', width: '160%', height: '160%' }, defs);
  mk('feGaussianBlur', { stdDeviation: '14' }, blur);
  var stars = mk('g', { 'class': 'stars', 'aria-hidden': 'true' }, svg);
  seed = 7;
  for (var s = 0; s < 70; s++) mk('circle', { cx: (rnd() * W).toFixed(1), cy: (rnd() * H).toFixed(1), r: (rnd() * 1.1 + 0.3).toFixed(2), opacity: (rnd() * 0.35 + 0.08).toFixed(2) }, stars);
  var farLayer = mk('g', { 'class': 'far', 'aria-hidden': 'true' }, svg);
  var halo = mk('path', { fill: '#f4a340', opacity: '0.3', filter: 'url(#soft)', 'aria-hidden': 'true' }, svg);
  var body = mk('path', { fill: 'url(#kg)', 'aria-hidden': 'true' }, svg);
  var tintLayer = mk('g', { 'aria-hidden': 'true' }, svg);
  var lineLayer = mk('g', { 'class': 'dividers', 'aria-hidden': 'true' }, svg);
  var rim = mk('path', { fill: 'none', stroke: '#ffd08a', 'stroke-width': '2', 'stroke-opacity': '0.85', 'aria-hidden': 'true' }, svg);
  var threadLayer = mk('g', { 'class': 'threads', 'aria-hidden': 'true' }, svg);
  var factLayer = mk('g', { 'class': 'facts' }, svg);
  var labelLayer = mk('g', { 'class': 'field-labels', 'aria-hidden': 'true' }, svg);
  var fxLayer = mk('g', { 'aria-hidden': 'true' }, svg);
  var qLayer = mk('g', { 'class': 'edge-qs' }, svg);
  var tints = [], dividers = [], labels = [];
  FIELDS.forEach(function (f) {
    tints.push(mk('path', { fill: f.color, 'fill-opacity': '0.16' }, tintLayer));
    dividers.push(mk('line', {}, lineLayer));
    var tx = mk('text', { 'text-anchor': 'middle', 'class': 'field-label', fill: f.color }, labelLayer);
    tx.textContent = f.label;
    labels.push(tx);
  });

  var status = document.getElementById('edge-status');
  var resetBtn = document.getElementById('edge-reset');
  var card = document.getElementById('qcard');

  // ---- state ----
  var st, edge, facts, threads, farQs, answered, selected, anim = false;

  function reset() {
    seed = 11; bumps = []; scale = 1; answered = 0; selected = null;
    st = {}; edge = []; facts = []; threads = []; farQs = [];
    qLayer.textContent = ''; factLayer.textContent = ''; threadLayer.textContent = ''; fxLayer.textContent = '';
    DATA.forEach(function (n) { st[n.id] = { s: 'hidden' }; });
    FIELDS.forEach(function (f) { stock(f.id); });
    for (var j = 0; j < 18; j++) farQs.push({ t: rnd() * 2 * Math.PI, d: 1.5 + Math.pow(rnd(), 1.4) * 1.5, s: 0.7 + rnd() * 0.6 });
    layout(true);
    draw();
    intro();
    say('<b>' + edge.length + '</b> questions on the edge. Tap one.');
    if (resetBtn) resetBtn.hidden = true;
  }

  // Each field keeps at least one question you can answer on its edge, while it has any left to give.
  function stock(fid) {
    var live = edge.some(function (id) { return byId[id].f === fid && st[id].s === 'edge'; });
    if (live) return 0;
    for (var i = 0; i < roots.length; i++) {
      var n = roots[i];
      if (n.f === fid && st[n.id].s === 'hidden') { appear(n.id); return 1; }
    }
    return 0;
  }

  function appear(id, from) {
    var n = byId[id], s = st[id];
    if (s.s !== 'hidden') return false;
    s.s = 'edge';
    edge.push(id);
    var g = mk('g', { 'class': 'q fresh', tabindex: '0', role: 'button', 'data-f': n.f }, qLayer);
    g.style.setProperty('--fc', FI[n.f].color);
    mk('circle', { r: '26', 'class': 'q-hit' }, g);
    mk('circle', { r: '17', 'class': 'q-ring' }, g);
    var tx = mk('text', { 'text-anchor': 'middle', y: '6.5' }, g);
    tx.textContent = '?';
    label(g, n);
    g.addEventListener('click', function () { select(id, false); });
    g.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); select(id, true); } });
    s.el = g;
    if (from) { s.x = from[0]; s.y = from[1]; }
    return true;
  }
  function label(g, n) {
    var s = st[n.id];
    g.setAttribute('aria-label', FI[n.f].name + ' question, asked ' + n.asked + ': ' + n.q + (s.s === 'frontier' ? ' Still open.' : ''));
  }

  // Where every question on the edge should sit: spread across its field's slice, in rows if crowded.
  function layout(snap) {
    var ts = targetScale();
    FIELDS.forEach(function (f) {
      var ids = edge.filter(function (id) { return byId[id].f === f.id; });
      var k = 0, row = 0;
      while (k < ids.length) {
        // how many fit side by side in this field's slice at this row's distance
        var rpx = radius(f.mid, true) * ts + 26 + row * 44;
        var per = Math.max(1, Math.floor(SPAN * rpx / 46));
        var inRow = Math.min(per, ids.length - k);
        for (var j = 0; j < inRow; j++, k++) {
          var s = st[ids[k]];
          s.t = inRow === 1 ? f.mid + (row % 2 ? SPAN * 0.18 : 0) : f.mid - SPAN / 2 + SPAN * (j + 0.5) / inRow;
          s.row = row;
          if (snap || s.x == null) { var p = qpos(s); s.x = p[0]; s.y = p[1]; }
        }
        row++;
      }
    });
  }
  function qpos(s) { return at(s.t, radius(s.t, true) * targetScale() + 26 + s.row * 44); }
  function targetScale() { return Math.min(1, FIT / maxRadius(true)); }

  function draw() {
    var full = shapePath(0, 2 * Math.PI, 160) + 'Z';
    body.setAttribute('d', full); rim.setAttribute('d', full); halo.setAttribute('d', full);
    FIELDS.forEach(function (f, i) {
      var a0 = f.mid - SPAN / 2, a1 = f.mid + SPAN / 2;
      tints[i].setAttribute('d', 'M' + CX + ' ' + CY + 'L' + shapePath(a0, a1, 24).slice(1) + 'Z');
      var e = at(a0, radius(a0) * scale);
      dividers[i].setAttribute('x1', CX); dividers[i].setAttribute('y1', CY);
      dividers[i].setAttribute('x2', e[0].toFixed(1)); dividers[i].setAttribute('y2', e[1].toFixed(1));
      var p = at(f.mid, radius(f.mid) * scale * 0.6);
      labels[i].setAttribute('x', p[0].toFixed(1)); labels[i].setAttribute('y', (p[1] + 3.5).toFixed(1));
      labels[i].setAttribute('font-size', (10 * Math.max(0.8, Math.min(1, scale * 1.1))).toFixed(1));
    });
    facts.forEach(function (f) {
      var p = at(f.t, f.r * scale);
      f.x = p[0]; f.y = p[1];
      f.el.setAttribute('transform', 'translate(' + p[0].toFixed(1) + ' ' + p[1].toFixed(1) + ')');
    });
    farLayer.textContent = '';
    var mr = maxRadius() * scale;
    farQs.forEach(function (f) {
      var p = at(f.t, mr * f.d);
      if (p[0] < 10 || p[0] > W - 10 || p[1] < 14 || p[1] > H - 6) return;
      var tx = mk('text', { x: p[0].toFixed(1), y: p[1].toFixed(1), 'text-anchor': 'middle', 'font-size': (15 * f.s).toFixed(1) }, farLayer);
      tx.textContent = '?';
    });
    edge.forEach(function (id) {
      var s = st[id];
      s.el.setAttribute('transform', 'translate(' + s.x.toFixed(1) + ' ' + s.y.toFixed(1) + ')');
    });
    threads.forEach(function (th) {
      var a = pos(th.from), b = pos(th.to);
      if (!a || !b) return;
      var mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2;
      var cx = mx + (CX - mx) * 0.45, cy = my + (CY - my) * 0.45;
      th.el.setAttribute('d', 'M' + a[0].toFixed(1) + ' ' + a[1].toFixed(1) + 'Q' + cx.toFixed(1) + ' ' + cy.toFixed(1) + ' ' + b[0].toFixed(1) + ' ' + b[1].toFixed(1));
    });
  }
  function pos(id) {
    var s = st[id];
    if (s.fact) return [s.fact.x, s.fact.y];
    if (s.x != null) return [s.x, s.y];
    return null;
  }

  // One loop eases everything toward where it should be.
  function kick() { if (!anim) { anim = true; requestAnimationFrame(step); } }
  function step() {
    var k = still ? 1 : 0.11, moving = false;
    bumps.forEach(function (b) { var d = b.A - b.a; if (Math.abs(d) > 0.05) { b.a += d * k; moving = true; } else b.a = b.A; });
    var ts = targetScale(), ds = ts - scale;
    if (Math.abs(ds) > 0.0005) { scale += ds * k; moving = true; } else scale = ts;
    edge.forEach(function (id) {
      var s = st[id], p = qpos(s), dx = p[0] - s.x, dy = p[1] - s.y;
      if (Math.abs(dx) + Math.abs(dy) > 0.3) { s.x += dx * k * 1.2; s.y += dy * k * 1.2; moving = true; } else { s.x = p[0]; s.y = p[1]; }
    });
    draw();
    if (moving) requestAnimationFrame(step); else anim = false;
  }

  // ---- reading and answering ----
  function select(id, fromKeys) {
    if (selected && st[selected].el) st[selected].el.classList.remove('sel');
    if (selected && st[selected].fact) st[selected].fact.el.classList.remove('sel');
    selected = id;
    var s = st[id];
    if (s.el) s.el.classList.add('sel');
    if (s.fact) s.fact.el.classList.add('sel');
    render(id);
    if (fromKeys) {
      var b = card.querySelector('.qc-reveal') || card.querySelector('.qc-q');
      if (b) b.focus();
    } else bringIntoView();
  }
  function bringIntoView() {
    var r = card.getBoundingClientRect(), vh = window.innerHeight || 0;
    if ((r.top > vh - 120 || r.bottom < 0) && card.scrollIntoView) card.scrollIntoView({ behavior: still ? 'auto' : 'smooth', block: 'nearest' });
  }

  function reveal(id) {
    var n = byId[id], s = st[id];
    if (s.s !== 'edge') return;
    var born = 0, across = 0, settled = [];
    if (n.open) {
      s.s = 'frontier';
      s.el.classList.add('frontier');
      label(s.el, n);
    } else {
      know(id, null);
      answered++;
    }
    var from = pos(id);
    (n.leads || []).forEach(function (c) {
      if (appear(c, from)) { born++; if (byId[c].f !== n.f) { across++; thread(id, c, true); } }
      else if (byId[c].f !== n.f && st[c].s !== 'hidden') thread(id, c, false);
    });
    (n.settles || []).forEach(function (c) {
      var cs = st[c];
      if (cs.s === 'known') return;
      var wasEdge = cs.s === 'edge';
      know(c, wasEdge ? null : FI[byId[c].f]);
      answered++;
      settled.push(c);
      thread(id, c, true);
      ripple(c);
      // what the settled question led to opens up too
      (byId[c].leads || []).forEach(function (g) { if (appear(g, pos(c))) born++; });
    });
    var stocked = 0;
    FIELDS.forEach(function (f) { stocked += stock(f.id); });
    layout(false);
    kick();
    render(id, true);
    var msg = n.open ? 'Still open today.' : 'Answered: <b>' + answered + '</b>.';
    if (born) msg += ' ' + born + ' new question' + (born === 1 ? '' : 's') + ' on the edge' + (across ? ', ' + across + ' in another field' : '') + '.';
    if (settled.length) msg += ' It also settled ' + settled.length + ' in ' + settled.map(function (c) { return FI[byId[c].f].name.toLowerCase(); }).join(' and ') + '.';
    var left = edge.filter(function (e) { return st[e].s === 'edge'; }).length;
    if (!left) msg = 'You’ve walked the whole map. What’s left on the edge is still open today: <b>' + edge.length + '</b> questions nobody has answered.';
    say(msg);
    if (resetBtn) resetBtn.hidden = false;
  }

  // A question becomes known: its ? turns into a light inside the field, and the known grows there.
  function know(id, field) {
    var n = byId[id], s = st[id], t;
    if (s.el) {
      t = s.t;
      var el = s.el;
      el.classList.add('gone');
      el.removeAttribute('tabindex');
      setTimeout(function () { el.remove(); }, still ? 0 : 450);
      s.el = null;
      edge.splice(edge.indexOf(id), 1);
    } else {
      t = field.mid + (rnd() - 0.5) * SPAN * 0.7;
    }
    var f = FI[n.f], lo = f.mid - SPAN / 2 + 0.06, hi = f.mid + SPAN / 2 - 0.06;
    var tt = f.mid + Math.max(-1, Math.min(1, (wrap(t - f.mid + Math.PI) - Math.PI) / (SPAN / 2))) * (SPAN / 2 - 0.06);
    if (tt < lo) tt = lo; if (tt > hi) tt = hi;
    var r = radius(tt, true) * (0.72 + rnd() * 0.18);
    var g = mk('g', { 'class': 'fact', 'data-f': n.f }, factLayer);
    g.style.setProperty('--fc', f.color);
    mk('circle', { r: '9', 'class': 'f-hit' }, g);
    mk('circle', { r: '3.4', 'class': 'f-dot' }, g);
    g.addEventListener('click', function () { select(id, false); });
    var fact = { id: id, t: tt + (rnd() - 0.5) * 0.06, r: r, el: g };
    facts.push(fact);
    s.fact = fact; s.s = 'known';
    var k = facts.filter(function (x) { return byId[x.id].f === n.f; }).length;
    bumps.push({ t: tt, a: 0, A: R0 * 0.2 * Math.pow(0.9, k - 1), w: 0.22 });
    var p = at(fact.t, r * scale); fact.x = p[0]; fact.y = p[1];
  }

  function thread(from, to, fresh) {
    for (var i = 0; i < threads.length; i++) if (threads[i].from === from && threads[i].to === to) return;
    var el = mk('path', { 'class': 'thread' + (fresh ? ' fresh' : ''), stroke: FI[byId[to].f].color, pathLength: '1' }, threadLayer);
    threads.push({ from: from, to: to, el: el });
    if (fresh && !still) setTimeout(function () { el.classList.remove('fresh'); }, 2600);
    else el.classList.remove('fresh');
  }
  function ripple(id) {
    if (still) return;
    var p = pos(id); if (!p) return;
    var c = mk('circle', { cx: p[0].toFixed(1), cy: p[1].toFixed(1), r: '4', 'class': 'ripple', stroke: FI[byId[id].f].color }, fxLayer);
    setTimeout(function () { c.remove(); }, 1400);
  }

  // ---- the card under the map ----
  function intro() {
    if (!card) return;
    card.innerHTML = '<p class="qc-meta">From ancient Greece to today</p>' +
      '<h3 class="qc-q" tabindex="-1">Every <span class="qmark">?</span> is a real question someone once asked.</h3>' +
      '<p class="qc-help">Tap one to read it and when it was asked. The answer hides in a haze until you tap it. ' +
      'Then the questions that answer led to appear on the edge, sometimes in another field.</p>';
  }
  function chip(id) {
    var n = byId[id], s = st[id], f = FI[n.f];
    var q = n.q.length > 64 ? n.q.slice(0, 62).replace(/\s+\S*$/, '') + '…' : n.q;
    var tag = s.s === 'known' ? ' <span class="qc-tag">answered</span>' : s.s === 'frontier' ? ' <span class="qc-tag">open</span>' : '';
    return '<button type="button" class="qc-chip" data-go="' + id + '" style="--fc:' + f.color + '"><span class="dot"></span>' +
      '<span class="qc-chip-f">' + esc(f.name) + '</span> ' + esc(q) + tag + '</button>';
  }
  function render(id, justRevealed) {
    if (!card) return;
    var n = byId[id], s = st[id], f = FI[n.f], seen = s.s === 'known' || s.s === 'frontier';
    var h = '<p class="qc-meta"><span class="qc-field" style="--fc:' + f.color + '"><span class="dot"></span>' + esc(f.name) + '</span>' +
      '<span>Asked ' + esc(n.asked) + '</span></p>' +
      '<h3 class="qc-q" id="qc-q" tabindex="-1">' + esc(n.q) + '</h3>' +
      '<p class="qc-by">' + esc(n.by) + '</p>';
    if (!seen) {
      h += '<button type="button" class="qc-reveal" aria-describedby="qc-q"><span class="haze" aria-hidden="true">' + esc(n.a) + '</span>' +
        '<span class="qc-tap">Tap to reveal the answer</span></button>';
    } else {
      h += '<div class="qc-ans' + (justRevealed && !still ? ' clearing' : '') + '" tabindex="-1">' +
        (n.open ? '<p class="qc-open">Still open</p>' : '') +
        '<p class="qc-a">' + esc(n.a) + '</p>' +
        (n.open ? '' : '<p class="qc-who">Answered ' + esc(n.when) + (n.aby ? ' by ' + esc(n.aby) : '') + '</p>') + '</div>';
      var lead = (n.leads || []).filter(function (c) { return st[c].s !== 'hidden'; });
      var sett = (n.settles || []).filter(function (c) { return st[c].s === 'known'; });
      var up = (parents[id] || []).filter(function (p) { return st[p].s === 'known' || st[p].s === 'frontier'; });
      var by = up.filter(function (p) { return (byId[p].settles || []).indexOf(id) >= 0; });
      var from = up.filter(function (p) { return by.indexOf(p) < 0; });
      if (lead.length) h += '<p class="qc-h">This answer led to</p><div class="qc-chips">' + lead.map(chip).join('') + '</div>';
      if (sett.length) h += '<p class="qc-h">It also settled</p><div class="qc-chips">' + sett.map(chip).join('') + '</div>';
      if (by.length) h += '<p class="qc-h">Settled by</p><div class="qc-chips">' + by.map(chip).join('') + '</div>';
      if (from.length) h += '<p class="qc-h">It came from</p><div class="qc-chips">' + from.map(chip).join('') + '</div>';
      h += '<p class="qc-src"><a href="' + esc(n.src) + '" target="_blank" rel="noopener">Source: ' + esc(n.sn) + '</a></p>';
    }
    card.innerHTML = h;
    var rb = card.querySelector('.qc-reveal');
    if (rb) rb.addEventListener('click', function () {
      var keys = document.activeElement === rb;
      reveal(id);
      var a = card.querySelector('.qc-ans');
      if (a && keys) a.focus({ preventScroll: true });
    });
    Array.prototype.forEach.call(card.querySelectorAll('.qc-chip'), function (b) {
      b.addEventListener('click', function () { select(b.getAttribute('data-go'), true); });
    });
    if (justRevealed && !still) {
      var c = card.querySelector('.clearing');
      if (c) requestAnimationFrame(function () { requestAnimationFrame(function () { c.classList.remove('clearing'); }); });
    }
  }

  function say(html) { if (status) status.innerHTML = html; }

  if (resetBtn) resetBtn.addEventListener('click', function () { reset(); if (card) { var q = card.querySelector('.qc-q'); if (q) q.focus(); } });
  reset();
})();
