/* Step 2: driver goals & rankings, active driver cards, auto crossover tuning, optimize/BEM, baffle layout, and port UI. */
import {
  $, $$, COL, PRESETS, STYLE_NAME, actions, api, changeSummary, clone, deepMerge, deltaBadge,
  esc, eur, fmt, grade, isSub, keepPortBuildable, markChange, minWeb, persist, resetAuto, resetXo, state, store, term,
} from './state.js';
import { driverSpecLine, sizeLabel } from './catalog.js';
import { renderChart, resizeCharts } from './charts.js';
import { enableDrag, frontSVG, isoSVG, sideSVG, topSVG, uniq } from './svg.js';
import { refreshPotential } from './start.js';

let toastTimer;
export function toast(html) {
  clearTimeout(toastTimer);
  $('#t-toast').innerHTML = `<div class="toast"><span>${html}</span><button id="t-undo" class="mini">Undo</button><button id="t-toast-x" class="mini">×</button></div>`;
  $('#t-undo').onclick = () => $('#t-undo2').click();
  $('#t-toast-x').onclick = () => { $('#t-toast').innerHTML = ''; };
  toastTimer = setTimeout(() => { $('#t-toast').innerHTML = ''; }, 6500);
}

export function syncGoalsUI() {
  const g = state.goals;
  $('#g-budget').value = g.budget;
  $('#g-budget-r').value = g.budget;
  $$('[data-goal]').forEach((row) => {
    const key = row.dataset.goal;
    row.querySelectorAll('.choice').forEach((btn) => {
      btn.classList.toggle('on', g[key] === btn.dataset.val);
    });
  });

  const setControl = (selector, key) => {
    const el = $(selector);
    if (!el) return;
    if (el.type === 'checkbox') el.checked = !!g[key];
    else el.value = g[key];
  };
  setControl('#g-ways', 'ways');
  setControl('#g-tier', 'tier');
  setControl('#g-stock', 'stock');
  setControl('#g-dual', 'dual');
  $('#g-auto').checked = state.autoPick;
}

export function initGoals() {
  const g = state.goals;
  actions.syncGoalsUI = syncGoalsUI;
  actions.runFind = runFind;
  syncGoalsUI();

  const onBudget = (val) => {
    g.budget = +val;
    $('#g-budget').value = g.budget;
    $('#g-budget-r').value = g.budget;
    persist();
    runFind(true, `budget €${g.budget}`);
  };
  $('#g-budget').onchange = (e) => onBudget(e.target.value);
  $('#g-budget-r').oninput = (e) => { $('#g-budget').value = e.target.value; };
  $('#g-budget-r').onchange = (e) => onBudget(e.target.value);

  $$('[data-goal]').forEach((row) => {
    const key = row.dataset.goal;
    row.querySelectorAll('.choice').forEach((btn) => {
      btn.onclick = () => {
        if (g[key] === btn.dataset.val) return;
        g[key] = btn.dataset.val;
        row.querySelectorAll('.choice').forEach((x) => x.classList.toggle('on', x === btn));

        const goalNames = { amp: 'amplifier', style: 'priority', port: 'bass port' };
        const label = `${goalNames[key]} → ${btn.querySelector('b').textContent}`;
        markChange(label);

        if (key === 'amp' && state.design.crossover) {
          state.design.crossover.mode = g.amp;
          resetXo(state.design);
          state.xoManual = false;
          state.xoTunedKey = null;
        }
        if (key === 'port') {
          if (g.port === 'sealed') {
            state.design.box.type = 'sealed';
          } else {
            state.design.box.type = 'auto';
            state.design.box.port.location = g.port;
            keepPortBuildable(state.design.box.port, 'location');
          }
          state.design.box.fb = null;
          state.design.box.port.d_mm = null;
          state.design.box.port.count = null;
          if (state.design.layout.positions) delete state.design.layout.positions.port;
          state.xoTunedKey = null;
        }

        actions.syncInputs();
        persist();
        if (key !== 'style') actions.simulate(0);
        runFind(true, label);
      };
    });
  });

  const bindGoalSelect = (selector, key, convert = (v) => v) => {
    const el = $(selector);
    if (!el) return;
    el.onchange = () => {
      const raw = el.type === 'checkbox' ? el.checked : el.value;
      g[key] = convert(raw);
      persist();
      refreshPotential();
      runFind(true, key);
    };
  };
  bindGoalSelect('#g-ways', 'ways');
  bindGoalSelect('#g-tier', 'tier', Number);
  bindGoalSelect('#g-stock', 'stock');
  bindGoalSelect('#g-dual', 'dual');

  $('#g-auto').onchange = (e) => {
    state.autoPick = e.target.checked;
    persist();
    if (state.autoPick) runFind(true, 'auto-pick on');
  };
}

let findSeq = 0;
let findTimer;
export function runFind(mayApply = true, label = '') {
  clearTimeout(findTimer);
  findTimer = setTimeout(() => doFind(mayApply, label), 350);
}

async function doFind(mayApply, label) {
  if (isSub()) return;
  const seq = ++findSeq;
  const g = state.goals;
  $('#rank-status').textContent = '· ranking…';

  const req = {
    cabinet: state.design.cabinet,
    sim: state.design.sim,
    budget_eur_pair: g.budget,
    ways: g.ways,
    crossover_mode: g.amp,
    box: g.port === 'sealed' ? 'sealed' : 'auto',
    port_location: g.port === 'sealed' ? 'front' : g.port,
    min_tier: g.tier,
    allow_dual_woofers: g.dual,
    priorities: PRESETS[g.style],
    in_stock_only: g.stock,
    top_n: 6,
  };

  try {
    const found = await api('/api/optimize', req);
    if (seq !== findSeq) return;
    state.find = found;
    $('#rank-status').textContent = `(${found.evaluated})`;
    const rc = $('#rank-count');
    if (rc) rc.textContent = `· ${found.evaluated} sets fit`;

    const top = found.results[0];
    if (mayApply && state.autoPick && top && !isCurrent(top)) {
      const prefix = label ? `${label} · ` : '';
      applyDesign(top.design, `${prefix}best set for “${STYLE_NAME[g.style]}”: ${shortSet(top)}`);
    } else if (mayApply && label && top && isCurrent(top)) {
      const summary = changeSummary(state.result);
      const suffix = summary ? `: ${summary}` : '';
      toast(`<b>${esc(label)}</b>${suffix} · best set for “${STYLE_NAME[g.style]}” is still your current one.`);
    }
    renderRanks();
  } catch (err) {
    $('#rank-list').innerHTML = `<div class="alert bad">${esc(err.message)}</div>`;
    $('#rank-status').textContent = '';
  }
}

function isCurrent(item) {
  const c = state.design.drivers;
  const d = item.design.drivers;
  return (
    c.woofer.id === d.woofer.id
    && (c.woofer.count || 1) === (d.woofer.count || 1)
    && (c.mid?.id || null) === (d.mid?.id || null)
    && c.tweeter.id === d.tweeter.id
  );
}

function shortSet(item) {
  return [item.drivers.woofer, item.drivers.mid, item.drivers.tweeter]
    .filter(Boolean)
    .map((d) => d.model.split(' ')[0])
    .join(' + ');
}

function applyDesign(resolved, why) {
  markChange(why);
  const d = clone(resolved);
  resetAuto(d);
  const keep = {
    cabinet: state.design.cabinet,
    sim: state.design.sim,
    layout: { min_web_mm: state.design.layout.min_web_mm },
  };
  state.design = deepMerge(state.defaults.design, deepMerge(d, keep));
  state.design.layout.positions = null;
  state.xoManual = false;
  state.xoTunedKey = null;
  if (why) state.pendingToast = why;
  actions.syncInputs();
  actions.simulate(0);
  renderRanks();
}

export function renderRanks() {
  const found = state.find;
  if (!found) return;
  if (!found.results.length) {
    $('#rank-list').innerHTML = `<div class="alert warn">No driver set fits (${found.rejected.budget} over budget, ${found.rejected.fit} don't fit). Raise budget or adjust filters.</div>`;
    return;
  }

  $('#rank-list').innerHTML = found.results.map((item, idx) => {
    const m = item.metrics;
    const cur = isCurrent(item);
    const d = item.drivers;
    const badge = idx === 0 ? '★ ' : `#${idx + 1} `;
    const midPart = d.mid ? ` · ${esc(d.mid.brand)} ${fmt(d.mid.nominal_mm / 10, 0)} cm` : '';
    const outOfStock = [d.woofer, d.mid, d.tweeter].some((z) => z && !z.in_stock);
    const stockNote = outOfStock ? ' · <span class="tag warn">stock</span>' : '';
    const proNote = item.pros[0] ? `<div class="why">+ ${esc(item.pros[0])}</div>` : '';

    return `
      <button class="rank ${cur ? 'cur' : ''}" data-rank="${idx}">
        <div class="r1"><span>${badge}${esc(shortSet(item))}</span><span>${eur(m.price_drivers_pair_eur)}</span></div>
        <div class="r2">${esc(d.woofer.brand)} ${fmt(d.woofer.nominal_mm / 10, 0)} cm${midPart} · ${esc(d.tweeter.brand)}${stockNote}</div>
        <div class="r3"><span>${fmt(m.woofer_f3_hz, 0)} Hz</span><span>±${fmt(m.deviation_db)} dB</span><span>${fmt(m.max_spl_40hz, 0)} dB</span>${cur ? '<span>✓ in use</span>' : ''}</div>
        ${proNote}
      </button>`;
  }).join('');

  $$('[data-rank]').forEach((btn) => {
    btn.onclick = () => {
      const item = state.find.results[+btn.dataset.rank];
      if (!isCurrent(item)) applyDesign(item.design, `Driver set → ${shortSet(item)}`);
      const dlg = $('#drv-picker-dialog');
      if (dlg?.open) dlg.close();
    };
  });
}

export function xoSig(design = state.design) {
  if (!design) return '';
  return JSON.stringify([
    design.drivers,
    design.box?.type,
    design.box?.port?.location,
    design.crossover?.mode,
    design.layout?.positions,
  ]);
}

export async function ensureCrossoverTuned(silent = true) {
  if (isSub() || state.xoManual || state.tuningXo || !state.design) return;
  const sig = xoSig();
  if (state.xoTunedKey === sig) return;

  state.tuningXo = true;
  const pill = $('#t-xo-pill');
  if (pill) {
    pill.className = 'pill';
    pill.textContent = 'Tuning crossover…';
  }
  try {
    const res = await api('/api/tune', state.design);
    if (xoSig() !== sig) return;
    state.design.crossover = res.design.crossover;
    state.xoTunedKey = xoSig();
    actions.syncInputs();
    if (!silent) {
      state.pendingToast = `Crossover auto-tuned: ±${fmt(res.before.deviation_db)} → ±${fmt(res.after.deviation_db)} dB`;
    }
    await actions.runSimulate();
  } catch {} finally {
    state.tuningXo = false;
  }
}

const OPT = {
  tune: { url: '/api/tune', label: 'XO only', busy: 'Tuning…', crossoverOnly: true },
  maximize: { url: '/api/maximize', label: 'Auto-optimize', busy: 'Optimizing…', crossoverOnly: false },
};

async function optimizeDesign(kind = 'tune') {
  const opt = OPT[kind];
  const btns = $$('[data-opt]');
  btns.forEach((b) => {
    b.disabled = true;
    if (b.dataset.opt === kind) b.textContent = opt.busy;
  });

  try {
    const before = clone(state.design);
    const res = await api(opt.url, state.design);
    markChange(opt.label);
    state.undo = before;

    if (opt.crossoverOnly) state.design.crossover = res.design.crossover;
    else state.design = deepMerge(state.defaults.design, res.design);
    state.xoManual = false;
    state.xoTunedKey = xoSig();
    actions.syncInputs();
    actions.simulate(0);

    const summary = `response ±${fmt(res.before.deviation_db)} → ±${fmt(res.after.deviation_db)} dB, sensitivity ${fmt(res.before.sensitivity)} → ${fmt(res.after.sensitivity)} dB`;
    const changesHtml = res.changes.map((c) => `<li>${esc(c)}</li>`).join('');
    $('#t-optres').innerHTML = `<div class="optres"><b>${opt.label}: ${summary}</b> <span class="muted">(${res.evals} simulations)</span><ul>${changesHtml}</ul><button id="t-opt-undo" class="mini">Undo</button></div>`;
    state.pendingToast = `${opt.label}: ${summary} – ${res.changes.join(', ')}`;
    $('#t-opt-undo').onclick = () => {
      markChange(`undo ${kind}`);
      state.design = before;
      actions.syncInputs();
      actions.simulate(0);
      $('#t-optres').innerHTML = '';
    };
  } catch (err) {
    $('#t-optres').innerHTML = `<div class="alert bad">${esc(err.message)}</div>`;
  } finally {
    btns.forEach((b) => {
      b.disabled = false;
      b.innerHTML = b.dataset.html || b.dataset.text;
    });
  }
}

export async function runBem() {
  const btn = $('#t-bem');
  btn.disabled = true;
  try {
    const design = clone(state.design);
    delete design.sim.bem;
    const job = await api('/api/bem/start', design);
    for (;;) {
      await new Promise((r) => setTimeout(r, 3000));
      const st = await api(`/api/bem/${job.id}`);
      btn.textContent = `BEM ${st.done || 0}/${st.total}…`;
      if (st.status === 'error') throw new Error(st.error);
      if (st.status === 'done') {
        markChange('BEM verification');
        state.design.sim.bem = { ...st.result, positions_key: job.positions_key };
        state.pendingToast = 'Baffle diffraction replaced by full 3D BEM (80–1200 Hz).';
        actions.simulate(0);
        break;
      }
    }
  } catch (err) {
    $('#t-alerts').innerHTML = `<div class="alert bad">BEM: ${esc(err.message)}</div>`;
  } finally {
    btn.disabled = false;
    btn.textContent = 'BEM';
  }
}

const CAD_ZOOM_MIN = 0.5;
const CAD_ZOOM_MAX = 3.0;

function syncCadZoomUI() {
  const z = state.cadZoom[state.cadView] ?? 1;
  const reset = $('#cad-z-reset');
  if (reset) reset.textContent = `${Math.round(z * 100)}%`;
  const zOut = $('#cad-z-out');
  const zIn = $('#cad-z-in');
  if (zOut) zOut.disabled = z <= CAD_ZOOM_MIN + 0.001;
  if (zIn) zIn.disabled = z >= CAD_ZOOM_MAX - 0.001;
}

function setCadZoom(next) {
  const clamped = Math.round(Math.max(CAD_ZOOM_MIN, Math.min(CAD_ZOOM_MAX, next)) * 100) / 100;
  state.cadZoom[state.cadView] = clamped;
  syncCadZoomUI();
  if (!state.result) return;
  if (state.cadView === 'sections') renderSections(state.result);
  else renderViews(state.result);
}

function setCadView(view) {
  state.cadView = view === 'sections' ? 'sections' : 'front';
  $$('#cad-view-tabs button').forEach((b) => b.classList.toggle('on', b.dataset.cadview === state.cadView));
  $$('.cad-pane').forEach((p) => p.classList.toggle('active', p.id === `cad-pane-${state.cadView}`));
  syncCadZoomUI();
  if (state.cadView === 'sections' && state.result) renderSections(state.result);
  if (state.cadView === 'front' && state.result) renderViews(state.result);
}

function applyWbLayout() {
  const flex = $('#wb-flex');
  if (!flex) return;
  const panes = {};
  $$('.wb-pane').forEach((p) => { panes[p.dataset.pane] = p; });
  const splitters = $$('.wb-splitter');

  state.wbOrder.forEach((id, idx) => {
    const p = panes[id];
    if (!p) return;
    const isCol = !!state.wbCollapsed[id];
    p.classList.toggle('collapsed', isCol);
    const w = Math.max(12, state.wbWidths[id] || 33);
    p.style.flex = isCol ? '0 0 36px' : `${w} 1 0px`;
    p.style.width = isCol ? '36px' : '';
    flex.appendChild(p);
    if (idx < splitters.length) flex.appendChild(splitters[idx]);
  });

  const dualRatio = state.dualRatio ?? 58;
  const pri = $('#pri-plot-slot');
  const sec = $('#sec-plot-slot');
  if (pri && sec) {
    pri.style.flex = state.dualScope ? `${dualRatio} 1 0px` : '1 1 0px';
    sec.style.flex = `${100 - dualRatio} 1 0px`;
  }

  document.body.classList.toggle('dual-scope', !!state.dualScope);
  $$('#scope-mode-seg button').forEach((b) => b.classList.toggle('on', (b.dataset.dual === '1') === !!state.dualScope));
  const pinBtn = $('#btn-pin-ab');
  if (pinBtn) {
    pinBtn.classList.toggle('is-pinned', !!state.pinnedRef);
    pinBtn.textContent = state.pinnedRef ? 'Clear A/B' : 'Pin A/B';
  }

  store.set('wb-order', state.wbOrder);
  store.set('wb-widths', state.wbWidths);
  store.set('wb-collapsed', state.wbCollapsed);
  store.set('dual', state.dualScope);
  store.set('dual-ratio', dualRatio);

  requestAnimationFrame(() => {
    resizeCharts();
    if (state.result && state.step === 'design') {
      renderViews(state.result);
      renderSections(state.result);
    }
  });
}

function initWorkbenchLayout() {
  const savedOrder = store.get('wb-order', null);
  if (Array.isArray(savedOrder) && savedOrder.length === 3 && ['cad', 'plot', 'insp'].every((k) => savedOrder.includes(k))) {
    state.wbOrder = savedOrder;
  }
  const savedWidths = store.get('wb-widths', null);
  if (savedWidths && Number.isFinite(+savedWidths.cad) && Number.isFinite(+savedWidths.plot) && Number.isFinite(+savedWidths.insp)
      && savedWidths.cad >= 12 && savedWidths.plot >= 12 && savedWidths.insp >= 12) {
    state.wbWidths = { cad: +savedWidths.cad, plot: +savedWidths.plot, insp: +savedWidths.insp };
  }
  const savedCol = store.get('wb-collapsed', null);
  if (savedCol && typeof savedCol === 'object') state.wbCollapsed = { ...state.wbCollapsed, ...savedCol };
  state.dualScope = store.get('dual', true);
  const savedRatio = store.get('dual-ratio', 58);
  state.dualRatio = Number.isFinite(+savedRatio) ? Math.max(28, Math.min(76, +savedRatio)) : 58;

  let dragPaneId = null;
  $$('[data-drag-pane]').forEach((h) => {
    h.addEventListener('dragstart', (e) => {
      dragPaneId = h.dataset.dragPane;
      e.dataTransfer.effectAllowed = 'move';
    });
    h.addEventListener('dragend', () => {
      dragPaneId = null;
      $$('.wb-pane').forEach((p) => p.classList.remove('drag-over'));
    });
  });

  $$('.wb-pane').forEach((pane) => {
    pane.addEventListener('dragover', (e) => {
      if (!dragPaneId || pane.dataset.pane === dragPaneId) return;
      e.preventDefault();
      pane.classList.add('drag-over');
    });
    pane.addEventListener('dragleave', () => pane.classList.remove('drag-over'));
    pane.addEventListener('drop', (e) => {
      e.preventDefault();
      pane.classList.remove('drag-over');
      const target = pane.dataset.pane;
      if (!dragPaneId || target === dragPaneId) return;
      const a = state.wbOrder.indexOf(dragPaneId);
      const b = state.wbOrder.indexOf(target);
      [state.wbOrder[a], state.wbOrder[b]] = [state.wbOrder[b], state.wbOrder[a]];
      dragPaneId = null;
      applyWbLayout();
    });
  });

  const blockSelect = (e) => { e.preventDefault(); e.stopImmediatePropagation(); };
  const clientXY = (e) => (e.touches?.[0] || e.changedTouches?.[0] || e);

  $$('.wb-splitter').forEach((sp) => {
    sp.addEventListener('dblclick', () => {
      state.wbWidths = { cad: 31, plot: 47, insp: 22 };
      applyWbLayout();
    });
  });

  const hSp = $('#plot-h-splitter');
  if (hSp) {
    hSp.addEventListener('dblclick', () => {
      state.dualRatio = 58;
      applyWbLayout();
    });
  }

  // Capture-phase splitter resize on window (resists browser extensions & prevents text selection!)
  const startSplitterDrag = (ev) => {
    if (ev.type === 'mousedown' && ev.button !== 0) return;
    const sp = ev.target?.closest?.('.wb-splitter');
    const rowSp = ev.target?.closest?.('#plot-h-splitter');
    if (!sp && !rowSp) return;

    ev.preventDefault();
    ev.stopImmediatePropagation();
    window.getSelection?.()?.removeAllRanges();

    if (sp) {
      const idx = +sp.dataset.splitter;
      const leftId = state.wbOrder[idx];
      const rightId = state.wbOrder[idx + 1];
      if (!leftId || !rightId || state.wbCollapsed[leftId] || state.wbCollapsed[rightId]) return;

      sp.classList.add('active');
      document.body.classList.add('is-resizing-col');
      const leftEl = $(`.wb-pane[data-pane="${leftId}"]`);
      const rightEl = $(`.wb-pane[data-pane="${rightId}"]`);
      const pairPx = (leftEl.getBoundingClientRect().width + rightEl.getBoundingClientRect().width) || 600;
      const startX = clientXY(ev).clientX;
      const startL = state.wbWidths[leftId];
      const startR = state.wbWidths[rightId];
      const total = startL + startR;
      let raf = 0;

      const onMove = (e) => {
        if (e.cancelable) e.preventDefault();
        e.stopImmediatePropagation();
        const frac = (clientXY(e).clientX - startX) / pairPx;
        const nextL = Math.max(14, Math.min(total - 14, startL + frac * total));
        const nextR = total - nextL;
        state.wbWidths[leftId] = nextL;
        state.wbWidths[rightId] = nextR;
        leftEl.style.flex = `${nextL} 1 0px`;
        rightEl.style.flex = `${nextR} 1 0px`;
        if (!raf) {
          raf = requestAnimationFrame(() => {
            raf = 0;
            resizeCharts();
          });
        }
      };
      const onUp = () => {
        sp.classList.remove('active');
        document.body.classList.remove('is-resizing-col');
        window.removeEventListener('selectstart', blockSelect, true);
        window.removeEventListener('mousemove', onMove, true);
        window.removeEventListener('mouseup', onUp, true);
        window.removeEventListener('touchmove', onMove, true);
        window.removeEventListener('touchend', onUp, true);
        applyWbLayout();
      };
      window.addEventListener('selectstart', blockSelect, true);
      window.addEventListener('mousemove', onMove, true);
      window.addEventListener('mouseup', onUp, true);
      window.addEventListener('touchmove', onMove, { capture: true, passive: false });
      window.addEventListener('touchend', onUp, true);
      return;
    }

    if (rowSp) {
      rowSp.classList.add('active');
      document.body.classList.add('is-resizing-row');
      const stack = $('.wb-plot-stack');
      const stackH = stack?.getBoundingClientRect().height || 600;
      const startY = clientXY(ev).clientY;
      const startRatio = state.dualRatio ?? 58;
      const pri = $('#pri-plot-slot');
      const sec = $('#sec-plot-slot');
      let raf = 0;

      const onMove = (e) => {
        if (e.cancelable) e.preventDefault();
        e.stopImmediatePropagation();
        const dp = ((clientXY(e).clientY - startY) / stackH) * 100;
        const next = Math.max(28, Math.min(76, startRatio + dp));
        state.dualRatio = next;
        pri.style.flex = `${next} 1 0px`;
        sec.style.flex = `${100 - next} 1 0px`;
        if (!raf) {
          raf = requestAnimationFrame(() => {
            raf = 0;
            resizeCharts();
          });
        }
      };
      const onUp = () => {
        rowSp.classList.remove('active');
        document.body.classList.remove('is-resizing-row');
        window.removeEventListener('selectstart', blockSelect, true);
        window.removeEventListener('mousemove', onMove, true);
        window.removeEventListener('mouseup', onUp, true);
        window.removeEventListener('touchmove', onMove, true);
        window.removeEventListener('touchend', onUp, true);
        applyWbLayout();
      };
      window.addEventListener('selectstart', blockSelect, true);
      window.addEventListener('mousemove', onMove, true);
      window.addEventListener('mouseup', onUp, true);
      window.addEventListener('touchmove', onMove, { capture: true, passive: false });
      window.addEventListener('touchend', onUp, true);
    }
  };
  window.addEventListener('mousedown', startSplitterDrag, true);
  window.addEventListener('touchstart', startSplitterDrag, { capture: true, passive: false });

  $$('[data-collapse]').forEach((btn) => {
    btn.onclick = (e) => {
      e.stopPropagation();
      state.wbCollapsed[btn.dataset.collapse] = true;
      applyWbLayout();
    };
  });
  $$('[data-uncollapse]').forEach((strip) => {
    strip.onclick = () => {
      state.wbCollapsed[strip.dataset.uncollapse] = false;
      applyWbLayout();
    };
  });

  const resetCols = $('#btn-reset-cols');
  if (resetCols) {
    resetCols.onclick = () => {
      state.wbOrder = ['cad', 'plot', 'insp'];
      state.wbWidths = { cad: 31, plot: 47, insp: 22 };
      state.wbCollapsed = { cad: false, plot: false, insp: false };
      applyWbLayout();
    };
  }

  $$('#scope-mode-seg button').forEach((btn) => {
    btn.onclick = () => {
      state.dualScope = btn.dataset.dual === '1';
      applyWbLayout();
      if (state.result) renderChart();
    };
  });

  $('#btn-spread').onclick = () => {
    state.showSpread = !state.showSpread;
    $('#btn-spread').classList.toggle('is-pinned', state.showSpread);
    $('#btn-spread').setAttribute('aria-pressed', String(state.showSpread));
    renderChart();
  };

  const pinBtn = $('#btn-pin-ab');
  if (pinBtn) {
    pinBtn.onclick = () => {
      if (state.pinnedRef) {
        state.pinnedRef = null;
      } else if (state.result?.curves) {
        state.pinnedRef = clone(state.result.curves);
      }
      applyWbLayout();
      renderChart();
    };
  }

  applyWbLayout();
}

export function initWorkspace() {
  actions.placeChecked = placeChecked;
  actions.runBem = runBem;
  actions.onSelectCad = (sel, redrawSvg = false) => {
    if (state.wbCollapsed.insp) {
      state.wbCollapsed.insp = false;
      applyWbLayout();
    }
    renderSelectedInspector(state.result);
    syncActiveDriverSelection();
    if (redrawSvg) renderViews(state.result);
  };
  actions.onTuneFreq = (key, hz) => {
    if (key === 'fb') {
      markChange(`port fb → ${fmt(hz, 1)} Hz`);
      state.design.box.fb = hz;
      if (state.design.layout.positions) delete state.design.layout.positions.port;
    } else if (key === 'f_wm' || key === 'f_mt') {
      markChange(`crossover ${key === 'f_wm' ? 'W→M' : 'M→T'} → ${fmt(hz, 0)} Hz`);
      state.design.crossover[key] = hz;
      state.xoManual = true;
    }
    actions.syncInputs();
    actions.simulate(0);
  };

  initWorkbenchLayout();

  $$('#cad-view-tabs button').forEach((btn) => {
    btn.onclick = () => setCadView(btn.dataset.cadview);
  });

  $('#cad-z-out').onclick = () => setCadZoom((state.cadZoom[state.cadView] ?? 1) - 0.25);
  $('#cad-z-in').onclick = () => setCadZoom((state.cadZoom[state.cadView] ?? 1) + 0.25);
  $('#cad-z-reset').onclick = () => setCadZoom(1);
  syncCadZoomUI();

  const cadBodyEl = $('.wb-cad-body');
  if (cadBodyEl) {
    cadBodyEl.addEventListener('wheel', (e) => {
      if (!e.ctrlKey && !e.metaKey) return;
      e.preventDefault();
      const cur = state.cadZoom[state.cadView] ?? 1;
      const factor = e.deltaY < 0 ? 1.15 : 1 / 1.15;
      setCadZoom(cur * factor);
    }, { passive: false });

    cadBodyEl.addEventListener('pointerdown', (e) => {
      if (e.button !== 0 || e.target.closest('g.drag, g.cad-port-click, button, input, a')) return;
      const z = state.cadZoom[state.cadView] ?? 1;
      if (z <= 1.001) return;
      const scroller = state.cadView === 'sections' ? e.target.closest('.sec-vp') : cadBodyEl;
      if (!scroller) return;
      const panHost = state.cadView === 'sections' ? scroller : $('#t-views');
      const sx = e.clientX;
      const sy = e.clientY;
      const sl = scroller.scrollLeft;
      const st = scroller.scrollTop;
      panHost?.classList.add('panning');
      const onMove = (ev) => {
        scroller.scrollLeft = sl - (ev.clientX - sx);
        scroller.scrollTop = st - (ev.clientY - sy);
      };
      const onUp = () => {
        panHost?.classList.remove('panning');
        window.removeEventListener('pointermove', onMove);
        window.removeEventListener('pointerup', onUp);
      };
      window.addEventListener('pointermove', onMove);
      window.addEventListener('pointerup', onUp);
    });
  }

  // Popovers (Notes & Chart Guide)
  const togglePop = (popId, otherId) => {
    const pop = $(popId);
    const other = $(otherId);
    if (other) other.hidden = true;
    if (pop) pop.hidden = !pop.hidden;
  };
  $('#btn-notes').onclick = (e) => { e.stopPropagation(); togglePop('#notes-popover', '#guide-popover'); };
  $('#notes-close').onclick = () => { $('#notes-popover').hidden = true; };
  $('#btn-guide').onclick = (e) => { e.stopPropagation(); togglePop('#guide-popover', '#notes-popover'); };
  $('#guide-close').onclick = () => { $('#guide-popover').hidden = true; };
  document.addEventListener('click', (e) => {
    if (!e.target.closest('.pop-wrap')) {
      if ($('#notes-popover')) $('#notes-popover').hidden = true;
      if ($('#guide-popover')) $('#guide-popover').hidden = true;
    }
  });

  // Live Test Power Scrubber
  const pwrRange = $('#wb-power-range');
  if (pwrRange) {
    pwrRange.oninput = (e) => { $('#wb-power-val').textContent = `${e.target.value} W`; };
    pwrRange.onchange = (e) => {
      const w = +e.target.value;
      markChange(`test power → ${w} W`);
      if (isSub()) state.design.sub.amp_w = w;
      else state.design.sim.design_power_w = w;
      actions.syncInputs();
      actions.simulate(0);
    };
  }

  $('#t-relayout').onclick = () => {
    markChange('auto-layout');
    state.design.layout.positions = null;
    state.sel = null;
    state.xoTunedKey = null;
    actions.simulate(0);
  };

  $('#t-xo-auto').onclick = () => {
    markChange('crossover → automatic');
    state.xoManual = false;
    state.xoTunedKey = null;
    resetXo(state.design);
    actions.syncInputs();
    actions.simulate(0);
  };

  ['#v-clear', '#v-bolts'].forEach((sel) => {
    $(sel).onchange = () => renderViews(state.result);
  });

  $$('#charttabs button[data-chart]').forEach((btn) => {
    btn.onclick = () => {
      state.chart = btn.dataset.chart;
      $$('#charttabs button[data-chart]').forEach((x) => x.classList.toggle('active', x === btn));
      renderChart();
    };
  });

  $$('#sec-charttabs button[data-sec]').forEach((btn) => {
    btn.onclick = () => {
      state.secChart = btn.dataset.sec;
      $$('#sec-charttabs button[data-sec]').forEach((x) => x.classList.toggle('active', x === btn));
      renderChart();
    };
  });

  $('#t-bem').onclick = runBem;
  $('#sub-back').onclick = () => {
    markChange('back to speakers');
    state.design = clone(state.defaults.design);
    state.goals.start = 'fit';
    syncGoalsUI();
    actions.syncInputs();
    actions.simulate(0);
    refreshPotential();
    runFind(false);
  };

  if ($('#t-port-best')) $('#t-port-best').onclick = bestPort;
  if ($('#sub-port-edit')) {
    $('#sub-port-edit').onclick = () => {
      state.sel = { role: 'port', idx: 0 };
      renderSelectedInspector(state.result);
      syncActiveDriverSelection();
    };
  }
  $('#t-build-pill').onclick = () => {
    if ($('#notes-popover')) $('#notes-popover').hidden = false;
  };

  $$('[data-opt]').forEach((btn) => {
    btn.dataset.text = btn.textContent;
    btn.dataset.html = btn.innerHTML;
    btn.onclick = () => optimizeDesign(btn.dataset.opt);
  });

  $('#t-relayout2').onclick = () => $('#t-relayout').click();
  $('#t-undo2').onclick = () => {
    if (!state.undo) return;
    const prevDesign = state.undo;
    state.undo = null;
    state.prev = state.result;
    state.autoPick = false;
    $('#g-auto').checked = false;
    state.design = prevDesign;
    actions.syncInputs();
    actions.simulate(0);
    $('#t-toast').innerHTML = '';
    renderRanks();
  };

  document.addEventListener('keydown', (e) => {
    const moveKeys = ['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'Escape'];
    const editingInput = /INPUT|SELECT/.test(document.activeElement?.tagName);
    if (state.step !== 'design' || !state.sel || !moveKeys.includes(e.key) || editingInput) return;

    e.preventDefault();
    if (e.key === 'Escape') {
      state.sel = null;
      renderViews(state.result);
      renderSelectedInspector(state.result);
      syncActiveDriverSelection();
      return;
    }

    const stepMm = e.shiftKey ? 10 : 1;
    const pos = state.design.layout.positions;
    const { role, idx } = state.sel;
    const current = Array.isArray(pos[role]) ? pos[role][idx] : pos[role];
    if (!current) return;
    const nextPt = { ...current };
    if (e.key === 'ArrowUp') nextPt.y += stepMm;
    if (e.key === 'ArrowDown') nextPt.y -= stepMm;
    if (e.key === 'ArrowLeft') nextPt.x -= stepMm;
    if (e.key === 'ArrowRight') nextPt.x += stepMm;
    placeChecked(role, idx, nextPt, `moved ${role}`);
  });
}

let placing = false;
export async function placeChecked(role, idx, target, label) {
  if (isSub()) {
    markChange(label);
    const pos = state.design.layout.positions;
    if (Array.isArray(pos[role])) pos[role][idx] = { ...pos[role][idx], ...target };
    actions.simulate(0);
    return;
  }
  if (placing) return;
  placing = true;

  try {
    const pos = state.design.layout.positions;
    const getPt = (p) => (Array.isArray(p[role]) ? p[role][idx] : p[role]);
    const from = { ...getPt(pos) };
    const withPt = (pt) => {
      const next = clone(pos);
      if (Array.isArray(next[role])) next[role][idx] = { ...getPt(next), ...pt };
      else next[role] = { ...getPt(next), ...pt };
      return next;
    };
    const checkPt = (pt) => api('/api/layout/check', {
      design: { ...state.design, layout: { ...state.design.layout, positions: withPt(pt) } },
      port: state.result?.port,
    });

    const startCheck = await checkPt(from);
    const targetCheck = await checkPt(target);
    let finalPt = target;
    let reason = null;

    if (!startCheck.ok && targetCheck.errors.length <= startCheck.errors.length) {
      markChange(label);
      state.design.layout.positions = withPt(target);
      actions.simulate(0);
      return;
    }

    if (!targetCheck.ok) {
      reason = targetCheck.errors[0];
      let lo = 0;
      let hi = 1;
      for (let i = 0; i < 7; i++) {
        const t = (lo + hi) / 2;
        const midPt = { x: from.x + (target.x - from.x) * t, y: from.y + (target.y - from.y) * t };
        if ((await checkPt(midPt)).ok) lo = t;
        else hi = t;
      }
      finalPt = from;
      for (const t of [lo, lo * 0.97, lo * 0.9]) {
        const snapped = {
          x: Math.round((from.x + (target.x - from.x) * t) * 2) / 2,
          y: Math.round((from.y + (target.y - from.y) * t) * 2) / 2,
        };
        if (t > 0.02 && (await checkPt(snapped)).ok) {
          finalPt = snapped;
          break;
        }
      }
    }

    if (finalPt.x === from.x && finalPt.y === from.y) {
      renderViews(state.result);
      toast(`<b>Not allowed:</b> ${esc(reason)}`);
      return;
    }
    markChange(label);
    state.design.layout.positions = withPt(finalPt);
    if (reason) state.pendingToast = `Stopped at the closest allowed position – ${reason}`;
    actions.simulate(0);
  } finally {
    placing = false;
  }
}

function buildPill(result, web) {
  const pill = $('#t-build-pill');
  if (!pill) return;
  const p = result.port;
  const m = result.metrics;
  const minW = result.design.layout.min_web_mm ?? 10;
  const portInfo = p ? ` · ${fmt(p.vel_peak_ms, 0)} m/s` : '';
  const boxTxt = `${m.box_type} ${fmt(m.net_volume_L, 0)} L${portInfo}`;
  const webFail = web != null && web < minW - 0.05;
  const issueCnt = result.warnings.length || (webFail ? 1 : 0);

  let pillCls = 'ok';
  if (result.warnings.length) pillCls = 'warn';
  else if (webFail) pillCls = 'bad';

  pill.className = `pill ${pillCls}`;
  pill.textContent = issueCnt
    ? `${issueCnt} ${issueCnt === 1 ? 'issue' : 'issues'} · ${boxTxt}`
    : `Ready · ${boxTxt}`;
  pill.title = result.warnings.length ? result.warnings.join(' | ') : 'All clearances, port speed and dimensions look good.';
}

function inlineKv(label, val, cls = '', tip = '') {
  const tipAttr = tip ? `data-tip="${esc(tip)}"` : '';
  return `<span class="t-kv ${cls}" ${tipAttr}><i class="dot"></i><span class="k">${label}</span><span class="v">${val}</span></span>`;
}

function updateNotesBadge(warnCount, totalCount) {
  const btn = $('#btn-notes');
  if (!btn) return;
  btn.classList.remove('has-warn', 'has-bad');
  if (warnCount > 0) {
    btn.classList.add('has-warn');
    btn.textContent = `${warnCount} warn · ${totalCount}`;
  } else {
    btn.textContent = `${totalCount} ${totalCount === 1 ? 'note' : 'notes'}`;
  }
}

function renderBandChips(r) {
  const host = $('#wb-band-chips');
  if (!host || !r || r.system === 'sub') return;
  const pol = r.design?.crossover?.polarity || {};
  const bands = [
    ['woofer', 'W', COL.woofer],
    r.drivers?.mid ? ['mid', 'M', COL.mid] : null,
    ['tweeter', 'T', COL.tweeter],
  ].filter(Boolean);

  host.innerHTML = bands.map(([role, lbl, col]) => {
    const isSolo = state.solo === role;
    const isMute = !!state.mute?.[role];
    const isInv = (pol[role] ?? 1) < 0;
    return `
      <div class="band-chip">
        <i style="background:${col}"></i><b>${lbl}</b>
        <button type="button" class="solo ${isSolo ? 'on' : ''}" data-band-solo="${role}" title="Solo ${role} on plot">S</button>
        <button type="button" class="mute ${isMute ? 'on' : ''}" data-band-mute="${role}" title="Mute ${role} on plot">M</button>
        <button type="button" class="inv ${isInv ? 'on' : ''}" data-band-inv="${role}" title="Flip ${role} polarity (180°)">Ø</button>
      </div>`;
  }).join('');

  $$('[data-band-solo]').forEach((b) => {
    b.onclick = () => {
      const role = b.dataset.bandSolo;
      state.solo = state.solo === role ? null : role;
      renderBandChips(state.result);
      renderChart();
    };
  });
  $$('[data-band-mute]').forEach((b) => {
    b.onclick = () => {
      const role = b.dataset.bandMute;
      state.mute[role] = !state.mute[role];
      renderBandChips(state.result);
      renderViews(state.result);
      renderChart();
    };
  });
  $$('[data-band-inv]').forEach((b) => {
    b.onclick = () => {
      const role = b.dataset.bandInv;
      const curPol = state.result?.design?.crossover?.polarity || { woofer: 1, mid: 1, tweeter: 1 };
      state.design.crossover.polarity = { ...curPol, [role]: (curPol[role] ?? 1) < 0 ? 1 : -1 };
      state.xoManual = true;
      markChange(`${role} polarity → ${state.design.crossover.polarity[role] < 0 ? 'inverted' : 'normal'}`);
      actions.simulate(0);
    };
  });
}

function syncPowerScrubber(r) {
  const pwr = r.system === 'sub'
    ? (r.design?.sub?.amp_w ?? r.metrics?.amp_w ?? 100)
    : (r.design?.sim?.design_power_w ?? r.curves?.design_power_w ?? 40);
  const range = $('#wb-power-range');
  const val = $('#wb-power-val');
  if (range) {
    range.max = r.system === 'sub' ? '500' : '200';
    range.value = Math.round(pwr);
  }
  if (val) val.textContent = `${Math.round(pwr)} W`;
}

function updateFilmstrip(r) {
  const m = r.metrics || {};
  const c = r.curves || {};
  const p = r.port;
  const setMetric = (key, text, cls = '') => {
    [`#fs-val-${key}`, `#sec-val-${key}`].forEach((sel) => {
      const valEl = $(sel);
      if (!valEl) return;
      valEl.textContent = text;
      const btn = valEl.closest('button');
      if (btn) {
        btn.classList.remove('fs-warn', 'fs-bad');
        if (cls) btn.classList.add(cls);
      }
    });
  };

  if (r.system === 'sub') {
    setMetric('spl', `${fmt(m.out_at_amp_40hz, 0)} dB`);
    const subPortBad = p && (!p.fits || p.vel_peak_ms > p.vel_limit_ms);
    setMetric('port', p ? (!p.fits ? `${fmt(p.length_mm, 0)}mm!` : `${fmt(p.vel_peak_ms, 1)} m/s`) : 'sealed', subPortBad ? 'fs-bad' : '');
    setMetric('maxspl', `${fmt(m.max_spl_30hz, 0)} dB`);
    const xPct = m.xmax_use_pct;
    setMetric('exc', xPct != null ? `${fmt(xPct, 0)}%` : '—', xPct > 100 ? 'fs-bad' : xPct > 85 ? 'fs-warn' : '');
    const zMin = c.impedance ? Math.min(...c.impedance) : null;
    setMetric('imp', zMin ? `${fmt(zMin, 1)} Ω` : '—', zMin && zMin < 3.0 ? 'fs-bad' : '');
    const gdMax = c.group_delay_ms ? Math.max(...c.group_delay_ms.filter((v) => v > 0)) : null;
    setMetric('gd', gdMax ? `${fmt(gdMax, 0)} ms` : '—');
    return;
  }

  setMetric('spl', `±${fmt(m.deviation_db)} dB`, m.deviation_db > 3.5 ? 'fs-bad' : m.deviation_db > 2.2 ? 'fs-warn' : '');
  setMetric('box', `${fmt(m.woofer_f3_hz, 0)} Hz`);
  const portCls = p && (!p.fits || p.vel_peak_ms > p.vel_limit_ms)
    ? 'fs-bad'
    : (p && p.vel_peak_ms > p.vel_limit_ms * 0.8 ? 'fs-warn' : '');
  setMetric('port', p ? (!p.fits ? `${fmt(p.length_mm, 0)}mm!` : `${fmt(p.vel_peak_ms, 1)} m/s`) : 'sealed', portCls);
  setMetric('maxspl', `${fmt(m.max_spl_40hz, 0)} dB`);

  const excArr = c.excursion_filtered_mm || c.excursion_mm || [];
  const excPeak = excArr.length ? Math.max(...excArr) : null;
  const xPct = excPeak && c.xmax_mm ? (excPeak / c.xmax_mm) * 100 : null;
  setMetric('exc', xPct != null ? `${fmt(xPct, 0)}%` : '—', xPct > 100 ? 'fs-bad' : xPct > 85 ? 'fs-warn' : '');

  const zMin = m.z_min_ohm;
  const zCls = zMin != null ? (zMin < 3.0 ? 'fs-bad' : zMin < 3.5 ? 'fs-warn' : '') : '';
  setMetric('imp', zMin != null ? `${fmt(zMin, 1)} Ω` : 'active', zCls);

  const gdArr = c.group_delay_sum_ms || [];
  const gdMax = gdArr.length ? Math.max(...gdArr.filter((v) => v < 100)) : null;
  setMetric('gd', gdMax != null ? `${fmt(gdMax, 0)} ms` : '—');
  setMetric('diff', r.bem?.used ? '3D BEM' : `${fmt(m.baffle_step_f3_hz, 0)} Hz`);
}

function syncActiveDriverSelection() {
  const role = state.sel?.role;
  $$('#active-drivers .ad-card').forEach((card) => {
    const slot = card.dataset.slot;
    card.classList.toggle('is-sel', !!role && slot === role);
  });
}

function applyPortPatch(label, patchFn) {
  markChange(label);
  patchFn(state.design.box);
  if (state.design.layout.positions) delete state.design.layout.positions.port;
  state.xoTunedKey = null;
  state.goals.port = state.design.box.type === 'sealed' ? 'sealed' : (state.design.box.port.location || 'front');
  syncGoalsUI();
  actions.syncInputs();
  persist();
  actions.simulate(0);
}

function renderSelectedInspector(r) {
  const box = $('#wb-sel-card');
  if (!box) return;
  box.classList.remove('sel-port');
  if (!r || !state.sel) {
    box.hidden = true;
    box.innerHTML = '';
    return;
  }

  const { role, idx } = state.sel;
  const pos = r.design?.layout?.positions?.[role];
  const pt = Array.isArray(pos) ? pos[idx] : pos;
  const coordTxt = pt ? `X ${fmt(pt.x, 1)} · Y ${fmt(pt.y, 1)} mm` : '';

  if (role === 'port') {
    box.classList.add('sel-port');
    const p = r.port;
    const isSealed = !p || state.design.box.type === 'sealed';
    const curKind = isSealed ? 'sealed' : (p.shape === 'slot' ? 'slot' : (p.flared ? 'flared' : 'round'));
    const curLoc = state.design.box.port.location || p?.location || 'front';
    const curD = state.design.box.port.d_mm;
    const curCnt = state.design.box.port.count;
    const curSlotW = state.design.box.port.slot_w_mm;
    const curFb = state.design.box.fb;

    const titleTxt = isSealed
      ? 'Sealed enclosure (no port)'
      : (p.shape === 'slot'
        ? `Rect slot ${fmt(p.slot_w_mm, 0)} × ${fmt(p.slot_h_mm, 0)} × ${fmt(p.length_mm, 0)} mm`
        : `${p.count}× ${esc(p.tube_name || 'Round pipe')} Ø${fmt(p.d_mm, 0)} × ${fmt(p.length_mm, 0)} mm`);
    const subTxt = isSealed
      ? `Qtc ${fmt(r.metrics.qtc, 2)} · F3 ${fmt(r.metrics.woofer_f3_hz, 0)} Hz`
      : `fb ${fmt(r.metrics.fb_hz, 1)} Hz · ${fmt(p.vel_peak_ms, 1)} / ${p.vel_limit_ms} m/s · max L ${fmt(p.max_len_mm, 0)} mm`;
    const overLenWarn = (!isSealed && !p.fits)
      ? `<div class="alert bad" style="margin:6px 0">Too long for cabinet (${fmt(p.length_mm, 0)} &gt; ${fmt(p.max_len_mm, 0)} mm). <button type="button" class="mini" id="sel-port-autofit">Auto-fit inside box</button></div>`
      : '';

    const diamBtns = [null, 50, 70, 90, 110, 125].map((d) => {
      const on = (d === null && curD == null) || (d != null && Math.abs((curD ?? -1) - d) < 1);
      return `<button type="button" class="${on ? 'on' : ''}" data-sel-diam="${d ?? ''}">${d == null ? 'Auto' : d}</button>`;
    }).join('');

    const sizeControls = isSealed ? '' : (p.shape === 'slot'
      ? `<div class="grid2 mt-s">
           <label>Slot width mm<input type="number" step="5" min="40" id="sel-port-slotw" value="${curSlotW ?? ''}" placeholder="auto (${fmt(p.slot_w_mm, 0)})"></label>
           <label>Tuning fb Hz<input type="number" step="0.5" id="sel-port-fb" value="${curFb ?? ''}" placeholder="auto (${fmt(r.metrics.fb_hz, 1)})"></label>
         </div>`
      : `<div style="font-size:10px;text-transform:uppercase;letter-spacing:0.04em;color:var(--ink-3);margin-top:6px">Pipe Diameter (mm)</div>
         <div class="diam-presets">${diamBtns}</div>
         <div class="grid3">
           <label>Inner Ø mm<input type="number" step="1" min="20" max="250" id="sel-port-d" value="${curD ?? ''}" placeholder="${fmt(p.d_mm, 0)}"></label>
           <label>Count<input type="number" min="1" max="3" id="sel-port-cnt" value="${curCnt ?? ''}" placeholder="${p.count}"></label>
           <label>fb Hz<input type="number" step="0.5" id="sel-port-fb" value="${curFb ?? ''}" placeholder="${fmt(r.metrics.fb_hz, 1)}"></label>
         </div>`);

    box.hidden = false;
    box.innerHTML = `
      <div class="ins-head"><span>Selected · Bass Port</span><button type="button" class="mini" id="wb-sel-clear">Done</button></div>
      <div class="sel-title"><span>${titleTxt}</span></div>
      <div class="sel-coords">${subTxt}</div>
      ${overLenWarn}
      <div style="font-size:10px;text-transform:uppercase;letter-spacing:0.04em;color:var(--ink-3);margin-bottom:4px">Replace Port Type</div>
      <div class="seg grid2" style="margin-bottom:7px">
        <button type="button" data-sel-pk="round" class="${curKind === 'round' ? 'on' : ''}">Round pipe</button>
        <button type="button" data-sel-pk="flared" class="${curKind === 'flared' ? 'on' : ''}">Flared kit</button>
        <button type="button" data-sel-pk="slot" class="${curKind === 'slot' ? 'on' : ''}">Rect slot</button>
        <button type="button" data-sel-pk="sealed" class="${curKind === 'sealed' ? 'on' : ''}">Sealed</button>
      </div>
      ${isSealed ? '' : `
      <div class="seg" style="margin-bottom:4px">
        <button type="button" class="choice ${curLoc === 'front' ? 'on' : ''}" data-sel-ploc="front"><b>Front</b></button>
        <button type="button" class="choice ${curLoc === 'bottom' ? 'on' : ''}" data-sel-ploc="bottom"><b>Bottom</b></button>
        <button type="button" class="choice ${curLoc === 'rear' ? 'on' : ''}" data-sel-ploc="rear"><b>Rear</b></button>
      </div>`}
      ${sizeControls}
      ${isSealed ? '' : `<div class="row-btns" style="margin:6px 0 0"><button type="button" class="mini wide" id="sel-port-opts-btn">Compare fitting round &amp; rect ports</button></div><div id="sel-port-opts"></div>`}`;

    $('#wb-sel-clear').onclick = () => { state.sel = null; renderViews(r); renderSelectedInspector(r); syncActiveDriverSelection(); };

    const fitBtn = $('#sel-port-autofit');
    if (fitBtn && p) {
      fitBtn.onclick = () => {
        const endCorr = Math.max(0, p.leff_mm - p.length_mm);
        const maxLeff = Math.max(10, p.max_len_mm + endCorr);
        const minFb = Math.ceil((r.metrics.fb_hz * Math.sqrt(p.leff_mm / maxLeff)) * 2) / 2;
        applyPortPatch(`auto-fit port (fb ${fmt(minFb, 1)} Hz)`, (bx) => {
          bx.fb = minFb;
        });
      };
    }

    $$('[data-sel-pk]').forEach((btn) => {
      btn.onclick = () => {
        const k = btn.dataset.selPk;
        applyPortPatch(`port → ${k}`, (bx) => {
          if (k === 'sealed') {
            bx.type = 'sealed';
          } else {
            bx.type = 'vented';
            bx.port.shape = k === 'slot' ? 'slot' : 'round';
            bx.port.flared = k === 'flared';
            keepPortBuildable(bx.port, 'shape');
            if (k === 'slot') { bx.port.d_mm = null; bx.port.count = 1; }
            else { bx.port.slot_w_mm = null; }
          }
        });
      };
    });

    $$('[data-sel-ploc]').forEach((btn) => {
      btn.onclick = () => {
        const loc = btn.dataset.selPloc;
        applyPortPatch(`port location → ${loc}`, (bx) => {
          bx.port.location = loc;
          keepPortBuildable(bx.port, 'location');
        });
      };
    });

    $$('[data-sel-diam]').forEach((btn) => {
      btn.onclick = () => {
        const val = btn.dataset.selDiam === '' ? null : Number(btn.dataset.selDiam);
        applyPortPatch(`port Ø → ${val ? `${val} mm` : 'auto'}`, (bx) => {
          bx.type = 'vented';
          bx.port.shape = 'round';
          bx.port.d_mm = val;
        });
      };
    });

    const dInp = $('#sel-port-d');
    if (dInp) dInp.onchange = () => applyPortPatch(`port Ø → ${dInp.value || 'auto'}`, (bx) => { bx.port.d_mm = dInp.value === '' ? null : Number(dInp.value); });
    const cInp = $('#sel-port-cnt');
    if (cInp) cInp.onchange = () => applyPortPatch(`port count → ${cInp.value || 'auto'}`, (bx) => { bx.port.count = cInp.value === '' ? null : Number(cInp.value); });
    const sInp = $('#sel-port-slotw');
    if (sInp) sInp.onchange = () => applyPortPatch(`slot width → ${sInp.value || 'auto'}`, (bx) => { bx.port.slot_w_mm = sInp.value === '' ? null : Number(sInp.value); });
    const fInp = $('#sel-port-fb');
    if (fInp) fInp.onchange = () => applyPortPatch(`port fb → ${fInp.value || 'auto'}`, (bx) => { bx.fb = fInp.value === '' ? null : Number(fInp.value); });

    const optsBtn = $('#sel-port-opts-btn');
    if (optsBtn) {
      optsBtn.onclick = async () => {
        const host = $('#sel-port-opts');
        host.innerHTML = '<p class="hint">Checking all round, flared &amp; rect slot ports…</p>';
        try {
          const opts = await api('/api/port/options', state.design);
          const lbl = (o) => (o.shape === 'slot' ? `Rect slot ${fmt(o.slot_w_mm, 0)}×${fmt(o.slot_h_mm, 0)}` : `${o.count}× ${o.tube_name || `Ø${fmt(o.d_mm, 0)}`}${o.flared ? ' flared' : ''}`);
          host.innerHTML = `<div class="port-opt-list">${opts.slice(0, 10).map((o, i) => `
            <div class="port-opt-item" data-use-po="${i}">
              <span>${esc(lbl(o))}</span>
              <b>${fmt(o.length_mm, 0)}mm · ${fmt(o.vel_peak_ms, 1)} m/s</b>
            </div>`).join('')}</div>`;
          $$('[data-use-po]').forEach((row) => {
            row.onclick = () => {
              const o = opts[+row.dataset.usePo];
              applyPortPatch(`port → ${lbl(o)}`, (bx) => {
                bx.type = 'vented';
                Object.assign(bx.port, {
                  shape: o.shape,
                  flared: o.flared,
                  d_mm: o.shape === 'slot' ? null : o.d_mm,
                  count: o.count,
                  slot_w_mm: o.slot_w_mm,
                });
              });
            };
          });
        } catch (err) {
          host.innerHTML = `<div class="alert bad">${esc(err.message)}</div>`;
        }
      };
    }
    return;
  }

  const drv = r.drivers?.[role];
  if (!drv) {
    box.hidden = true;
    return;
  }
  box.hidden = false;
  box.innerHTML = `
    <div class="ins-head"><span>Selected · ${esc(role)}</span><button type="button" class="mini" id="wb-sel-clear">Done</button></div>
    <div class="sel-title"><span>${esc(drv.brand)} ${esc(drv.model)}</span></div>
    <div class="sel-coords">${coordTxt} · cutout Ø${fmt(drv.cutout_d_mm, 0)} · depth ${fmt(drv.depth_mm, 0)} mm</div>
    <div class="row-btns" style="margin:0">
      <button type="button" class="mini" id="wb-sel-specs">Specs</button>
      <button type="button" class="mini" id="wb-sel-change">Change</button>
      <button type="button" class="mini" id="wb-sel-rep">Replace</button>
    </div>`;
  $('#wb-sel-clear').onclick = () => { state.sel = null; renderViews(r); renderSelectedInspector(r); syncActiveDriverSelection(); };
  $('#wb-sel-specs').onclick = () => actions.openDriverDetail(drv.id);
  $('#wb-sel-change').onclick = () => actions.openCatalogPicker(role, 'browse');
  $('#wb-sel-rep').onclick = () => actions.openCatalogPicker(role, 'replace', drv.id);
}

export function renderDesign(r) {
  const m = r.metrics;
  const x = r.design.crossover;
  const web = minWeb(r);

  $('#t-metrics').innerHTML = [
    inlineKv(term('F3', 'F3'), `${fmt(m.woofer_f3_hz, 0)} Hz${deltaBadge('woofer_f3_hz', m.woofer_f3_hz, -1, 0)}`, grade('f3', m.woofer_f3_hz, r), `Bass −3 dB (${fmt(m.woofer_f10_hz, 0)} Hz at −10 dB).`),
    inlineKv(term('diffraction', 'Flat'), `±${fmt(m.deviation_db)} dB${deltaBadge('deviation_db', m.deviation_db, -1, 1)}`, grade('dev', m.deviation_db, r), 'Smoothness 150 Hz–10 kHz. Green ≤ ±2 dB.'),
    inlineKv(term('sens', 'Sens'), `${fmt(m.sensitivity_db_2v83_1m)} dB`, grade('sens', m.sensitivity_db_2v83_1m, r), `2.83 V / 1 m · Max ${fmt(m.max_spl_40hz, 0)} dB @ 40 Hz.`),
    inlineKv('Pair', eur(m.price_drivers_pair_eur), 'ok', x.mode === 'passive' ? `Drivers + ≈${eur(2 * m.crossover_parts_eur_each)} passive XO.` : 'Drivers (active DSP).'),
  ].join('');

  buildPill(r, web);
  updateFilmstrip(r);
  renderBandChips(r);
  syncPowerScrubber(r);

  const xp = $('#t-xo-pill');
  if (xp) {
    const tuned = state.xoTunedKey === xoSig();
    xp.className = `pill ${!state.xoManual && tuned ? 'ok' : ''}`;
    if (state.xoManual) xp.textContent = 'XO manual';
    else if (tuned) xp.textContent = 'XO tuned';
    else xp.textContent = 'XO pending';
  }

  const basis = $('#t-basis-pill');
  basis.className = `pill ${r.confidence.level === 'measured' ? 'ok' : ''}`;
  basis.textContent = `Data: ${r.confidence.level}`;
  basis.title = r.confidence.text;

  const sum = changeSummary(r);
  if (state.pendingToast || (sum && Date.now() < state.txUntil + 4000)) {
    const head = state.pendingToast ? esc(state.pendingToast) : `<b>${esc(state.txLabel || 'change')}</b>`;
    toast(`${head}${sum ? `: ${sum}` : ''}`);
    state.pendingToast = null;
  }

  let warnCnt = r.warnings.length;
  const alerts = [
    ...r.warnings.map((w) => `<div class="alert warn">${esc(w)}</div>`),
    ...(r.notes || []).map((n) => `<div class="alert info">${esc(n)}</div>`),
    `<div class="alert info">${esc(r.confidence.text)}</div>`,
  ];
  if (r.bem?.used) {
    alerts.push(`<div class="alert ok">3D BEM verified up to ${fmt(r.bem.f_max, 0)} Hz (edge model above).</div>`);
  } else if (r.bem?.stale) {
    alerts.push('<div class="alert info">The BEM result is out of date after layout changes – run “BEM” again.</div>');
  }
  Object.entries(r.measured || {}).forEach(([role, used]) => {
    const note = role === 'woofer' ? ' (box model below the merge point)' : '';
    alerts.push(`<div class="alert ok">Using measured ${used.join(' + ')} for the ${role}${note}.</div>`);
  });
  ['woofer', 'mid', 'tweeter'].forEach((role) => {
    const drv = r.drivers[role];
    if (!drv) return;
    if (!drv.in_stock) {
      warnCnt += 1;
      alerts.push(`<div class="alert warn">${esc(drv.brand)} ${esc(drv.model)} (${role}) is out of stock. <button class="mini" data-rep-btn="${esc(drv.id)}" data-rep-slot="${role}">Find replacement</button></div>`);
    }
    if (!drv.dims_verified) {
      alerts.push(`<div class="alert info">${esc(drv.brand)} ${esc(drv.model)}: frame dimensions are estimates – check the drawing before cutting.</div>`);
    }
  });
  $('#t-alerts').innerHTML = alerts.length ? alerts.join('') : '<p class="hint">No warnings or notes.</p>';
  updateNotesBadge(warnCnt, alerts.length);

  $$('[data-rep-btn]').forEach((btn) => {
    btn.onclick = () => actions.openCatalogPicker(btn.dataset.repSlot || null, 'replace', btn.dataset.repBtn);
  });

  renderViews(r);
  renderSections(r);
  renderChart();
  renderRanks();
  renderPort(r);
  renderActiveDrivers(r);
  renderSelectedInspector(r);
  syncActiveDriverSelection();
}

function renderActiveDrivers(r) {
  const host = $('#active-drivers');
  if (!host || !r.drivers) return;

  const slots = [
    ['woofer', 'w', 'Woofer', r.drivers.woofer],
    ['mid', 'm', 'Midrange', r.drivers.mid],
    ['tweeter', 't', 'Tweeter', r.drivers.tweeter],
  ];

  const p = r.port;
  const isSealed = !p || r.design?.box?.type === 'sealed';
  const portTitle = isSealed
    ? 'Sealed (no port)'
    : (p.shape === 'slot'
      ? `Rect slot ${fmt(p.slot_w_mm, 0)}×${fmt(p.slot_h_mm, 0)} × ${fmt(p.length_mm, 0)} mm`
      : `${p.count}× Ø${fmt(p.d_mm, 0)} × ${fmt(p.length_mm, 0)} mm${p.flared ? ' flared' : ''}`);
  const portSpec = isSealed
    ? `Qtc ${fmt(r.metrics.qtc, 2)} · F3 ${fmt(r.metrics.woofer_f3_hz, 0)} Hz`
    : `fb ${fmt(r.metrics.fb_hz, 1)} Hz · ${fmt(p.vel_peak_ms, 1)} / ${p.vel_limit_ms} m/s`;
  let portTag = '<span class="tag ok">sealed</span>';
  if (!isSealed) {
    if (!p.fits) portTag = '<span class="tag bad">too long</span>';
    else if (p.vel_peak_ms > p.vel_limit_ms) portTag = '<span class="tag bad">chuffing</span>';
    else portTag = `<span class="tag">${esc(p.location)}</span>`;
  }
  const portCard = `
    <div class="ad-card p" data-slot="port" data-select-port="1" title="Click to change port type, location, diameter or tuning">
      <div class="ad-info">
        <div class="ad-role"><span>Bass Port</span>${portTag}</div>
        <div class="ad-name">${portTitle}</div>
        <div class="ad-specs">${portSpec}</div>
      </div>
      <div class="ad-btns"><button type="button" class="mini" data-select-port="1">Edit</button></div>
    </div>`;

  host.innerHTML = slots.map(([slot, cls, label, drv]) => {
    if (!drv) {
      return `
        <div class="ad-card ${cls}" data-slot="${slot}" data-pick-slot="${slot}">
          <div class="ad-info">
            <div class="ad-role">${label}</div>
            <div class="ad-name muted">None (2-way)</div>
            <div class="ad-specs">Click + Add to pick a midrange</div>
          </div>
          <div class="ad-btns"><button class="mini" data-pick-slot="${slot}">+ Add</button></div>
        </div>`;
    }
    let priceTxt = 'no price';
    if (drv.price_eur > 0) priceTxt = `€${fmt(drv.price_eur, 0)}`;
    else if (drv.shop?.url) priceTxt = 'EU shop';
    const stockTag = drv.in_stock === false ? '<span class="tag warn">out</span>' : '<span class="tag ok">stock</span>';

    return `
      <div class="ad-card ${cls}" data-slot="${slot}" data-detail-id="${esc(drv.id)}" title="Click for full datasheet specifications">
        <div class="ad-info">
          <div class="ad-role"><span>${label} · ${sizeLabel(drv).replace(' dome', '')} · ${priceTxt}</span>${stockTag}</div>
          <div class="ad-name">${esc(drv.brand)} ${esc(drv.model)}</div>
          <div class="ad-specs">${driverSpecLine(drv)}</div>
        </div>
        <div class="ad-btns">
          <button class="mini" data-pick-slot="${slot}">Change</button>
          <button class="mini" data-rep-slot="${slot}" data-rep-id="${esc(drv.id)}">Replace</button>
        </div>
      </div>`;
  }).join('') + portCard;

  $$('#active-drivers [data-detail-id]').forEach((card) => {
    card.onclick = (e) => { if (!e.target.closest('button')) actions.openDriverDetail(card.dataset.detailId); };
  });
  $$('#active-drivers [data-pick-slot]').forEach((btn) => {
    btn.onclick = (e) => { e.stopPropagation(); actions.openCatalogPicker(btn.dataset.pickSlot, 'browse'); };
  });
  $$('#active-drivers [data-rep-id]').forEach((btn) => {
    btn.onclick = (e) => { e.stopPropagation(); actions.openCatalogPicker(btn.dataset.repSlot, 'replace', btn.dataset.repId); };
  });
  $$('#active-drivers [data-select-port]').forEach((el) => {
    el.onclick = (e) => {
      e.stopPropagation();
      state.sel = { role: 'port', idx: 0 };
      renderSelectedInspector(state.result);
      syncActiveDriverSelection();
      renderViews(state.result);
      $('.insp-scroll')?.scrollTo({ top: 0, behavior: 'smooth' });
    };
  });
}

export function renderSubDesign(r) {
  const m = r.metrics;
  let limitReason = 'cone travel limit';
  if (m.amp_w >= m.rated_power_w) limitReason = 'driver rating';
  else if (m.port_power_w && m.amp_w >= m.port_power_w - 1) limitReason = 'port noise limit';

  $('#t-metrics').innerHTML = [
    inlineKv(term('F3', 'F3'), `${fmt(m.woofer_f3_hz, 0)} Hz${deltaBadge('woofer_f3_hz', m.woofer_f3_hz, -1, 0)}`, m.woofer_f3_hz <= 25 ? 'ok' : m.woofer_f3_hz <= 35 ? 'warn' : 'bad', `−10 dB @ ${fmt(m.woofer_f10_hz, 0)} Hz.`),
    inlineKv('40Hz', `${fmt(m.out_at_amp_40hz, 0)} dB`, m.out_at_amp_40hz >= 105 ? 'ok' : m.out_at_amp_40hz >= 98 ? 'warn' : 'bad', `${fmt(m.amp_w, 0)} W (${limitReason}).`),
    inlineKv('Box', `${fmt(m.net_volume_L, 0)} L`, 'ok', m.fb_hz ? `fb ${fmt(m.fb_hz, 1)} Hz` : `Qtc ${fmt(m.qtc, 2)}`),
    inlineKv('Cost', eur(m.price_drivers_eur), 'ok', `${r.design.drivers.woofer.count || 1}× ${esc(r.drivers.woofer.model)}`),
  ].join('');

  buildPill(r, null);
  updateFilmstrip(r);
  syncPowerScrubber(r);
  const sum = changeSummary(r);
  if (state.pendingToast || (sum && Date.now() < state.txUntil + 4000)) {
    const head = state.pendingToast ? esc(state.pendingToast) : `<b>${esc(state.txLabel || 'change')}</b>`;
    toast(`${head}${sum ? `: ${sum}` : ''}`);
    state.pendingToast = null;
  }

  const alerts = r.warnings.map((w) => `<div class="alert warn">${esc(w)}</div>`);
  if (!r.drivers.woofer.dims_verified) {
    alerts.push(`<div class="alert info">${esc(r.drivers.woofer.model)}: frame dimensions partly estimated – check the drawing before cutting.</div>`);
  }
  $('#t-alerts').innerHTML = alerts.length ? alerts.join('') : '<p class="hint">No warnings or notes.</p>';
  updateNotesBadge(r.warnings.length, alerts.length);

  renderViews(r);
  renderSections(r);
  renderChart();
  renderPort(r);
  renderSelectedInspector(r);
}

function renderPort(r) {
  const p = r.port;
  const el = $('#t-port');
  const shortEl = $('#t-port-short');
  if (!el) return;

  $('#t-port-best').hidden = !p;
  if (shortEl) {
    if (!p) {
      shortEl.textContent = 'sealed (no port)';
    } else {
      const sizeStr = p.shape === 'slot'
        ? `${fmt(p.slot_w_mm, 0)}×${fmt(p.slot_h_mm, 0)} slot`
        : `Ø${fmt(p.d_mm, 0)}`;
      shortEl.textContent = `${p.count}× ${sizeStr} × ${fmt(p.length_mm, 0)} mm · ${fmt(p.vel_peak_ms, 1)} m/s`;
    }
  }
  if (!p) {
    el.innerHTML = '<p class="muted">Sealed box – no port.</p>';
    return;
  }

  const posText = (r.design.layout.positions.port || []).map((q) => (
    q.plan
      ? `x ${fmt(q.x, 0)} / depth ${fmt(q.z, 0)} mm (bottom panel, from left inner wall / baffle)`
      : `x ${fmt(q.x, 0)} / y ${fmt(q.y, 0)} mm on the baffle`
  )).join('; ');

  const typeDesc = p.shape === 'slot'
    ? `slot ${fmt(p.slot_w_mm, 0)} × ${fmt(p.slot_h_mm, 0)} mm (floor = one wall, 18 mm MDF shelf above)`
    : `${p.count}× ${esc(p.tube_name || 'tube')} – inner Ø ${fmt(p.d_mm, 1)} mm, outer Ø ${fmt(p.outer_d_mm, 0)} mm${p.flared ? ', flared ends' : ''}`;

  const rows = [
    ['Type', typeDesc],
    ['Cut length', `${fmt(p.length_mm, 0)} mm each (acoustic length ${fmt(p.leff_mm, 0)} mm incl. end correction) – max that fits ${fmt(p.max_len_mm, 0)} mm`],
    ['Where', `${p.location} · ${posText || '—'}`],
    ['Tuning', `${fmt(r.metrics.fb_hz, 1)} Hz · area ${fmt(p.area_cm2, 1)} cm² · first pipe resonance ${fmt(p.pipe_resonance_hz, 0)} Hz`],
    ['Air speed', `<b>${fmt(p.vel_peak_ms, 1)} m/s</b> peak at ${r.curves.design_power_w ?? r.curves.amp_w} W (quiet < 12, limit ${p.vel_limit_ms} m/s${p.flared ? ' flared' : ''})`],
  ];
  el.innerHTML = `<div class="kv">${rows.map(([k, v]) => `<span>${k}</span><span>${v}</span>`).join('')}</div><div id="t-port-opts"></div>`;
}

async function bestPort() {
  const box = $('#t-port-opts');
  box.innerHTML = '<p class="muted">Checking every pipe, flared kit and slot…</p>';
  try {
    const opts = await api('/api/port/options', state.design);
    const portLabel = (p) => (
      p.shape === 'slot'
        ? `slot ${fmt(p.slot_w_mm, 0)} × ${fmt(p.slot_h_mm, 0)} mm`
        : `${p.count}× ${p.tube_name}`
    );
    const rowsHtml = opts.map((p, i) => `
      <tr>
        <td>${esc(portLabel(p))}</td>
        <td class="num">${fmt(p.length_mm, 0)} mm</td>
        <td class="num">${fmt(p.vel_peak_ms, 1)} / ${p.vel_limit_ms} m/s</td>
        <td><button class="mini" data-pi="${i}">Use</button></td>
      </tr>`).join('');

    box.innerHTML = `
      <h3 class="mt">Ports that fit, quietest first</h3>
      <div class="tablewrap"><table><tr><th>Port</th><th class="num">Length</th><th class="num">Air speed</th><th></th></tr>${rowsHtml}</table></div>
      <p class="hint">Same tuning for all; bigger area = quieter but longer. Slots use the cabinet floor as one wall.</p>`;

    $$('[data-pi]').forEach((btn) => {
      btn.onclick = () => {
        const p = opts[+btn.dataset.pi];
        markChange(`port → ${portLabel(p)}`);
        Object.assign(state.design.box.port, {
          shape: p.shape,
          flared: p.flared,
          d_mm: p.shape === 'slot' ? null : p.d_mm,
          count: p.count,
          slot_w_mm: p.slot_w_mm,
        });
        if (state.design.layout.positions) delete state.design.layout.positions.port;
        state.xoTunedKey = null;
        actions.syncInputs();
        actions.simulate(0);
      };
    });
  } catch (err) {
    box.innerHTML = `<div class="alert bad">${esc(err.message)}</div>`;
  }
}

function cadLegend(r, includeInternal = false) {
  const cp = r.crossover_placement;
  const items = [
    [COL.woofer, 'woofer'],
    [COL.mid, includeInternal && r.chamber ? 'mid & chamber' : 'mid'],
    [COL.tweeter, 'tweeter'],
    [COL.port, 'port'],
  ];
  if (includeInternal && r.damping?.lining_mm) items.push(['var(--cad-wool-stroke)', 'damping']);
  if (cp?.boards?.length) {
    items.push([COL.xo, 'crossover board']);
    if (!cp.all_ok) items.push(['var(--bad)', 'collision']);
  }
  const span = includeInternal ? ' style="grid-column:1 / -1"' : '';
  return `<div class="vlegend"${span}>${items.map(([c, lbl]) => `<span><i style="background:${c}"></i>${lbl}</span>`).join('')}</div>`;
}

function renderViews(r) {
  const host = $('#t-views');
  if (!host || !r) return;
  const cadBody = host.closest('.wb-cad-body');
  const hostW = cadBody?.clientWidth || host.clientWidth || 440;
  const hostH = cadBody?.clientHeight || 520;
  const aspect = (r.geometry.baffle_w + 46) / (r.geometry.baffle_h + 66);
  const maxByHeight = Math.max(170, (hostH - 58) * aspect);
  const sideBySide = hostW > 420 && maxByHeight < hostW * 0.54;
  const maxByWidth = sideBySide ? (hostW - 26) * 0.57 : (hostW - 20);
  const basePxW = Math.max(170, Math.min(380, maxByWidth, maxByHeight));
  const z = state.cadZoom.front ?? 1;
  const pxW = Math.round(basePxW * z);
  const opts = { clear: $('#v-clear').checked, bolts: $('#v-bolts').checked };

  const svgs = r.system === 'sub'
    ? [frontSVG(r, false, true, Math.round(Math.min(340, basePxW * 1.1) * z), opts)]
    : sideBySide
      ? [frontSVG(r, false, true, pxW, opts), frontSVG(r, true, false, Math.round(pxW * 0.66), opts)]
      : [frontSVG(r, false, true, pxW, opts)];

  host.classList.toggle('is-zoomed', z > 1.001);
  host.innerHTML = svgs.map((s) => `<div class="view">${uniq(s)}</div>`).join('') + cadLegend(r, false);
  enableDrag(host.querySelector('svg[data-front="L"]'), r);
}

function renderSections(r) {
  if (!r || state.cadView !== 'sections') return;
  const host = $('#t-sections');
  if (!host) return;
  const g = r.geometry;
  const Dp = g.int_d + g.back_t + g.baffle_t;
  const hostW = host.clientWidth || 380;
  const z = state.cadZoom.sections ?? 1;
  const colW = Math.round(Math.max(150, Math.min(280, Math.floor((hostW - 26) / 2))) * z);
  const wideW = Math.round(Math.max(200, Math.min(360, hostW - 24)) * z);
  const zCls = z > 1.001 ? ' is-zoomed' : '';
  const cp = r.crossover_placement;
  let xoBanner = '';
  if (cp?.boards?.length) {
    const desc = cp.boards.map((b) => {
      const clr = b.port_clearance_mm != null ? `, ${fmt(b.port_clearance_mm, 0)} mm clear of port` : '';
      return `<b>${esc(b.name)}</b> → ${esc(b.wall_label)} (${fmt(b.board_w, 0)}×${fmt(b.board_h, 0)}×${fmt(b.stack_z_mm, 0)} mm${clr})`;
    }).join(' · ');
    const cls = cp.all_ok ? 'ok' : 'warn';
    xoBanner = `<div class="sec-card span-2"><div class="alert ${cls}" style="margin:0;font-size:11.5px"><b>Best crossover placement:</b> ${desc} · displaces <b>${fmt(cp.volume_pcb_L, 2)} L</b> PCB (${fmt(cp.volume_ply_L, 2)} L 9 mm ply). ${cp.damping_note ? esc(cp.damping_note) : ''}</div></div>`;
  }
  host.innerHTML = [
    xoBanner,
    cadLegend(r, true),
    `<div class="sec-card${zCls}"><div class="sec-cap">3D · ${fmt(g.baffle_w, 0)} × ${fmt(g.baffle_h, 0)} × ${fmt(Dp, 0)} mm</div><div class="sec-vp">${uniq(isoSVG(r, colW, false))}</div></div>`,
    `<div class="sec-card${zCls}"><div class="sec-cap">Side Section (front ←)</div><div class="sec-vp">${uniq(sideSVG(r, colW, false))}</div></div>`,
    `<div class="sec-card span-2${zCls}"><div class="sec-cap">Top Section, Left Speaker (front ↓)</div><div class="sec-vp">${uniq(topSVG(r, wideW, false))}</div></div>`,
  ].join('');
}
