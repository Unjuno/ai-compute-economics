// CP54k. Offline, Node.js 22+, CPU IEEE754 binary64, no third-party packages.
import {readFileSync, writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {dirname, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, '../..');
const assert = (ok, message) => { if (!ok) throw Error(message); };
const sum = a => a.reduce((s, x) => s + x, 0);
const mean = a => sum(a) / a.length;
const WEEK = 604800000;
const date = x => Date.parse(x + 'T00:00:00Z');
const iso = x => new Date(x).toISOString().slice(0, 10);

function rng(seed) {
  let s = seed >>> 0;
  assert(s !== 0, 'nonzero RNG seed');
  return () => { s ^= s << 13; s ^= s >>> 17; s ^= s << 5; return (s >>> 0) / 4294967296; };
}

function wilson(count, n) {
  const z = 1.95996398454, p = count / n, den = 1 + z * z / n;
  const c = (p + z * z / (2 * n)) / den;
  const h = z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den;
  return {count, n, rate:p, lo:Math.max(0, c - h), hi:Math.min(1, c + h)};
}

function hac(values, times) {
  assert(values.length === times.length && values.length >= 2, 'HAC dimensions');
  const n = values.length, m = mean(values), centered = values.map(x => x - m);
  let meat = sum(centered.map(x => x * x));
  for (let i = 1; i < n; i++) {
    for (let j = i - 1; j >= 0; j--) {
      const gap = times[i] - times[j];
      assert(Number.isInteger(gap) && gap > 0, 'ordered calendar gaps');
      if (gap > 4) break;
      meat += 2 * (1 - gap / 5) * centered[i] * centered[j];
    }
  }
  if (!(meat > 0 && Number.isFinite(meat))) return null;
  const se = Math.sqrt(meat / (n * (n - 1)));
  return {mean:m, se, score:m / se};
}

function normalCDF(z) {
  const a = Math.abs(z), t = 1 / (1 + .2316419 * a);
  const q = Math.exp(-a * a / 2) / Math.sqrt(2 * Math.PI) * t *
    (.319381530 + t * (-.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))));
  return z >= 0 ? 1 - q : q;
}
function normalQuantile(p) {
  let lo = -9, hi = 9;
  for (let i = 0; i < 80; i++) {
    const m = (lo + hi) / 2;
    if (normalCDF(m) < p) lo = m; else hi = m;
  }
  return (lo + hi) / 2;
}

function emptyCount() {
  return {components:Array(6).fill(0), claims:Array(3).fill(0), any:0, all:0};
}
function accumulate(count, reject) {
  reject.forEach((yes, k) => { count.components[k] += +yes; });
  const both = [0, 1, 2].map(j => reject[2 * j] && reject[2 * j + 1]);
  both.forEach((yes, j) => { count.claims[j] += +yes; });
  count.any += +both.some(Boolean);
  count.all += +both.every(Boolean);
}
function summarize(count, n, keys, componentNames) {
  return {
    components:count.components.map((k, j) => ({name:componentNames[j], ...wilson(k, n)})),
    claims:count.claims.map((k, j) => ({outcome:keys[j], ...wilson(k, n)})),
    any_claim:wilson(count.any, n), all_claims:wilson(count.all, n)
  };
}

function analyze(prior, priorJ, design) {
  const keys = design.outcomes;
  const names = keys.flatMap(k => design.components.map(c => k + '|' + c));
  const scales = keys.map(k => prior.outcomes.find(x => x.outcome === k).zero.mae);
  const by = new Map();
  for (const p of prior.predictions) {
    const j = keys.indexOf(p.outcome);
    assert(j >= 0, 'known outcome');
    if (!by.has(p.target)) by.set(p.target, {regime:p.regime, values:Array(6).fill(null)});
    const row = by.get(p.target);
    assert(row.regime === p.regime && row.values[2 * j] === null, 'aligned unique outcomes');
    const e0 = Math.abs(p.actual), e1 = Math.abs(p.actual - p.baseline), e2 = Math.abs(p.actual - p.hash);
    row.values[2 * j] = e1 - e2;
    row.values[2 * j + 1] = e0 - e2;
  }
  const grid = [];
  for (let t = date(prior.first_test); t <= date(prior.last_test); t += WEEK) grid.push(by.get(iso(t)) ?? null);
  assert(grid.length === 74 && by.size === 65, 'historical calendar/support');
  assert(grid.filter(Boolean).every(x => x.values.every(Number.isFinite)), 'complete aligned vectors');
  const cut = grid.findIndex(x => x && x.regime !== 'backfill');
  assert(cut === 40 && grid.slice(0, cut).every(x => !x || x.regime === 'backfill') &&
    grid.slice(cut).every(x => !x || x.regime !== 'backfill'), 'source regimes');
  const pools = {all:grid, backfill:grid.slice(0, cut), exporter:grid.slice(cut)}, centered = {};
  for (const [name, rows] of Object.entries(pools)) {
    const mu = names.map((_, k) => mean(rows.filter(Boolean).map(x => x.values[k])));
    centered[name] = rows.map(x => x ? x.values.map((v, k) => v - mu[k]) : null);
    for (let k = 0; k < 6; k++) assert(Math.abs(mean(centered[name].filter(Boolean).map(x => x[k]))) < 1e-12, 'centering');
  }
  const auditSamples = [];
  function block(pool, n, length, random) {
    const a = [];
    while (a.length < n) {
      const start = Math.floor(random() * pool.length);
      for (let k = 0; k < length && a.length < n; k++) a.push(pool[(start + k) % pool.length]);
    }
    return a;
  }
  function samples(scenario, seed, reps, phase, consume) {
    const random = rng(seed), supportHistogram = {};
    let attempts = 0, accepted = 0, degenerate = 0;
    while (accepted < reps) {
      assert(++attempts <= design.sampling.max_attempts, 'support acceptance cap');
      let rows = scenario.pool === 'splice'
        ? [...block(centered.backfill, 23, scenario.block, random), ...block(centered.exporter, 23, scenario.block, random)]
        : block(centered[scenario.pool], design.sampling.calendar_slots, scenario.block, random);
      if (scenario.scale_last_half) rows = rows.map((x, i) => x && i >= 23 ? x.map(v => v * scenario.scale_last_half) : x);
      const n = rows.filter(Boolean).length;
      supportHistogram[n] = (supportHistogram[n] ?? 0) + 1;
      if (n < design.sampling.eligible) continue;
      const times = [], selected = [];
      for (let i = 0; i < rows.length && times.length < design.sampling.eligible; i++) {
        if (rows[i]) { times.push(i); selected.push(rows[i]); }
      }
      const stats = names.map((_, k) => hac(selected.map(x => x[k]), times));
      if (stats.some(x => !x)) { degenerate++; continue; }
      accepted++;
      if (accepted === 1 || accepted === reps) auditSamples.push({phase, scenario:scenario.id, accepted_index:accepted, times, values:selected, stats});
      consume(stats);
    }
    return {accepted, attempts, degenerate, acceptance:accepted / attempts, support_histogram:supportHistogram};
  }
  const alpha = design.family_alpha, calibration = [];
  const marginalIndex = Math.ceil((design.calibration.accepted_each + 1) * (1 - alpha / 3)) - 1;
  const maximumIndex = Math.ceil((design.calibration.accepted_each + 1) * (1 - alpha)) - 1;
  for (let i = 0; i < design.calibration.scenarios.length; i++) {
    const scenario = design.calibration.scenarios[i], components = names.map(() => []), maxima = [];
    const meta = samples(scenario, design.calibration.seeds[i], design.calibration.accepted_each, 'calibration', stats => {
      stats.forEach((x, k) => components[k].push(x.score));
      maxima.push(Math.max(...stats.map(x => x.score)));
    });
    components.forEach(a => a.sort((a, b) => a - b));
    maxima.sort((a, b) => a - b);
    calibration.push({scenario:scenario.id, ...meta, marginal_critical:components.map(a => a[marginalIndex]), six_max_critical:maxima[maximumIndex]});
  }
  const normal = normalQuantile(1 - alpha / 3);
  const jCritical = priorJ.methods.find(x => x.id === 'envelope_max').critical;
  const sixCritical = Math.max(...calibration.map(x => x.six_max_critical));
  const methods = [
    {id:'normal_iut', critical:Array(6).fill(normal)},
    {id:'marginal_envelope_iut', critical:names.map((_, k) => Math.max(...calibration.map(x => x.marginal_critical[k])))},
    {id:'six_max_envelope', critical:Array(6).fill(sixCritical)},
    {id:'frozen_j_nine_envelope', critical:Array(6).fill(jCritical)}
  ];
  assert(methods.every(m => m.critical.every(x => Number.isFinite(x) && x > 0)), 'finite positive critical values');
  const orientations = Array.from({length:8}, (_, mask) => ({
    id:[0, 1, 2].map(j => ((mask >> j) & 1) ? 'C' : 'B').join(''),
    selected_indices:[0, 1, 2].map(j => 2 * j + ((mask >> j) & 1))
  }));
  const shifts = design.validation.power.map(p => ({...p, delta:scales.flatMap(s => [s * p.b_percent / 100, s * p.c_percent / 100])}));
  const validation = [];
  for (let i = 0; i < design.validation.scenarios.length; i++) {
    const scenario = design.validation.scenarios[i];
    const counts = methods.map(() => ({global:emptyCount(), boundaries:Array(8).fill(0), power:shifts.map(emptyCount)}));
    const meta = samples(scenario, design.validation.seeds[i], design.validation.accepted_each, 'validation', stats => {
      methods.forEach((method, m) => {
        const nullReject = stats.map((s, k) => s.score > method.critical[k]);
        accumulate(counts[m].global, nullReject);
        orientations.forEach((o, k) => { counts[m].boundaries[k] += +o.selected_indices.some(j => nullReject[j]); });
        shifts.forEach((shift, s) => {
          const reject = stats.map((x, k) => (x.mean + shift.delta[k]) / x.se > method.critical[k]);
          accumulate(counts[m].power[s], reject);
        });
      });
    });
    const n = meta.accepted;
    validation.push({scenario:scenario.id, ...meta, methods:methods.map((m, j) => ({
      id:m.id, global:summarize(counts[j].global, n, keys, names),
      boundaries:orientations.map((o, k) => ({...o, any_false_claim:wilson(counts[j].boundaries[k], n)})),
      power:shifts.map((s, k) => ({id:s.id, b_percent:s.b_percent, c_percent:s.c_percent, ...summarize(counts[j].power[k], n, keys, names)}))
    }))});
  }
  const gates = methods.map(method => {
    const cells = validation.flatMap(v => {
      const m = v.methods.find(x => x.id === method.id);
      return [{scenario:v.scenario, null_case:'global', upper:m.global.any_claim.hi},
        ...m.boundaries.map(b => ({scenario:v.scenario, null_case:b.id, upper:b.any_false_claim.hi}))];
    });
    return {method:method.id, cells:cells.length, pass:cells.every(x => x.upper <= .06),
      failed:cells.filter(x => x.upper > .06), worst:cells.reduce((a, b) => a.upper > b.upper ? a : b)};
  });
  const historical = keys.map((outcome, j) => {
    const p = prior.predictions.filter(x => x.outcome === outcome);
    const times = p.map(x => (date(x.target) - date(prior.first_test)) / WEEK);
    const errors = p.map(x => [Math.abs(x.actual), Math.abs(x.actual - x.baseline), Math.abs(x.actual - x.hash)]);
    const mae = [0, 1, 2].map(k => mean(errors.map(x => x[k])));
    const stats = [1, 0].map(k => hac(errors.map(x => x[k] - x[2]), times));
    return {outcome, n:p.length, zero_mae:mae[0], btc_mae:mae[1], hash_mae:mae[2],
      components:stats.map((s, k) => ({name:names[2 * j + k], ...s, relative_improvement:s.mean / mae[k === 0 ? 1 : 0]})),
      diagnostic_claims:methods.map(m => ({method:m.id, reject:stats.every((s, k) => s.score > m.critical[2 * j + k])})),
      inferential_status:'DESCRIPTIVE_ONLY_65_VS_40_SUPPORT_AND_FROZEN_VINTAGE'};
  });
  const q = Math.sqrt(1 - Math.pow(1 - alpha, 1 / 3));
  return {
    checkpoint:'54k', scope:'RETROSPECTIVE_CONDITIONAL_CLAIM_DIAGNOSTIC', production_enabled:false, production_forecasts:0,
    outcomes:keys, component_names:names, zero_mae_scale:scales,
    pools:Object.fromEntries(Object.entries(pools).map(([k, a]) => [k, {calendar:a.length, support:a.filter(Boolean).length}])),
    calibration_indices:{marginal:marginalIndex, six_max:maximumIndex}, calibration, methods, validation, gates, historical,
    negative_control:{alpha, component_tail:q, naive_global_null_critical:normalQuantile(1 - q),
      global_null_false_claim:1 - Math.pow(1 - q * q, 3), boundary_false_claim:1 - Math.pow(1 - q, 3),
      normal_iut_critical:normal, note:'Exact probabilities conditional on independent standard-normal score example; CDF inversion uses approximation.'},
    audit_samples:auditSamples,
    interpretation:{strong_general_control_proven:false, conditional_location_shift_boundary_coverage:true,
      intervals:'Pointwise Wilson95 MC only; excludes calibration-quantile, population, measurement and model uncertainty.',
      total_calibration:design.calibration.accepted_each * design.calibration.scenarios.length,
      total_validation:design.validation.accepted_each * design.validation.scenarios.length}
  };
}

function same(a, b) {
  if (typeof a === 'number' && typeof b === 'number') return Number.isFinite(a) && Number.isFinite(b) && Math.abs(a - b) <= 1e-9 * Math.max(1, Math.abs(a), Math.abs(b));
  if (a === b) return true;
  if (Array.isArray(a) && Array.isArray(b)) return a.length === b.length && a.every((x, i) => same(x, b[i]));
  if (a && b && typeof a === 'object' && typeof b === 'object') return Object.keys(a).length === Object.keys(b).length && Object.keys(a).every(k => same(a[k], b[k]));
  return false;
}

const mode = process.argv[2];
assert(process.argv.length === 3 && ['--write', '--stdout', '--check'].includes(mode), 'use --write, --stdout or --check');
const design = JSON.parse(readFileSync(resolve(here, 'design.json'), 'utf8'));
const inputs = design.inputs.map(input => {
  const bytes = readFileSync(resolve(root, input.path));
  const blob = createHash('sha1').update('blob ' + bytes.length + '\0').update(bytes).digest('hex');
  assert(blob === input.git_blob, 'pinned input mismatch ' + input.path);
  return JSON.parse(bytes.toString('utf8'));
});
const result = analyze(inputs[0], inputs[1], design);
if (mode === '--check') {
  assert(same(result, JSON.parse(readFileSync(resolve(here, 'result.json'), 'utf8'))), 'CP54k regeneration mismatch');
  console.log('PASS CP54k regeneration: 24000 calibration + 64000 validation; three paired claims, eight boundaries; no production');
} else if (mode === '--write') {
  writeFileSync(resolve(here, 'result.json'), JSON.stringify(result, null, 1) + '\n');
  console.log(JSON.stringify({checkpoint:result.checkpoint, gates:result.gates.map(g => ({method:g.method, pass:g.pass, failed:g.failed.length, worst:g.worst}))}, null, 2));
} else console.log(JSON.stringify(result, null, 2));
