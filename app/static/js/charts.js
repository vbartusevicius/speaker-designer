/* Plotly chart rendering (Dual-Scope, live Dark/Light theming, Solo/Mute, A/B ghost, draggable tuning handles). */
import { $, COL, actions, api, esc, fmt, state, themeTokens } from './state.js';

export function logX(range = [1, Math.log10(20000)], compact = false) {
  const T = themeTokens();
  return {
    type: 'log',
    title: compact ? undefined : { text: 'Frequency (Hz)', standoff: 4, font: { color: T.ink3, size: 10 } },
    range,
    tickvals: [10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000],
    ticktext: ['10', '20', '50', '100', '200', '500', '1k', '2k', '5k', '10k', '20k'],
    tickfont: { color: T.ink3, size: 10 },
    gridcolor: T.plotGrid,
    zerolinecolor: T.plotZero,
  };
}

export const LOGX = {
  type: 'log',
  title: { text: 'Frequency (Hz)', standoff: 6 },
  range: [1, Math.log10(20000)],
  tickvals: [10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000],
  ticktext: ['10', '20', '50', '100', '200', '500', '1k', '2k', '5k', '10k', '20k'],
};

export function plotBase(yTitle, compact = false) {
  const T = themeTokens();
  return {
    margin: compact
      ? { l: 44, r: 16, t: 24, b: 32 }
      : { l: 46, r: 16, t: 24, b: 48 },
    xaxis: logX(undefined, compact),
    yaxis: {
      title: { text: yTitle, font: { color: T.ink2, size: 10.5 }, standoff: 4 },
      tickfont: { color: T.ink3, size: 10 },
      gridcolor: T.plotGrid,
      zerolinecolor: T.plotZero,
    },
    legend: compact
      ? { orientation: 'h', y: 1.0, yanchor: 'top', x: 1, xanchor: 'right', bgcolor: 'rgba(0,0,0,0)', font: { size: 9.5, color: T.ink2 } }
      : { orientation: 'h', y: -0.15, yanchor: 'top', x: 0, font: { size: 10, color: T.ink2 } },
    hovermode: 'x unified',
    hoverlabel: {
      bgcolor: T.surface,
      bordercolor: T.ink3,
      font: { size: 11, color: T.ink },
    },
    font: { size: 10.5, color: T.ink },
    paper_bgcolor: 'rgba(0,0,0,0)',
    plot_bgcolor: 'rgba(0,0,0,0)',
  };
}

const vline = (x, label, color, showAnn = true) => {
  const T = themeTokens();
  const c = color || T.ink3;
  return {
    x,
    shape: { type: 'line', x0: x, x1: x, yref: 'paper', y0: 0, y1: 1, line: { color: c, dash: 'dot', width: 1.1 } },
    ann: showAnn
      ? { x: Math.log10(x), yref: 'paper', y: 1, text: label, showarrow: false, font: { size: 9.5, color: c }, yanchor: 'bottom' }
      : null,
  };
};

function placeMarks(marks) {
  const T = themeTokens();
  const sorted = [...marks].sort((a, b) => a.x - b.x);
  let lastLx = -99;
  let row = 0;
  return sorted.map((m) => {
    if (!m.ann) return m;
    const lx = Math.log10(m.x);
    row = (lx - lastLx < 0.14) ? (row + 1) % 2 : 0;
    lastLx = lx;
    const ann = row === 0
      ? m.ann
      : { ...m.ann, y: 0.94, yanchor: 'top', bgcolor: T.plotAnnBg };
    return { ...m, ann };
  });
}

const EXPLAIN = {
  spl: ['How to read it', 'The primary line is what you hear on the tweeter axis at your listening distance; the emerald band is the target to aim for (flat ±2 dB with an ideal bass roll-off for this box). Drag the amber crossover handles or purple fb handle directly on the plot to tune live.',
    'p_total(f) = Σ p_driver(f) · H_xo(f) · D_baffle(f) · e^(−jk·Δpath)'],
  box: ['How to read it', 'The woofer alone in its box in half-space. Look at F3 and whether there is a hump (>1 dB means boomy). Vented boxes fall at 24 dB/oct below fb, sealed at 12 dB/oct.',
    'Sealed: Qtc = Qts·√(1+Vas/Vb)\nVented: fb = c/2π · √(Sp / (Vb·Leff))'],
  imp: ['How to read it', 'The electrical load seen by the amplifier – keep minimum impedance above ~3.2 Ω for 4 Ω-stable amps.', 'Z_in = Re + K·(jω)^0.7 + Bl² / (Z_mech + Sd²·Z_box)'],
  exc: ['How to read it', 'Cone excursion at your loud-listening power. Stay under the dotted Xmax line in the passband. Scrub Test Power above to find the exact wattage limit.', 'x = |v / jω| · √2'],
  port: ['How to read it', 'Peak air speed in the port. Under 17 m/s (25 m/s flared) it stays quiet. Click the Port on the baffle to swap round/flared/rectangular slot or pick an exact diameter (e.g. 110 mm).', 'v_port = |U_port| / Sp · √2'],
  maxspl: ['How to read it', 'Loudest the woofer can play at 1 m before hitting Xmax (blue), rated power (amber), or port noise (purple).', 'SPL_max = SPL(V) + 20·log10(V_max/V)'],
  gd: ['How to read it', 'Delay of each frequency relative to treble; up to ~1.5 cycles is generally inaudible.', 'τ(f) = −dφ/dω'],
  diff: ['How to read it', 'Baffle-edge effect relative to an infinite wall (6 dB baffle step at low frequency plus edge ripples).', 'f_step ≈ 115 / baffle width [m]'],
  offaxis: ['How to read it', 'Most of what you hear in a room has bounced off walls first. “Listening window” is the average of the seats around the main one, “early reflections” comes off floor, ceiling and walls, “sound power” is everything. Good speakers have smooth lines that fall gently together; a bump or a step near a crossover means the drivers do not blend to the sides. Calculated with a fast box model: read the shape, not single dB, especially behind the speaker.',
    'in-room ≈ 12 % window + 44 % early reflections + 44 % sound power (energy)'],
};

/* Curves that take extra time: fetched when first shown, kept as long as their simulation result lives. */
const extraCurves = new WeakMap();

function fetchCurves(r, url) {
  if (!extraCurves.has(r)) extraCurves.set(r, {});
  const kept = extraCurves.get(r);
  if (!(url in kept)) {
    kept[url] = null;
    api(url, r.design)
      .then((data) => { kept[url] = data; }, (err) => { kept[url] = { error: err.message }; })
      .then(() => { if (state.result === r) renderChart(); });
  }
  return kept[url];
}

function spreadTraces(r) {
  if (!state.showSpread) return [];
  const s = fetchCurves(r, '/api/confidence');
  if (!s || s.error) return [];
  const band = { x: s.f, mode: 'lines', line: { width: 0 }, hoverinfo: 'skip' };
  return [
    { ...band, y: s.high, showlegend: false },
    { ...band, y: s.low, fill: 'tonexty', fillcolor: 'rgba(242,190,76,0.30)', name: `9 of 10 builds (F3 ${fmt(s.f3_hz[0])}–${fmt(s.f3_hz[1])} Hz)` },
  ];
}

function targetTraces(r) {
  const T = themeTokens();
  const f = r.curves.f;
  const sum = r.curves.sum;
  const m = r.metrics;
  const midband = f
    .map((freq, idx) => [freq, sum[idx]])
    .filter(([freq]) => freq >= 300 && freq <= 3000)
    .map(([, db]) => db)
    .sort((a, b) => a - b);
  const ref = midband[Math.floor(midband.length / 2)];
  const order = m.box_type === 'vented' ? 4 : 2;
  const f3 = Math.max(15, Math.min(m.woofer_f3_hz, 80));
  const tgt = f.map((freq) => {
    const ratio = Math.pow(freq / f3, 2 * order);
    return ref + 10 * Math.log10(ratio / (1 + ratio));
  });
  const fillCol = state.theme === 'light' ? 'rgba(19,122,78,0.11)' : 'rgba(56,201,138,0.11)';

  return [
    { x: f, y: tgt.map((v) => v + 2), mode: 'lines', line: { width: 0 }, hoverinfo: 'skip', showlegend: false },
    { x: f, y: tgt.map((v) => v - 2), mode: 'lines', line: { width: 0 }, fill: 'tonexty', fillcolor: fillCol, showlegend: false, hoverinfo: 'skip' },
    { x: f, y: tgt, mode: 'lines', line: { color: T.ok, width: 1.3, dash: 'dot' }, name: `target ±2 dB (${fmt(f3, 0)} Hz)` },
  ];
}

function makeLayout(extra = {}, marks = [], compact = false) {
  const placed = placeMarks(marks);
  const base = plotBase(extra.yt || 'dB', compact);
  const rest = { ...extra };
  delete rest.yt;
  const anns = placed.map((v) => v.ann).filter(Boolean);
  return {
    ...base,
    ...rest,
    xaxis: rest.xaxis ? { ...base.xaxis, ...rest.xaxis } : base.xaxis,
    yaxis: rest.yaxis ? { ...base.yaxis, ...rest.yaxis } : base.yaxis,
    shapes: placed.map((v) => v.shape),
    annotations: rest.annotations ? [...anns, ...rest.annotations] : anns,
  };
}

function driverStyle(way, baseWidth = 1.6) {
  const isMuted = !!state.mute?.[way];
  const isSolo = state.solo === way;
  const otherSolo = !!state.solo && !isSolo;
  if (isMuted) return { opacity: 0.10, width: 1.1, dash: 'dot' };
  if (isSolo) return { opacity: 1.0, width: 2.6 };
  if (otherSolo) return { opacity: 0.16, width: 1.1 };
  return { opacity: 0.85, width: baseWidth };
}

function buildFullRangeChart(r, chartKey, compact = false) {
  const T = themeTokens();
  const c = r.curves;
  const f = c.f;
  const m = r.metrics;
  const ways = Object.keys(c.spl);
  const x = r.design.crossover;
  const line = (y, name, color, extra = {}) => ({ x: f, y, name, mode: 'lines', line: { color, width: 1.65 }, ...extra });

  // Vertical lines without duplicate text annotations where interactive drag handles sit
  const xoMarks = [
    x.f_wm && vline(x.f_wm, `${fmt(x.f_wm, 0)} Hz`, T.acc, false),
    x.f_mt && vline(x.f_mt, `${fmt(x.f_mt, 0)} Hz`, T.acc, false),
    (chartKey === 'spl' && m.fb_hz) && vline(m.fb_hz, `fb ${fmt(m.fb_hz, 0)}`, COL.port, false),
  ].filter(Boolean);

  let traces = [];
  let layout;

  switch (chartKey) {
    case 'spl': {
      const sumOpacity = state.solo ? 0.28 : 1.0;
      const sumWidth = state.solo ? 1.5 : 2.7;
      traces = [
        ...targetTraces(r),
        ...spreadTraces(r),
        line(c.sum, 'System', COL.sum, { opacity: sumOpacity, line: { color: COL.sum, width: sumWidth } }),
        ...ways.map((w) => {
          const st = driverStyle(w, 1.55);
          return line(c.spl[w], w, COL[w], {
            opacity: st.opacity,
            line: { color: COL[w], width: st.width, ...(st.dash ? { dash: st.dash } : {}) },
          });
        }),
      ];
      const ghost = state.pinnedRef || state.prev?.curves;
      if (ghost?.sum) {
        traces.splice(traces.findIndex((t) => t.name === 'System') + 1, 0, {
          x: ghost.f,
          y: ghost.sum,
          name: state.pinnedRef ? 'pinned A/B ref' : 'before last change',
          mode: 'lines',
          line: { color: T.ink2, width: 1.7, dash: 'dash' },
          opacity: 0.72,
        });
      }
      const peak = Math.max(...c.sum);
      layout = makeLayout({
        yt: `SPL dB @ ${r.design.sim.distance_mm / 1000} m`,
        yaxis: { title: { text: `SPL dB @ ${r.design.sim.distance_mm / 1000} m` }, range: [peak - 42, peak + 6] },
      }, xoMarks, compact);
      break;
    }
    case 'offaxis': {
      const o = fetchCurves(r, '/api/offaxis');
      const ready = o && !o.error;
      const curve = (key, name, color, width = 1.6, dash) => ({ x: o.f, y: o[key], name, mode: 'lines', line: { color, width, dash } });
      if (ready) {
        traces = [
          curve('on_axis', 'On axis', COL.sum, 1.6),
          curve('window', 'Listening window', T.ok, 2.3),
          curve('early', 'Early reflections', COL.woofer),
          curve('power', 'Sound power', COL.port),
          curve('in_room', 'In-room estimate', T.ink, 2, 'dash'),
        ];
      }
      const peak = ready ? Math.max(...o.on_axis) : 80;
      layout = makeLayout({
        yt: 'SPL dB',
        yaxis: { title: { text: 'SPL dB' }, range: [peak - 32, peak + 4] },
        xaxis: logX([2, Math.log10(20000)], compact),
        ...(ready ? {} : { annotations: [{ text: esc(o?.error || 'Calculating 70 directions…'), showarrow: false, xref: 'paper', yref: 'paper', x: 0.5, y: 0.5, font: { color: T.ink2 } }] }),
      }, xoMarks, compact);
      const value = $('#sec-val-offaxis');
      if (value) value.textContent = ready ? `±${fmt(o.window_deviation_db)} dB` : '…';
      break;
    }
    case 'box': {
      const peak = Math.max(...c.box_spl_halfspace);
      traces = [line(c.box_spl_halfspace, `Woofer (${m.box_type})`, COL.woofer, { line: { color: COL.woofer, width: 2.3 } })];
      const ghost = state.pinnedRef || state.prev?.curves;
      if (ghost?.box_spl_halfspace) {
        traces.push({
          x: ghost.f,
          y: ghost.box_spl_halfspace,
          name: state.pinnedRef ? 'pinned A/B ref' : 'before last change',
          mode: 'lines',
          line: { color: T.ink2, width: 1.7, dash: 'dash' },
        });
      }
      const boxMarks = [
        vline(m.woofer_f3_hz, `F3 ${fmt(m.woofer_f3_hz, 0)} Hz`, COL.woofer, true),
        ...(m.fb_hz ? [vline(m.fb_hz, `fb ${fmt(m.fb_hz, 0)}`, COL.port, false)] : []),
      ];
      layout = makeLayout({
        yt: 'SPL dB',
        yaxis: { range: [peak - 38, peak + 6], title: { text: 'Box SPL dB' } },
        xaxis: logX([1, Math.log10(2000)], compact),
      }, boxMarks, compact);
      break;
    }
    case 'imp': {
      if (c.impedance_system) {
        traces.push(
          line(c.impedance_system, 'System Ω', COL.sum, { line: { width: 2.4, color: COL.sum } }),
          line(c.impedance_system_phase, 'phase', T.ink3, { yaxis: 'y2', line: { dash: 'dot', color: T.ink3, width: 1.2 } }),
        );
      }
      ways.forEach((w) => {
        traces.push(line(c.impedance[w], `${w} Ω`, COL[w], c.impedance_system ? { visible: 'legendonly' } : {}));
      });
      layout = makeLayout({
        yt: 'Ω',
        yaxis: { title: { text: 'Impedance Ω' }, rangemode: 'tozero' },
        yaxis2: { title: { text: 'phase °', font: { color: T.ink3, size: 10 } }, tickfont: { color: T.ink3, size: 9.5 }, overlaying: 'y', side: 'right', range: [-90, 90], gridcolor: 'rgba(0,0,0,0)' },
      }, xoMarks, compact);
      break;
    }
    case 'exc': {
      traces = [
        line(c.excursion_filtered_mm, `Woofer @ ${c.design_power_w} W`, COL.woofer, { line: { color: COL.woofer, width: 2.3 } }),
        line(c.excursion_mm, 'Unfiltered', COL.woofer, { line: { dash: 'dash', color: COL.woofer, width: 1.3 }, opacity: 0.65 }),
        line(f.map(() => c.xmax_mm), `Xmax ${c.xmax_mm} mm`, T.bad, { line: { dash: 'dot', color: T.bad, width: 1.5 } }),
      ];
      if (c.mid_excursion_mm) {
        traces.push(
          line(c.mid_excursion_mm, 'Mid', COL.mid),
          line(f.map(() => r.drivers.mid.Xmax_mm), `Mid Xmax ${r.drivers.mid.Xmax_mm} mm`, COL.mid, { line: { dash: 'dot', color: COL.mid } }),
        );
      }
      layout = makeLayout({
        yt: 'mm',
        yaxis: { title: { text: 'Excursion mm' }, rangemode: 'tozero' },
        xaxis: logX([1, Math.log10(3000)], compact),
      }, xoMarks, compact);
      break;
    }
    case 'port': {
      if (!c.port_velocity_ms) {
        layout = makeLayout({
          yt: 'm/s',
          annotations: [{ text: 'Sealed box – no port (click Port to switch to Round or Rect Slot)', showarrow: false, xref: 'paper', yref: 'paper', x: 0.5, y: 0.5, font: { size: 12.5, color: T.ink2 } }],
        }, [], compact);
        break;
      }
      traces = [
        line(c.port_velocity_ms, `Air speed @ ${c.design_power_w} W`, COL.port, { line: { color: COL.port, width: 2.4 } }),
        line(f.map(() => r.port.vel_limit_ms), `Limit ${r.port.vel_limit_ms} m/s`, T.bad, { line: { dash: 'dot', color: T.bad, width: 1.5 } }),
      ];
      layout = makeLayout({
        yt: 'm/s',
        yaxis: { title: { text: 'Port m/s' }, rangemode: 'tozero' },
        xaxis: logX([1, Math.log10(500)], compact),
      }, [vline(m.fb_hz, `fb ${fmt(m.fb_hz, 0)}`, COL.port, false)], compact);
      break;
    }
    case 'maxspl': {
      const limitInfo = {
        xmax: ['Xmax limit', COL.woofer],
        thermal: ['Power limit', T.warn],
        port: ['Port limit', COL.port],
      };
      traces = ['xmax', 'thermal', 'port'].map((key) => ({
        x: f,
        y: c.max_spl.map((v, i) => (c.max_spl_limit[i] === key ? v : null)),
        name: limitInfo[key][0],
        mode: 'lines',
        line: { width: 2.5, color: limitInfo[key][1] },
      }));
      layout = makeLayout({
        yt: 'dB',
        yaxis: { title: { text: 'Max SPL dB' } },
        xaxis: logX([1, Math.log10(1000)], compact),
      }, [], compact);
      break;
    }
    case 'gd': {
      traces = [
        line(c.group_delay_sum_ms, 'System', COL.sum),
        line(c.group_delay_box_ms, 'Box only', COL.woofer),
      ];
      layout = makeLayout({ yt: 'ms', yaxis: { title: { text: 'Delay ms' }, range: [-2, 40] } }, xoMarks, compact);
      break;
    }
    case 'diff': {
      traces = ways.map((w) => {
        const suffix = r.bem?.used ? ' (BEM)' : '';
        return line(c.diffraction_db[w], w + suffix, COL[w]);
      });
      if (r.bem?.used) {
        Object.entries(r.bem.polar).forEach(([name, vals]) => {
          const role = name.replace(/\d+$/, '');
          traces.push({
            x: r.bem.freqs,
            y: vals.re.map((re, i) => 20 * Math.log10(Math.hypot(re, vals.im[i]))),
            name: `${name} BEM`,
            mode: 'markers',
            marker: { color: COL[role], size: 7, symbol: 'diamond' },
          });
          ['30', '60'].forEach((ang) => {
            traces.push({
              x: r.bem.freqs,
              y: vals.polar_db[ang],
              name: `${name} ${ang}°`,
              mode: 'lines+markers',
              line: { color: COL[role], width: 1, dash: ang === '30' ? 'dash' : 'dot' },
              visible: 'legendonly',
            });
          });
        });
      }
      layout = makeLayout({
        yt: 'dB',
        yaxis: { range: [-9, 6], title: { text: 'Diff dB' } },
      }, [vline(m.baffle_step_f3_hz, `step ≈ ${m.baffle_step_f3_hz} Hz`)], compact);
      break;
    }
  }
  return { traces, layout };
}

function buildSubChart(r, chartKey, compact = false) {
  const T = themeTokens();
  const c = r.curves;
  const f = c.f;
  const m = r.metrics;
  const line = (y, name, color, extra = {}) => ({ x: f, y, name, mode: 'lines', line: { color, width: 1.8 }, ...extra });
  const marks = [
    vline(m.lp_hz, `LP ${fmt(m.lp_hz, 0)} Hz`, T.ink3, true),
    m.subsonic_hz && vline(m.subsonic_hz, `subsonic ${fmt(m.subsonic_hz, 0)}`, T.ink3, true),
    m.fb_hz && vline(m.fb_hz, `fb ${fmt(m.fb_hz, 0)}`, COL.port, false),
  ].filter(Boolean);
  const subLayout = (extra = {}, subMarks = marks) => makeLayout(
    { ...extra, xaxis: logX([1, Math.log10(400)], compact) },
    subMarks,
    compact,
  );

  let traces = [];
  let layout;
  switch (chartKey) {
    case 'imp':
      traces = [line(c.impedance, 'Impedance', COL.sum, { line: { width: 2.4, color: COL.sum } })];
      layout = subLayout({ yt: 'Ω', yaxis: { title: { text: 'Impedance Ω' }, rangemode: 'tozero' } });
      break;
    case 'exc':
      traces = [
        line(c.excursion_mm, `Excursion @ ${fmt(m.amp_w, 0)} W`, COL.woofer, { line: { width: 2.4, color: COL.woofer } }),
        line(f.map(() => c.xmax_mm), `Xmax ${c.xmax_mm} mm`, T.bad, { line: { dash: 'dot', color: T.bad } }),
      ];
      layout = subLayout({ yt: 'mm', yaxis: { title: { text: 'Excursion mm' }, rangemode: 'tozero' } });
      break;
    case 'port':
      if (!c.port_velocity_ms) {
        layout = subLayout({
          yt: 'm/s',
          annotations: [{ text: 'Sealed box – no port', showarrow: false, xref: 'paper', yref: 'paper', x: 0.5, y: 0.5, font: { size: 13, color: T.ink2 } }],
        }, []);
        break;
      }
      traces = [
        line(c.port_velocity_ms, `Air speed @ ${fmt(m.amp_w, 0)} W`, COL.port, { line: { width: 2.4, color: COL.port } }),
        line(f.map(() => r.port.vel_limit_ms), `Limit ${r.port.vel_limit_ms} m/s`, T.bad, { line: { dash: 'dot', color: T.bad } }),
      ];
      layout = subLayout({ yt: 'm/s', yaxis: { title: { text: 'Port m/s' }, rangemode: 'tozero' } });
      break;
    case 'maxspl': {
      const limitInfo = { xmax: ['Xmax', COL.woofer], thermal: ['Power', T.warn], port: ['Port', COL.port] };
      traces = ['xmax', 'thermal', 'port'].map((key) => line(
        c.max_spl.map((v, i) => (c.max_spl_limit[i] === key ? v : null)),
        limitInfo[key][0],
        limitInfo[key][1],
        { line: { width: 2.5, color: limitInfo[key][1] } },
      ));
      layout = subLayout({ yt: 'dB', yaxis: { title: { text: 'Max SPL dB' } } });
      break;
    }
    case 'gd':
      traces = [line(c.group_delay_ms, 'Group delay', COL.sum)];
      layout = subLayout({ yt: 'ms', yaxis: { title: { text: 'Delay ms' }, range: [-2, 60] } });
      break;
    default: {
      traces = [
        line(c.spl_out, `Output @ ${fmt(m.amp_w, 0)} W`, COL.sum, { line: { width: 2.7, color: COL.sum } }),
        line(c.spl_box, 'Box alone, 2.83 V', COL.woofer, { line: { width: 1.5, color: COL.woofer, dash: 'dash' } }),
      ];
      const ghost = state.pinnedRef || state.prev?.curves;
      if (ghost?.spl_out) {
        traces.push({
          x: ghost.f,
          y: ghost.spl_out,
          name: state.pinnedRef ? 'pinned A/B ref' : 'before last change',
          mode: 'lines',
          line: { color: T.ink2, width: 1.7, dash: 'dash' },
        });
      }
      layout = subLayout({ yt: 'dB', yaxis: { title: { text: 'SPL dB (1 m)' } } });
    }
  }
  return { traces, layout };
}

/* ---------- Direct-Manipulation Tuning Handles Overlay on Plotly ---------- */
function renderHandles(plotId, overlayId, r, chartKey) {
  const gd = document.getElementById(plotId);
  const host = document.getElementById(overlayId);
  if (!gd || !host || !gd._fullLayout?._size) {
    if (host) host.innerHTML = '';
    return;
  }
  const sz = gd._fullLayout._size;
  const range = gd._fullLayout.xaxis?.range;
  if (!range || sz.w < 60) {
    host.innerHTML = '';
    return;
  }
  const [lMin, lMax] = range;
  const xFor = (hz) => sz.l + ((Math.log10(hz) - lMin) / (lMax - lMin)) * sz.w;
  const hzFor = (px) => Math.pow(10, lMin + ((px - sz.l) / sz.w) * (lMax - lMin));

  const items = [];
  const x = r.design?.crossover;
  const fb = r.metrics?.fb_hz;
  const isSubMode = r.system === 'sub';

  if (!isSubMode && ['spl', 'imp', 'exc', 'gd'].includes(chartKey)) {
    if (x?.f_wm) items.push({ key: 'f_wm', hz: x.f_wm, min: 90, max: Math.min(2000, (x.f_mt || 2500) - 250), step: 10, cls: '', fmtLbl: (v) => `⇔ ${Math.round(v)} Hz` });
    if (x?.f_mt) items.push({ key: 'f_mt', hz: x.f_mt, min: Math.max(800, (x.f_wm || 200) + 250), max: 6000, step: 50, cls: '', fmtLbl: (v) => `⇔ ${v >= 1000 ? (v / 1000).toFixed(2) + 'k' : Math.round(v)}` });
  }
  if (fb && ['spl', 'port', 'box'].includes(chartKey)) {
    const p = r.port;
    let minFb = 18;
    const sizeLocked = r.design?.box?.port?.d_mm != null || r.design?.box?.port?.slot_w_mm != null;
    if (p && p.leff_mm > 0 && p.max_len_mm > 0) {
      const endCorr = Math.max(0, p.leff_mm - p.length_mm);
      const maxLeff = Math.max(10, p.max_len_mm + endCorr);
      const physMin = Math.ceil((fb * Math.sqrt(p.leff_mm / maxLeff)) * 2) / 2;
      // Lock lower bound to physical box depth when port size is fixed (or already too long)
      if (sizeLocked || !p.fits) minFb = Math.max(18, Math.min(80, physMin));
    }
    const overLen = p && !p.fits;
    items.push({
      key: 'fb',
      hz: fb,
      min: minFb,
      max: 85,
      step: 0.5,
      cls: overLen ? 'fb bad' : 'fb',
      tip: overLen
        ? `Port too long (${fmt(p.length_mm, 0)} > ${fmt(p.max_len_mm, 0)} mm) — drag right to ≥ ${fmt(minFb, 0)} Hz`
        : `Drag left/right to tune port fb (min ${fmt(minFb, 0)} Hz for current port)`,
      fmtLbl: (v) => `⇔ fb ${fmt(v, 0)}`,
    });
  }

  host.innerHTML = items.map((it) => {
    const px = xFor(it.hz);
    if (px < sz.l - 10 || px > sz.l + sz.w + 10) return '';
    const tip = it.tip || `Drag left/right to tune ${it.key === 'fb' ? 'port tuning fb' : 'crossover frequency'} live`;
    return `<div class="xo-handle ${it.cls}" data-tune="${it.key}" style="left:${px.toFixed(1)}px" title="${esc(tip)}">${it.fmtLbl(it.hz)}</div>`;
  }).join('');

  const blockSelect = (e) => { e.preventDefault(); e.stopImmediatePropagation(); };
  const clientXOf = (e) => (e.touches?.[0] || e.changedTouches?.[0] || e).clientX;

  host.querySelectorAll('.xo-handle').forEach((el) => {
    const spec = items.find((i) => i.key === el.dataset.tune);
    if (!spec) return;
    const startHandleDrag = (ev) => {
      if (ev.type === 'mousedown' && ev.button !== 0) return;
      ev.preventDefault();
      ev.stopImmediatePropagation();
      window.getSelection?.()?.removeAllRanges();
      el.classList.add('dragging');
      document.body.classList.add('is-resizing-col');
      const rect = host.getBoundingClientRect();
      const guide = document.createElement('div');
      guide.className = `xo-drag-guide ${spec.cls}`;
      guide.style.top = `${sz.t}px`;
      guide.style.height = `${sz.h}px`;
      guide.style.left = el.style.left;
      host.appendChild(guide);

      let curHz = spec.hz;
      const onMove = (e) => {
        if (e.cancelable) e.preventDefault();
        e.stopImmediatePropagation();
        const px = Math.max(sz.l, Math.min(sz.l + sz.w, clientXOf(e) - rect.left));
        const raw = Math.max(spec.min, Math.min(spec.max, hzFor(px)));
        curHz = Math.round(raw / spec.step) * spec.step;
        const snappedPx = xFor(curHz);
        el.style.left = `${snappedPx.toFixed(1)}px`;
        guide.style.left = `${snappedPx.toFixed(1)}px`;
        el.textContent = spec.fmtLbl(curHz);
      };
      const onUp = () => {
        el.classList.remove('dragging');
        document.body.classList.remove('is-resizing-col');
        window.removeEventListener('selectstart', blockSelect, true);
        guide.remove();
        window.removeEventListener('mousemove', onMove, true);
        window.removeEventListener('mouseup', onUp, true);
        window.removeEventListener('touchmove', onMove, true);
        window.removeEventListener('touchend', onUp, true);
        if (Math.abs(curHz - spec.hz) >= spec.step * 0.5) {
          actions.onTuneFreq?.(spec.key, curHz);
        }
      };
      window.addEventListener('selectstart', blockSelect, true);
      window.addEventListener('mousemove', onMove, true);
      window.addEventListener('mouseup', onUp, true);
      window.addEventListener('touchmove', onMove, { capture: true, passive: false });
      window.addEventListener('touchend', onUp, true);
    };
    el.addEventListener('mousedown', startHandleDrag, true);
    el.addEventListener('touchstart', startHandleDrag, { capture: true, passive: false });
  });
}

export function resizeCharts() {
  ['chart', 'chart2', 'ov-chart'].forEach((id) => {
    const el = document.getElementById(id);
    if (el?.data) Plotly.Plots.resize(el);
  });
  if (state.result && state.step === 'design') {
    const primaryKey = state.dualScope ? 'spl' : state.chart;
    renderHandles('chart', 'chart-handles', state.result, primaryKey);
    if (state.dualScope) renderHandles('chart2', 'chart2-handles', state.result, state.secChart);
  }
}

export function renderChart() {
  const r = state.result;
  if (!r || state.step !== 'design') return;

  const isSubMode = r.system === 'sub';
  const primaryKey = state.dualScope ? 'spl' : state.chart;
  const primarySpec = isSubMode
    ? buildSubChart(r, primaryKey, false)
    : buildFullRangeChart(r, primaryKey, false);

  Plotly.react('chart', primarySpec.traces, primarySpec.layout, { responsive: true, displaylogo: false })
    .then(() => renderHandles('chart', 'chart-handles', r, primaryKey));

  if (state.dualScope) {
    let secKey = state.secChart || 'port';
    if (isSubMode && ['box', 'diff', 'offaxis'].includes(secKey)) secKey = 'port';
    const secSpec = isSubMode
      ? buildSubChart(r, secKey, true)
      : buildFullRangeChart(r, secKey, true);
    Plotly.react('chart2', secSpec.traces, secSpec.layout, { responsive: true, displaylogo: false })
      .then(() => renderHandles('chart2', 'chart2-handles', r, secKey));
  } else {
    const h2 = $('#chart2-handles');
    if (h2) h2.innerHTML = '';
  }

  const offAxisValue = $('#sec-val-offaxis');
  if (offAxisValue && !extraCurves.get(r)?.['/api/offaxis']) offAxisValue.textContent = '—';
  const spread = state.showSpread && !isSubMode ? fetchCurves(r, '/api/confidence') : null;
  const spreadHtml = spread?.f3_hz
    ? `<p><b>Build spread:</b> F3 ${fmt(spread.f3_hz[0], 0)}–${fmt(spread.f3_hz[1], 0)} Hz, response ±${fmt(spread.deviation_db[0])} to ±${fmt(spread.deviation_db[1])} dB. ${esc(spread.assumptions)}</p>`
    : '';
  const explainKey = state.dualScope && state.secChart !== 'offaxis' ? 'spl' : (state.dualScope ? 'offaxis' : state.chart);
  const [title, desc, math] = EXPLAIN[explainKey] || ['', '', ''];
  $('#chart-explain').innerHTML = isSubMode
    ? '<p class="hint">Subwoofer response in half-space with active low-pass &amp; subsonic filters. Drag the purple <b>fb</b> handle directly on the plot to retune.</p>'
    : `<b>${title}:</b> ${desc}<details><summary>Show the math</summary><pre>${esc(math)}</pre></details>${spreadHtml}`;
}
