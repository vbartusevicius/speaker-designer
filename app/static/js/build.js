/* Step 3: tabbed Build & export (Shopping list, Wiring & crossover, CNC & panels, Checklist & summary). */
import { $, $$, COL, actions, api, download, esc, eur, fmt, kv, safeUrl, state, store, term } from './state.js';
import { logX, plotBase } from './charts.js';
import { isoSVG, partSVG, uniq, wiringSVG } from './svg.js';

const WIRING_HELP = `
  <details class="adv">
    <summary>How to read the diagram</summary>
    <p class="hint">
      red = + wire, black = − wire. Parts drawn <b>on</b> the + wire are in <b>series</b>
      (the signal passes through them); parts drawn <b>between</b> + and − are <b>shunts</b>
      (one leg to +, one leg to −). Order matters: build each branch from the input towards
      the driver exactly as shown. “a + b µF” = two capacitors connected in parallel and used
      as one part. A dot = joint; crossing lines without a dot are not connected.
    </p>
  </details>`;

export function setBuildTab(tab) {
  state.btab = tab;
  $$('#build-tabs button').forEach((b) => b.classList.toggle('active', b.dataset.btab === tab));
  $$('.btab').forEach((p) => p.classList.toggle('active', p.id === `btab-${tab}`));
  if (tab === 'check' && document.getElementById('ov-chart')?.data) {
    Plotly.Plots.resize('ov-chart');
  }
}

export function initBuild() {
  $$('[data-dl]').forEach((btn) => { btn.onclick = () => exportFile(btn.dataset.dl); });
  $$('#build-tabs button').forEach((btn) => { btn.onclick = () => setBuildTab(btn.dataset.btab); });
  ['#sheet-size', '#sheet-kerf', '#sheet-grain'].forEach((sel) => { $(sel).onchange = renderSheets; });
  setBuildTab(state.btab || 'bom');
}

async function renderSheets() {
  const host = $('#b-sheets');
  const [sheetW, sheetH] = $('#sheet-size').value.split('x').map(Number);
  try {
    const plan = await api('/api/sheets', {
      design: state.design, sheet_w: sheetW, sheet_h: sheetH, kerf: +$('#sheet-kerf').value, rotate: !$('#sheet-grain').checked,
    });
    const tooBig = plan.too_big.map((name) => `<div class="alert bad">${esc(name)} does not fit on this sheet: choose a bigger one.</div>`).join('');
    host.innerHTML = `${tooBig}
      <p class="hint">${plan.sheets.length} sheet(s) for the whole project, straight saw cuts only, 10 mm trimmed from every edge. A sheet with few panels: ask the shop for a cut-off instead.</p>
      <div class="sheet-plan">${plan.svg}</div>
      <div class="row-btns"><button id="sheet-dl">Download layout (SVG)</button></div>`;
    $('#sheet-dl').onclick = () => download(new Blob([plan.svg], { type: 'image/svg+xml' }), 'sheet_layout.svg');
  } catch (err) {
    host.innerHTML = `<div class="alert bad">${esc(err.message)}</div>`;
  }
}

/** What the drivers cost at the door; `quantities` = { driverId: pieces }. */
async function renderLanded(quantities) {
  const host = $('#b-landed');
  try {
    const cost = await api('/api/landed-cost', quantities);
    const options = cost.countries.map((c) => `<option value="${c.code}">${esc(c.name)}</option>`).join('');
    host.innerHTML = `<h3 class="mt">Drivers delivered to your door</h3>
      <div class="row-btns"><label>Country <select id="landed-country"><option value="">choose…</option>${options}</select></label></div>
      <div id="landed-out"></div>`;
    const select = $('#landed-country');
    const show = () => {
      store.set('country', select.value);
      const c = cost.countries.find((x) => x.code === select.value);
      if (!c) { $('#landed-out').innerHTML = ''; return; }
      const free = c.shipping_eur === 0 ? `free (from ${eur(c.free_from_eur)})` : `€${fmt(c.shipping_eur, 2)}`;
      const other = cost.elsewhere.length ? `<div class="alert info">Not included, no ${esc(cost.shop)} price: ${cost.elsewhere.map(esc).join(', ')}.</div>` : '';
      $('#landed-out').innerHTML = `${kv([
        [`${esc(cost.shop)}, one order, incl. ${c.vat_pct} % VAT`, `€${fmt(c.goods_eur, 2)}`],
        ['Shipping', c.shipping_eur == null ? 'not published: ask the shop' : free],
        ['Total', c.total_eur == null ? '—' : `<b>€${fmt(c.total_eur, 2)}</b>`],
      ])}${other}
        <p class="hint">Estimate. The Dutch list price is changed to your country's VAT. Shipping rates from <a href="${safeUrl(cost.source)}" target="_blank" rel="noopener">the shop's page</a>, read ${esc(cost.checked)}. The cart shows the real price.</p>`;
    };
    select.value = store.get('country', '');
    select.onchange = show;
    show();
  } catch (err) {
    host.innerHTML = `<div class="alert bad">${esc(err.message)}</div>`;
  }
}

const dspEdge = (edge) => (edge ? `${fmt(edge.f_hz, 0)} Hz ${edge.kind}` : '—');

function dspSettings(r, hint) {
  const rows = r.dsp.map((o) => `<tr><td style="color:${COL[o.way] || COL.woofer};font-weight:600">${o.way}</td><td>${dspEdge(o.high_pass)}</td><td>${dspEdge(o.low_pass)}</td><td class="num">${fmt(o.gain_db)} dB</td><td>${o.inverted ? 'inverted' : 'normal'}</td></tr>`).join('');
  return `<h3>DSP settings (per speaker)</h3>
    <div class="tablewrap"><table><tr><th>Output</th><th>High-pass</th><th>Low-pass</th><th class="num">Gain</th><th>Polarity</th></tr>${rows}</table></div>
    <div class="row-btns"><button class="primary" id="b-dsp">Download DSP files (ZIP)</button></div>
    <p class="hint">For miniDSP, CamillaDSP and Equalizer APO, with a table to type into Hypex and others. LR4 = Linkwitz-Riley 24 dB/oct, LR2 = 12 dB/oct, BW2 = Butterworth 12 dB/oct. ${hint}</p>`;
}

async function exportFile(kind, part, extraQs = '') {
  const filenames = {
    zip: 'speaker_project.zip',
    dsp: 'dsp_settings.zip',
    cnc_note: 'CNC_ORDER.md',
    dxf: `${part || 'panels'}.dxf`,
    cutlist: 'cutlist.csv',
    build: 'BUILD.md',
    svg: `${part || 'template'}.svg`,
    xo_board_svg: 'crossover_plywood_1to1.svg',
    xo_board_dxf: 'crossover_plywood.dxf',
    xo_gerber_zip: 'crossover_universal_pcb_gerbers.zip',
    xo_kicad_pcb: 'crossover_universal.kicad_pcb',
  };
  const partsQs = [];
  if (part) partsQs.push(`part=${encodeURIComponent(part)}`);
  if (extraQs) partsQs.push(extraQs);
  const qs = partsQs.length ? `?${partsQs.join('&')}` : '';
  const blob = await api(`/api/export/${kind}${qs}`, state.design, true);
  download(blob, filenames[kind].replace(/[\/ ]/g, '_'));
}

function volumeTable(r) {
  const rows = r.volumes.items
    .map((item) => `<tr><td>${esc(item.label)}</td><td class="num">${fmt(item.L, 2)}</td></tr>`)
    .join('');
  const chamberNote = r.chamber
    ? `<p class="hint">${term('mid_chamber', 'Mid chamber')}: inside ${fmt(r.chamber.inner_w, 0)} × ${fmt(r.chamber.inner_h, 0)} × ${fmt(r.chamber.inner_depth, 0)} mm (12 mm MDF) = ${fmt(r.chamber.Vb_L, 2)} L, resonance ${fmt(r.metrics.mid_chamber_fc_hz, 0)} Hz.</p>`
    : '';
  return `
    <div class="tablewrap">
      <table>
        <tr><th>Item</th><th class="num">Litres</th></tr>
        ${rows}
        <tr class="total"><td>Net volume</td><td class="num">${fmt(r.volumes.net_L, 2)}</td></tr>
        <tr><td>Acts like (with damping)</td><td class="num">${fmt(r.volumes.effective_L, 2)}</td></tr>
      </table>
    </div>
    ${chamberNote}`;
}

export async function renderBuild(r) {
  let parts = [];
  try {
    parts = await api('/api/export/parts', state.design);
  } catch (err) {
    $('#b-parts').innerHTML = `<div class="alert bad">${esc(err.message)}</div>`;
  }
  renderBom(r, parts);
  renderXoBuild(r);
  renderChecklist(r);
  renderParts(parts);
  renderSheets();
  renderOverview(r);
  setBuildTab(state.btab || 'bom');
}

function crossoverBuyList(r) {
  const merged = new Map();
  const put = (key, item, unit, qty) => {
    const entry = merged.get(key) || { item, unit, qty: 0 };
    entry.qty += qty;
    merged.set(key, entry);
  };

  Object.values(r.crossover_parts).forEach((branch) => {
    branch.parts.forEach((p) => {
      if (p.type === 'capacitor') {
        p.build.split('+')
          .map((v) => parseFloat(v))
          .filter((v) => !Number.isNaN(v))
          .forEach((v) => put(`C${v}`, `Capacitor ${v} µF – MKP film, ≥ 100 V`, 1.2 + 0.11 * v, 2));
      } else if (p.type === 'inductor') {
        put(`L${p.use_value}${p.spec}`, `Coil ${p.use_value} mH – ${p.spec}`, p.est_eur, 2);
      } else {
        put(`R${p.use_value}`, `Resistor ${p.use_value} Ω – 10 W`, p.est_eur, 2);
      }
    });
  });

  const order = { C: 0, L: 1, R: 2 };
  return [...merged.entries()]
    .sort((a, b) => order[a[0][0]] - order[b[0][0]] || parseFloat(a[0].slice(1)) - parseFloat(b[0].slice(1)))
    .map(([, v]) => v);
}

function renderBom(r, parts) {
  const d = r.design;
  const dr = r.drivers;
  const n = d.drivers.woofer.count || 1;
  const rows = [];
  const passive = d.crossover.mode === 'passive';
  const ways = dr.mid ? 3 : 2;
  const STAGE = {
    Drivers: '1. Buy first: drivers (measure them before you cut wood)',
    Cabinet: '2. Then: wood and cabinet parts',
    Electronics: '3. DSP and amplifiers',
    Crossover: passive ? '3. Last: crossover parts (after measuring in the finished cabinet)' : '4. Crossover parts',
  };
  const add = (cat, item, qty, unit, note = '', link = '') => rows.push({ cat, item, qty, unit, note, link });

  add('Drivers', `${dr.woofer.brand} ${dr.woofer.model} woofer`, 2 * n, dr.woofer.price_eur, dr.woofer.in_stock ? '' : 'out of stock', dr.woofer.shop?.url);
  if (dr.mid) add('Drivers', `${dr.mid.brand} ${dr.mid.model} midrange`, 2, dr.mid.price_eur, dr.mid.in_stock ? '' : 'out of stock', dr.mid.shop?.url);
  add('Drivers', `${dr.tweeter.brand} ${dr.tweeter.model} tweeter`, 2, dr.tweeter.price_eur, dr.tweeter.in_stock ? '' : 'out of stock', dr.tweeter.shop?.url);

  if (r.port?.shape === 'round') {
    add('Cabinet', `${r.port.tube_name || 'Port tube'} – cut ${2 * r.port.count}× ${fmt(r.port.length_mm, 0)} mm`, 1, 6, 'DIY store, 1 m length');
  }

  const m2 = parts
    .filter((p) => p.t >= 12 && !p.template && !/Port tube/.test(p.name))
    .reduce((sum, p) => sum + (p.w * p.h * p.qty) / 1e6, 0);
  add('Cabinet', `MDF 18 mm (and 12 mm) panels, ~${fmt(m2 * 1.25, 1)} m² incl. 25 % waste`, 1, Math.round(m2 * 1.25 * 14), 'cut list in ZIP');
  add('Cabinet', 'Acoustic damping (polyester wadding / felt), ~1 m² per speaker', 2, 12, 'estimate');
  add('Cabinet', `Terminals: ${passive ? '1 pair' : `${ways} pairs (one per way)`} per speaker`, 2, passive ? 8 : 5 * ways, 'estimate');
  add('Cabinet', 'Foam gasket tape, screws, wood glue, acrylic sealant', 1, 25, 'estimate');
  if (!passive) {
    const example = ways === 2 ? 'miniDSP 2x4 HD or Flex' : 'one miniDSP 2x4 HD per speaker';
    add('Electronics', `DSP with ${2 * ways} outputs (e.g. ${example}) + ${2 * ways} amplifier channels`, 1, null, 'not included in total');
  }
  crossoverBuyList(r).forEach((x) => add('Crossover', x.item, x.qty, x.unit, 'estimate'));
  if (passive) add('Crossover', 'Crossover board, wire 1.5 mm² + 0.75 mm², heat-shrink', 2, 6, 'estimate');

  const total = rows.reduce((sum, x) => sum + (x.unit || 0) * x.qty, 0);
  let lastCat = '';
  const bodyRows = rows.map((x) => {
    const catRow = x.cat !== lastCat ? `<tr><td colspan="5"><b>${STAGE[(lastCat = x.cat)]}</b></td></tr>` : '';
    const itemHtml = safeUrl(x.link) ? `<a href="${safeUrl(x.link)}" target="_blank" rel="noopener">${esc(x.item)}</a>` : esc(x.item);
    const eachTxt = x.unit == null ? '—' : `€${fmt(x.unit, 2)}`;
    const totTxt = x.unit == null ? '—' : `€${fmt(x.unit * x.qty, 2)}`;
    const noteCls = /out of stock/.test(x.note) ? 'warn' : '';
    const noteHtml = x.note ? `<span class="tag ${noteCls}">${esc(x.note)}</span>` : '';
    return `${catRow}<tr><td>${itemHtml}</td><td class="num">${x.qty}</td><td class="num">${eachTxt}</td><td class="num">${totTxt}</td><td>${noteHtml}</td></tr>`;
  }).join('');

  $('#b-bom').innerHTML = `
    <div class="alert ${r.confidence.level === 'measured' ? 'ok' : 'info'}">${esc(r.confidence.text)}</div>
    <div class="tablewrap">
      <table>
        <tr><th>Item</th><th class="num">Qty</th><th class="num">Each</th><th class="num">Total</th><th>Note</th></tr>
        ${bodyRows}
        <tr class="total"><td>Total (approx., both speakers)</td><td></td><td></td><td class="num">€${fmt(total, 0)}</td><td></td></tr>
      </table>
    </div>
    <p class="hint">Driver prices: SoundImports (NL, ships EU-wide), incl. VAT. Crossover parts are available from the same shop or Intertechnik/Mundorf/Jantzen dealers; HT pipe from any DIY store.</p>
    <div id="b-landed"></div>`;
  const quantities = {};
  [[dr.woofer, 2 * n], [dr.mid, 2], [dr.tweeter, 2]].forEach(([drv, qty]) => {
    if (drv) quantities[drv.id] = (quantities[drv.id] || 0) + qty;
  });
  renderLanded(quantities);
}

function renderXoBuild(r) {
  const x = r.design.crossover;
  const sol = r.soldering;
  const solderMsg = sol.required
    ? `<b>Soldering required</b>: ${sol.components_incl_parallel} components, about ${sol.solder_joints_est} solder joints per speaker.`
    : 'No soldering needed apart from wiring the drivers.';

  let html = `<h3>Complete wiring</h3><div class="schem">${wiringSVG(r)}</div>${WIRING_HELP}
    <div class="alert ${sol.required ? 'warn' : 'ok'}">${solderMsg}</div>`;

  if (x.mode === 'active') {
    html += dspSettings(r, 'Start with these, then measure with REW and a calibrated microphone and add EQ. The woofer high-pass protects the cone; the simulated curve does not include it.');
  }

  const partsList = Object.entries(r.crossover_parts).flatMap(([w, b]) => b.parts.map((p) => ({ w, p })));
  if (partsList.length) {
    const partRows = partsList.map(({ w, p }) => {
      const detailsHtml = (p.details || []).map((t) => `<div class="spec">• ${esc(t)}</div>`).join('');
      return `<tr>
        <td style="color:${COL[w]};font-weight:600">${w}</td>
        <td><b>${p.ref}</b></td>
        <td>${p.type}</td>
        <td>${esc(p.position)}</td>
        <td class="num">${fmt(p.value, 2)} ${p.unit}</td>
        <td><b>${esc(p.build)}</b>${detailsHtml}</td>
      </tr>`;
    }).join('');

    const notes = Object.entries(r.crossover_parts).map(([w, b]) => {
      if (b.purpose) return `${w}: ${esc(b.purpose)}`;
      if (b.R_design_ohm) return `${w} filter designed for ${b.R_design_ohm} Ω`;
      return '';
    }).filter(Boolean).join(' · ');

    html += `<h3>Where each part goes</h3>
      <div class="tablewrap"><table><tr><th>Branch</th><th>Ref</th><th>Part</th><th>Position (see diagram)</th><th class="num">Calculated</th><th>Use</th></tr>${partRows}</table></div>
      <p class="hint">${notes}.</p>`;
  }

  if (x.mode === 'passive') {
    html += `
      <div class="xo-board-studio mt" id="xo-board-studio">
        <div class="card-head">
          <div>
            <h3 style="margin:0">Physical Crossover PCB &amp; Plywood Board</h3>
            <span class="muted" style="font-size:11.5px">Auto-sized to fit inside the cabinet back wall — 1 unified board or 1 board per driver</span>
          </div>
          <div class="seg" id="xob-split-seg">
            <button type="button" class="choice on" data-xob-split="single"><b>1 Board</b></button>
            <button type="button" class="choice" data-xob-split="per_driver"><b>Per Driver</b></button>
          </div>
        </div>
        <div id="xob-content" class="mt-s"><p class="hint">Generating crossover PCB &amp; plywood layouts…</p></div>
      </div>`;
    html += '<div class="row-btns mt"><button id="b-spice">Verify passive network with ngspice</button></div><div id="b-spice-out"></div>';
  }
  if (sol.required) {
    html += `<h3>How to build it</h3><ol>${sol.steps.map((s) => `<li>${esc(s)}</li>`).join('')}</ol><p class="hint">Tools: ${sol.tools.map(esc).join(', ')}.</p>`;
  }

  $('#b-xo').innerHTML = html;
  if (x.mode === 'passive') renderXoBoardStudio();
  if ($('#b-dsp')) $('#b-dsp').onclick = () => exportFile('dsp');
  const spiceBtn = $('#b-spice');
  if (spiceBtn) {
    spiceBtn.onclick = async () => {
      spiceBtn.disabled = true;
      spiceBtn.textContent = 'Running ngspice…';
      try {
        const q = await api('/api/spice', state.design);
        if (!q.available) {
          $('#b-spice-out').innerHTML = `<div class="alert warn">${esc(q.reason)}</div>`;
        } else {
          const branchDevs = Object.entries(q.branches)
            .map(([w, b]) => `${w} ±${fmt(b.bom_dev_db ?? 0, 2)} dB (${b.load_model || 'RLC'})`)
            .join(' · ');
          const tip = (q.bom_dev_db ?? 0) > 0.5
            ? '<div class="muted" style="font-size:11.5px;margin-top:3px">Caused by standard E12 inductor/cap rounding (not PCB layout) — unwind a few coil turns with an LCR meter if you want &lt; 0.3 dB match.</div>'
            : '';
          $('#b-spice-out').innerHTML = `
            <div class="alert ${(q.bom_dev_db ?? 0) < 0.6 ? 'ok' : 'warn'}">
              <b>ngspice AC check (buyable E12/E24 BOM parts):</b> max passband shift <b>±${fmt(q.bom_dev_db ?? 0, 2)} dB</b> (${branchDevs}).${tip}
            </div>
            <button id="b-spice-dl">Download SPICE netlist (.cir, E12/E24 BOM + vented/sealed load)</button>`;
          const dl = $('#b-spice-dl');
          if (dl) dl.onclick = () => download(new Blob([q.netlist], { type: 'text/plain' }), 'crossover.cir');
        }
      } catch (err) {
        $('#b-spice-out').innerHTML = `<div class="alert bad">${esc(err.message)}</div>`;
      } finally {
        spiceBtn.disabled = false;
        spiceBtn.textContent = 'Verify passive network with ngspice';
      }
    };
  }
}

async function renderXoBoardStudio(splitMode = 'auto') {
  const host = $('#xob-content');
  if (!host) return;
  try {
    const b = await api(`/api/xo/board?split=${encodeURIComponent(splitMode)}`, state.design);
    if (!b.available) {
      host.innerHTML = `<p class="hint">${esc(b.reason || 'Unavailable')}</p>`;
      return;
    }
    const actualSplit = b.split_mode || 'single';
    $$('#xob-split-seg button').forEach((btn) => {
      btn.disabled = false;
      btn.classList.toggle('on', btn.dataset.xobSplit === actualSplit);
      btn.onclick = () => renderXoBoardStudio(btn.dataset.xobSplit);
    });

    const st = b.stats;
    const p3d = b.placement_3d;
    const cuTag = `<span class="tag ${st.copper_ok ? 'ok' : 'warn'}">Copper: 2 oz · ${st.bass_trace_mm}/${st.mid_trace_mm} mm (${st.bass_amp_2oz} A @ ΔT 10°C · ${st.dcr_per_100mm_mohm} mΩ/10cm)</span>`;
    const drillTag = `<span class="tag ok">Drills: ${st.pth_count} PTH (Ø0.8 via / 1.8 lead / 2.2 term) · ${st.npth_count} NPTH (Ø4.2 M4 / 4.5 tie)</span>`;
    const volTag = st.volume_pcb_L != null
      ? `<span class="tag ok">Volume: ${fmt(st.volume_pcb_L, 2)} L PCB (${fmt(st.volume_ply_L, 2)} L 9 mm ply) · max Z-stack ${fmt(st.max_stack_z_mm || st.stack_z_mm, 0)} mm</span>`
      : '';
    const wallLbl = st.mount_wall || 'back wall';
    const fitTag = st.fits_back
      ? `<span class="tag ok">${b.boards.length === 1 ? `3D verified: fits on ${wallLbl} (0 collisions)` : `3D verified: ${b.boards.length} per-driver boards fit (0 collisions)`}</span>`
      : `<span class="tag warn">${esc((st.collisions && st.collisions[0]) || 'Board collides or exceeds cabinet walls — switch to Per Driver')}</span>`;
    const dampBanner = p3d?.damping_note
      ? `<p class="hint" style="margin:6px 0 8px"><b>Best placement:</b> ${b.boards.map((bd) => `${esc(bd.name)} on ${esc(bd.stats.mount_wall)} (Z ${fmt(bd.stats.stack_z_mm, 0)} mm${bd.stats.port_clearance_mm != null ? `, ${fmt(bd.stats.port_clearance_mm, 0)} mm clear of port` : ''}, ${fmt(bd.stats.magnet_dist_mm, 0)} mm from woofer magnet)`).join(' · ')}. ${esc(p3d.damping_note)}</p>`
      : '';

    const pcbTag = st.pcb_ok
      ? '<span class="tag ok">Copper check: no shorts, all nets connected</span>'
      : '<span class="tag warn">PCB cannot be routed safely: use the plywood board or another split</span>';

    const boardRows = b.boards.map((bd, idx) => {
      const pcbOff = (b.boards.length > 1 ? st.pcb_ok : !bd.copper_problems.length) ? '' : ' disabled';
      const qs = `split=${encodeURIComponent(actualSplit)}&board_idx=${idx}`;
      const allQs = `split=${encodeURIComponent(actualSplit)}`;
      const gerberLabel = b.boards.length > 1 ? `Gerber ZIP (${esc(bd.name.split(' ')[0])})` : 'Gerber + Drill ZIP';
      const titlePfx = b.boards.length > 1 ? `${esc(bd.name)} · ` : '';
      return `
        <div class="xob-grid${idx > 0 ? ' mt-s' : ''}">
          <div class="xob-card">
            <div class="xob-head">
              <div><b>${titlePfx}Universal PCB · ${fmt(bd.board_w, 0)} × ${fmt(bd.board_h, 0)} mm</b><div class="muted">2 oz Cu · Z ${fmt(bd.stats.stack_z_mm, 0)} mm · ${esc(bd.stats.mount_wall)} · ~€${fmt(bd.stats.est_pcb_eur, 0)} / 5 pcs</div></div>
              <div class="row-btns" style="margin:0">
                <button type="button" class="mini primary"${pcbOff} data-xob-dl="xo_gerber_zip" data-xob-qs="${b.boards.length > 1 ? allQs : qs}">${b.boards.length > 1 && idx === 0 ? 'All Gerbers ZIP' : gerberLabel}</button>
                <button type="button" class="mini"${pcbOff} data-xob-dl="xo_kicad_pcb" data-xob-qs="${qs}">KiCad .kicad_pcb</button>
              </div>
            </div>
            <div class="xob-svg">${bd.pcb_svg}</div>
          </div>
          <div class="xob-card">
            <div class="xob-head">
              <div><b>${titlePfx}1:1 Plywood / MDF · ${fmt(bd.board_w, 0)} × ${fmt(bd.board_h, 0)} mm</b><div class="muted">Point-to-point wiring · €0 fab · ${fmt(bd.stats.volume_ply_L, 2)} L displaced</div></div>
              <div class="row-btns" style="margin:0">
                <button type="button" class="mini" data-xob-dl="xo_board_svg" data-xob-qs="${qs}">1:1 SVG</button>
                <button type="button" class="mini" data-xob-dl="xo_board_dxf" data-xob-qs="${b.boards.length > 1 && idx === 0 ? allQs : qs}">${b.boards.length > 1 && idx === 0 ? 'All CNC DXF' : 'CNC DXF'}</button>
              </div>
            </div>
            <div class="xob-svg">${bd.plywood_svg}</div>
          </div>
        </div>`;
    }).join('');

    host.innerHTML = `<div class="xob-checks">${fitTag}${volTag}${cuTag}${pcbTag}${drillTag}</div>${dampBanner}${boardRows}`;
    $$('#xob-content [data-xob-dl]').forEach((btn) => {
      btn.onclick = () => exportFile(btn.dataset.xobDl, null, btn.dataset.xobQs || '');
    });
  } catch (err) {
    host.innerHTML = `<div class="alert bad">${esc(err.message)}</div>`;
  }
}

function renderChecklist(r) {
  const fit = r.geometry.mode === 'fit';
  const passive = r.design.crossover.mode === 'passive';
  const port = r.port;
  const ticks = store.get('checks', {});

  let backStep = 'Fit the new 18 mm back panel';
  if (r.geometry.back_mode === 'replace_inside') backStep = 'Glue + screw the new 18 mm back panel inside against the old back; seal its edge';
  else if (r.geometry.back_mode === 'solid') backStep = 'Seal the existing back airtight';

  let portStep = null;
  if (port?.location === 'bottom') portStep = 'Drill the bottom at the template position and glue the port tube vertically';
  else if (port) portStep = 'Glue the port tube into the baffle hole';

  const phases = [
    ['Order', [
      'Order the drivers first (check stock badges)',
      passive ? null : `Get the DSP and ${2 * r.dsp.length} amplifier channels`,
      passive ? 'Do not order crossover parts yet: their values can change after you measure' : null,
    ].filter(Boolean)],
    ['Verify', [
      'When drivers arrive: measure flange Ø, cut-out and depth with a caliper and update the driver if needed',
      'Check that all drivers are the same model/impedance as designed',
      `Now buy 18 mm MDF (and 12 mm for the mid chamber), glue, screws, gasket tape, damping${port?.shape === 'round' ? `, ${port.tube_name}` : ''}`,
    ]],
    ['Cabinet', fit
      ? ['Remove doors/fronts and hinges; fill holes airtight', 'Seal all inside corners with acrylic sealant', backStep, 'Glue in the baffle-to-back braces where they do not hit drivers']
      : ['Cut panels from the cut list', 'Glue the box (sides, top, bottom, back) and seal inside joints']],
    ['Baffle', [
      'CNC/rout the baffles from the DXF (left and right are mirrored)',
      'Rout the 45° chamfer behind woofer and mid cut-outs',
      'Round over front edges ≥ 10 mm (unless flush with furniture)',
      'Dry-fit every driver in its rebate',
    ]],
    ['Inside', [
      r.chamber ? 'Build and glue the mid chamber behind the mid; fill it loosely with wadding' : null,
      portStep,
      `Line the walls with damping${port ? ' – keep the port mouth free' : ''}`,
      passive ? null : 'Solder the tweeter protection capacitor; run one cable pair per way to the terminals',
    ].filter(Boolean)],
    ...(passive ? [['Measure, then finish the crossover', [
      'Mount the drivers with one cable pair each, no crossover yet, and close the cabinet',
      'Measure response (FRD) and impedance (ZMA) of every driver in the cabinet; steps are in the driver window',
      'Upload the files: the crossover is tuned again with your real drivers',
      'Order the crossover parts from the updated shopping list',
      `Solder the crossovers (step-by-step above) and mount on ${(r.crossover_placement?.walls?.length ? r.crossover_placement.walls.join(' / ') + ' wall' : 'the back panel')} (cut out damping behind board; keep wadding ≥ 25 mm from 10 W resistors)`,
    ]]] : []),
    ['Close & test', [
      'Wire drivers observing the polarity shown',
      'Mount the baffle on the foam gasket, screws every ~100 mm',
      'Play a sine sweep: listen for buzzes, air leaks or port noise',
      'Measure with REW + mic and fine-tune levels/EQ',
    ]],
  ];

  $('#b-steps').innerHTML = phases.map(([phase, items]) => {
    const listItems = items.map((t) => (
      `<li class="${ticks[t] ? 'done' : ''}"><input type="checkbox" data-check="${esc(t)}" ${ticks[t] ? 'checked' : ''}><span>${esc(t)}</span></li>`
    )).join('');
    return `<h4>${phase}</h4><ul class="checklist">${listItems}</ul>`;
  }).join('');

  $$('[data-check]').forEach((cb) => {
    cb.onchange = () => {
      const saved = store.get('checks', {});
      saved[cb.dataset.check] = cb.checked;
      store.set('checks', saved);
      cb.parentElement.classList.toggle('done', cb.checked);
    };
  });
}

function renderParts(parts) {
  const legend = '<div class="vlegend" style="width:100%"><span><i style="background:var(--bad)"></i>cut through</span><span><i style="background:var(--w)"></i>flush rebate</span><span><i style="background:var(--m)"></i>pilot hole</span><span><i style="background:var(--p)"></i>rear chamfer</span></div>';

  const partCards = parts.map((p) => {
    const ops = p.features.filter((f) => !['center', 'drill'].includes(f.op));
    const flat = p.t > 0;
    const opsRows = ops.map((f) => {
      const sizeStr = f.op === 'rect' ? `${fmt(f.w, 0)}×${fmt(f.h, 0)}` : fmt(f.d);
      return `<tr><td>${f.op.replace('_', ' ')}</td><td class="num">${fmt(f.x)}</td><td class="num">${fmt(f.y)}</td><td class="num">${sizeStr}</td><td class="num">${f.depth ?? ''}</td><td>${esc(f.label)}</td></tr>`;
    }).join('');
    const tbl = ops.length
      ? `<div class="tablewrap"><table><tr><th>Operation</th><th class="num">X</th><th class="num">Y</th><th class="num">Ø / size</th><th class="num">Depth</th><th>Note</th></tr>${opsRows}</table></div>`
      : '';
    const dlBtns = flat
      ? `<div class="row-btns"><button data-part="${esc(p.name)}" data-f="dxf">DXF</button><button data-part="${esc(p.name)}" data-f="svg">SVG 1:1</button></div>`
      : '';

    return `
      <div class="part">
        <div class="cap"><b>${esc(p.name)}</b><span>${p.qty}× ${fmt(p.w)} × ${fmt(p.h)} × ${p.t} mm · ${esc(p.material)}</span></div>
        ${flat ? partSVG(p) : ''}
        ${tbl}
        <p class="hint">${esc(p.notes || '')} ${ops.length ? 'X/Y from the bottom-left corner, seen from the front.' : ''}</p>
        ${dlBtns}
      </div>`;
  }).join('');

  $('#b-parts').innerHTML = legend + partCards;
  $$('#b-parts [data-part]').forEach((btn) => { btn.onclick = () => exportFile(btn.dataset.f, btn.dataset.part); });
}

function renderOverview(r) {
  const m = r.metrics;
  const d = r.drivers;
  const x = r.design.crossover;
  const g = r.geometry;
  const p = r.port;
  const wooferCount = r.design.drivers.woofer.count > 1 ? `${r.design.drivers.woofer.count}× ` : '';

  let dampingDesc = '—';
  if (r.damping) {
    const fillNote = r.damping.fill_pct ? `, ${r.damping.fill_pct} % loose fill` : '';
    const midNote = r.damping.mid_chamber ? `; mid chamber: ${esc(r.damping.mid_chamber)}` : '';
    dampingDesc = `${r.damping.lining_mm} mm on ${r.damping.walls.join(', ')}${fillNote}; ${esc(r.damping.material)}${midNote}`;
  }

  let solderDesc = 'none';
  if (r.soldering.required) {
    solderDesc = x.mode === 'active' ? '1 protection capacitor' : `~${r.soldering.solder_joints_est} joints per speaker`;
  }

  $('#ov').innerHTML = `<div class="ov-grid">
    <div class="card"><h2>The speakers</h2><div class="view">${uniq(isoSVG(r, 420))}</div><div class="vlegend"><span><i style="background:${COL.woofer}"></i>woofer</span><span><i style="background:${COL.mid}"></i>mid</span><span><i style="background:${COL.tweeter}"></i>tweeter</span><span><i style="background:${COL.port}"></i>port</span>${r.damping?.lining_mm ? '<span><i style="background:var(--cad-wool-stroke)"></i>damping</span>' : ''}${r.crossover_placement?.boards?.length ? `<span><i style="background:${COL.xo}"></i>crossover board</span>${r.crossover_placement.all_ok ? '' : '<span><i style="background:var(--bad)"></i>collision</span>'}` : ''}</div></div>
    <div class="card"><h2>Drivers</h2>${kv([
      ['Woofer', `${wooferCount}${esc(d.woofer.brand)} ${esc(d.woofer.model)}`],
      ['Midrange', d.mid ? `${esc(d.mid.brand)} ${esc(d.mid.model)}` : '— (2-way)'],
      ['Tweeter', `${esc(d.tweeter.brand)} ${esc(d.tweeter.model)}`],
      ['Drivers per pair', eur(m.price_drivers_pair_eur)],
    ])}</div>
    <div class="card"><h2>Cabinet</h2>${kv([
      ['Type', g.mode === 'fit' ? 'built into an existing space' : 'free-standing cabinet'],
      ['Baffle', `${fmt(g.baffle_w, 0)} × ${fmt(g.baffle_h, 0)} × ${g.baffle_t} mm`],
      ['Inside', `${fmt(g.int_w, 0)} × ${fmt(g.int_h, 0)} × ${fmt(g.int_d, 0)} mm`],
      ['Net volume', `${fmt(m.net_volume_L)} L`],
      ['Box', m.fb_hz ? `vented, fb ${fmt(m.fb_hz)} Hz` : `sealed, Qtc ${fmt(m.qtc, 2)}`],
      ['Port', p ? `${p.count}× ${esc(p.tube_name || '')} Ø${fmt(p.d_mm, 0)} × ${fmt(p.length_mm, 0)} mm (${p.location})` : '—'],
      ['Damping', dampingDesc],
    ])}</div>
    <div class="card"><h2>Performance</h2>${kv([
      ['Bass −3 / −10 dB', `${fmt(m.woofer_f3_hz, 0)} / ${fmt(m.woofer_f10_hz, 0)} Hz`],
      ['Response', `±${fmt(m.deviation_db)} dB (150 Hz–10 kHz)`],
      ['Sensitivity', `${fmt(m.sensitivity_db_2v83_1m)} dB 2.83 V/1 m`],
      ['Max SPL 40 / 100 Hz', `${fmt(m.max_spl_40hz, 0)} / ${fmt(m.max_spl_100hz, 0)} dB`],
      ['Min impedance', m.z_min_ohm ? `${fmt(m.z_min_ohm, 1)} Ω` : 'per amp channel'],
    ])}<div id="ov-chart" class="chart small"></div></div>
    <div class="card"><h2>Crossover</h2>${kv([
      ['Type', x.mode === 'active' ? 'active DSP' : 'passive'],
      ['Filters', `${x.kind} at ${x.f_wm ? `${fmt(x.f_wm, 0)} / ` : ''}${fmt(x.f_mt, 0)} Hz`],
      ['Soldering', solderDesc],
      ['Crossover parts', `≈ ${eur(2 * m.crossover_parts_eur_each)} per pair`],
    ])}</div>
    <div class="card"><h2>Where the volume goes</h2>${volumeTable(r)}</div>
    <div class="card"><h2>Verification with independent engines</h2>
      <p class="hint">Check crossover circuits with ngspice and 3D diffraction with bempp-cl.</p>
      <div class="row-btns">
        ${x.mode === 'passive' ? '<button id="ov-spice">Crossover vs ngspice</button>' : ''}
        <button id="ov-bem">${r.bem?.used ? '3D BEM verified (run again)' : 'Baffle with BEM (2–4 min)'}</button>
      </div>
      <div id="ov-verify"></div>
    </div>
    <div class="card"><h2>Status</h2>${r.warnings.length ? r.warnings.map((w) => `<div class="alert warn">${esc(w)}</div>`).join('') : '<div class="alert ok">No problems found</div>'}</div>
  </div>`;

  const spiceBtn = $('#ov-spice');
  if (spiceBtn) {
    spiceBtn.onclick = async () => {
      try {
        const q = await api('/api/spice', state.design);
        $('#ov-verify').innerHTML += q.available
          ? `<div class="alert ${q.max_dev_db < 0.1 ? 'ok' : 'warn'}">ngspice AC analysis vs internal crossover solver: max difference <b>${fmt(q.max_dev_db, 3)} dB</b>.</div>`
          : `<div class="alert warn">${esc(q.reason)}</div>`;
      } catch (err) {
        $('#ov-verify').innerHTML += `<div class="alert bad">${esc(err.message)}</div>`;
      }
    };
  }

  $('#ov-bem').onclick = () => {
    actions.showStep('design');
    actions.runBem();
  };

  Plotly.react(
    'ov-chart',
    [{ x: r.curves.f, y: r.curves.sum_smoothed, mode: 'lines', line: { color: COL.sum, width: 2.4 }, name: 'response' }],
    { ...plotBase('dB'), showlegend: false, xaxis: logX([Math.log10(15), Math.log10(20000)]) },
    { responsive: true, displaylogo: false },
  );
}

export async function renderSubBuild(r) {
  let parts = [];
  try {
    parts = await api('/api/export/parts', state.design);
  } catch (err) {
    $('#b-parts').innerHTML = `<div class="alert bad">${esc(err.message)}</div>`;
  }

  const m = r.metrics;
  const d = r.design;
  const w = r.drivers.woofer;
  const n = d.drivers.woofer.count || 1;
  const p = r.port;
  const zPar = w.Z_nom / n;
  const zSer = w.Z_nom * n;
  const m2 = parts
    .filter((q) => q.t >= 12 && !q.template && !/Port tube/.test(q.name))
    .reduce((sum, q) => sum + (q.w * q.h * q.qty) / 1e6, 0);

  const rows = [
    [`${w.brand} ${w.model}`, n, w.price_eur, w.in_stock ? '' : 'out of stock'],
    [`Plate amplifier or DSP amp, ≥ ${fmt(m.amp_w, 0)} W into ${fmt(n > 1 ? zPar : w.Z_nom, 1)} Ω, with low-pass + subsonic`, 1, Math.max(120, 0.8 * m.amp_w), 'estimate'],
    p?.shape === 'round' ? [`${p.tube_name || 'Port tube'} – cut ${p.count}× ${fmt(p.length_mm, 0)} mm`, 1, 6, 'DIY store'] : null,
    [`MDF ${d.cabinet.wall_t} mm, ~${fmt(m2 * 1.25, 1)} m² incl. 25 % waste`, 1, Math.round(m2 * 1.25 * 14), 'cut list in ZIP'],
    ['Damping: polyester wadding / felt', 1, 15, 'estimate'],
    ['Gasket tape, screws, glue, sealant', 1, 15, 'estimate'],
  ].filter(Boolean);

  const total = rows.reduce((sum, x) => sum + x[1] * x[2], 0);
  const bomRows = rows.map((x) => (
    `<tr><td>${esc(x[0])}</td><td class="num">${x[1]}</td><td class="num">${eur(x[2])}</td><td class="num">${eur(x[1] * x[2])}</td><td>${x[3] ? `<span class="tag">${esc(x[3])}</span>` : ''}</td></tr>`
  )).join('');

  $('#b-bom').innerHTML = `
    <div class="tablewrap">
      <table>
        <tr><th>Item</th><th class="num">Qty</th><th class="num">Each</th><th class="num">Total</th><th>Note</th></tr>
        ${bomRows}
        <tr class="total"><td>Total</td><td></td><td></td><td class="num">${eur(total)}</td><td></td></tr>
      </table>
    </div>
    <div id="b-landed"></div>`;
  renderLanded({ [w.id]: n });

  const subsonicText = m.subsonic_hz
    ? `${fmt(m.subsonic_hz, 0)} Hz, ${m.box_type === 'vented' ? '24 dB/oct (protects the cone below the port tuning)' : '12 dB/oct'}`
    : 'off';
  const portLimitTxt = m.port_power_w ? ` · port limit ${m.port_power_w} W` : '';
  const multiWiring = n > 1
    ? `<h3 class="mt">Wiring ${n} drivers</h3><p>Parallel: ${fmt(zPar, 1)} Ω (check the amp is stable at this load) · series: ${fmt(zSer, 1)} Ω (less power from most amps). Keep every driver in phase: + to +.</p>`
    : '';

  $('#b-xo').innerHTML = `
    <h3>Amplifier / DSP settings</h3>
    <div class="kv">
      <span>Low-pass</span><span>${fmt(m.lp_hz, 0)} Hz, ${esc(d.sub.lp_kind)}</span>
      <span>Subsonic high-pass</span><span>${subsonicText}</span>
      <span>Power</span><span>up to ${fmt(m.amp_w, 0)} W (rated ${m.rated_power_w} W · Xmax at ${m.xmax_power_w} W${portLimitTxt})</span>
      <span>Phase</span><span>start at 0°; at your seat, flip/adjust until the bass around ${fmt(m.lp_hz, 0)} Hz is loudest</span>
    </div>
    ${multiWiring}
    ${dspSettings(r, 'A plate amplifier has its own knobs: set them to the same values.')}
    <h3 class="mt">Placement</h3>
    <p class="hint">Corners give the most bass but also the strongest room modes. Try the "sub crawl": put the sub at your seat, play bass, and crawl along the walls – where it sounds most even is the spot.</p>`;
  $('#b-dsp').onclick = () => exportFile('dsp');

  let portStep = 'No port: make sure the box is fully airtight';
  if (p) {
    const loc = p.location === 'rear' ? 'Fit the port in the back panel' : 'Fit the port';
    portStep = `${loc} – ${p.shape === 'slot' ? 'slot' : 'tube'} ${fmt(p.length_mm, 0)} mm, keep its inner opening clear`;
  }
  const subSteps = [
    'Order the driver(s) and plate amplifier; check stock',
    'When the driver arrives, measure its frame, cut-out and depth and correct them if needed',
    'Cut the panels from the cut list; CNC/rout the baffle from the DXF (45° chamfer behind the cut-out)',
    'Glue the box; add the brace(s); seal every inside joint',
    portStep,
    `Damping: ${r.damping?.lining_mm || 25} mm lining on the walls${r.damping?.fill_pct ? `, plus ${r.damping.fill_pct} % loose fill` : ''}`,
    'Mount the amplifier plate (cut-out in the back panel), wire + to +, mount the driver on gasket tape',
    'Set the amplifier as above; measure at your seat and adjust phase / low-pass',
  ];
  $('#b-steps').innerHTML = `<ol>${subSteps.map((t) => `<li>${esc(t)}</li>`).join('')}</ol>`;

  renderParts(parts);
  renderSheets();
  renderSubOverview(r);
  setBuildTab(state.btab || 'bom');
}

function renderSubOverview(r) {
  const m = r.metrics;
  const g = r.geometry;
  const p = r.port;
  const w = r.drivers.woofer;
  const portDesc = p
    ? `${p.shape === 'slot' ? `slot ${fmt(p.slot_w_mm, 0)} × ${fmt(p.slot_h_mm, 0)}` : `${p.count}× Ø${fmt(p.d_mm, 0)}`} × ${fmt(p.length_mm, 0)} mm, ${p.location}`
    : '—';
  const dampDesc = r.damping
    ? `${r.damping.lining_mm} mm lining${r.damping.fill_pct ? `, ${r.damping.fill_pct} % fill` : ''}`
    : '—';

  $('#ov').innerHTML = `<div class="ov-grid">
    <div class="card"><h2>The subwoofer</h2><div class="view">${uniq(isoSVG(r, 420))}</div></div>
    <div class="card"><h2>Specs</h2>${kv([
      ['Driver', `${r.design.drivers.woofer.count || 1}× ${esc(w.brand)} ${esc(w.model)}`],
      ['Box', `${m.box_type}, ${fmt(m.net_volume_L, 1)} L net${m.fb_hz ? `, tuned to ${fmt(m.fb_hz, 1)} Hz` : ''}`],
      ['Outer size', `${fmt(g.outer_w, 0)} × ${fmt(g.outer_h, 0)} × ${fmt(g.outer_d, 0)} mm`],
      ['Port', portDesc],
      ['Bass −3 / −10 dB', `${fmt(m.woofer_f3_hz, 0)} / ${fmt(m.woofer_f10_hz, 0)} Hz`],
      ['Output @ 40 Hz', `${fmt(m.out_at_amp_40hz, 0)} dB at ${fmt(m.amp_w, 0)} W`],
      ['Filters', `low-pass ${fmt(m.lp_hz, 0)} Hz${m.subsonic_hz ? ` · subsonic ${fmt(m.subsonic_hz, 0)} Hz` : ''}`],
      ['Damping', dampDesc],
    ])}</div>
    <div class="card"><h2>Where the volume goes</h2>${volumeTable(r)}</div>
    <div class="card"><h2>Status</h2>${r.warnings.length ? r.warnings.map((x) => `<div class="alert warn">${esc(x)}</div>`).join('') : '<div class="alert ok">No problems found</div>'}</div>
  </div>`;
}
