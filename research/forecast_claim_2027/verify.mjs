// CP54k independent arithmetic, support, dependence-bound and dense-HAC checks.
// Does not import the analyzer or repeat its Monte Carlo generator.
// Node.js 22+, standard library, CPU IEEE754 binary64, offline.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {dirname, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const here = dirname(fileURLToPath(import.meta.url)), root = resolve(here, '../..');
const read = path => JSON.parse(readFileSync(path, 'utf8'));
const d = read(resolve(here, 'design.json')), r = read(resolve(here, 'result.json'));
let checks = 0, intervals = 0;
function check(ok, message) { checks++; if (!ok) throw Error('CP54k verify: ' + message); }
function close(actual, expected, message, tolerance = 2e-9) {
  check(Number.isFinite(actual) && Number.isFinite(expected) &&
    Math.abs(actual - expected) <= tolerance * Math.max(1, Math.abs(actual), Math.abs(expected)), message);
}
function equal(actual, expected, message) { check(JSON.stringify(actual) === JSON.stringify(expected), message); }
const total = a => a.reduce((s, x) => s + x, 0);
const avg = a => total(a) / a.length;
const keys = d.outcomes, names = keys.flatMap(k => d.components.map(c => k + '|' + c));
const inputs = d.inputs.map(input => {
  const bytes = readFileSync(resolve(root, input.path));
  const sha = createHash('sha1').update(Buffer.from('blob ' + bytes.length + '\0')).update(bytes).digest('hex');
  equal(sha, input.git_blob, 'input pin ' + input.path);
  return JSON.parse(bytes.toString('utf8'));
});
const [h, j] = inputs;
equal(r.checkpoint, '54k', 'checkpoint');
equal(r.outcomes, keys, 'outcomes');
equal(r.component_names, names, 'component order');
equal(r.methods.map(x => x.id), d.method_ids, 'methods');
check(r.production_enabled === false && r.production_forecasts === 0, 'production remains disabled');
check(r.interpretation.strong_general_control_proven === false, 'no general-control claim');
check(r.interpretation.conditional_location_shift_boundary_coverage === true, 'conditional boundary statement');

// Wilson interval computed with an algebraically different center/halfwidth form.
function interval(count, n) {
  const z = 1.95996398454, zz = z * z, den = n + zz;
  const center = (count + zz / 2) / den;
  const half = z / den * Math.sqrt(count * (n - count) / n + zz / 4);
  return {rate:count / n, lo:Math.max(0, center - half), hi:Math.min(1, center + half)};
}
function inspectNumbers(x, path = 'result') {
  if (typeof x === 'number') check(Number.isFinite(x), 'finite ' + path);
  if (!x || typeof x !== 'object') return;
  if (Object.hasOwn(x, 'count') && Object.hasOwn(x, 'n') && Object.hasOwn(x, 'rate') && Object.hasOwn(x, 'lo')) {
    check(Number.isInteger(x.n) && x.n > 0 && Number.isInteger(x.count) && x.count >= 0 && x.count <= x.n, 'binomial domain ' + path);
    const expected = interval(x.count, x.n);
    for (const k of ['rate', 'lo', 'hi']) close(x[k], expected[k], 'Wilson ' + path + '.' + k);
    check(x.lo <= x.rate + 1e-14 && x.rate <= x.hi + 1e-14, 'interval contains rate ' + path);
    intervals++;
  }
  for (const [k, v] of Object.entries(x)) inspectNumbers(v, path + '.' + k);
}
inspectNumbers(r);

function support(meta, accepted, label) {
  check(meta.accepted === accepted && Number.isInteger(meta.attempts) && meta.attempts >= accepted && meta.attempts <= d.sampling.max_attempts, 'accepted/attempt cap ' + label);
  check(Number.isInteger(meta.degenerate) && meta.degenerate >= 0, 'degenerate count ' + label);
  let all = 0, eligible = 0;
  for (const [support, n] of Object.entries(meta.support_histogram)) {
    const s = Number(support);
    check(Number.isInteger(s) && s >= 0 && s <= d.sampling.calendar_slots && Number.isInteger(n) && n > 0, 'support histogram domain ' + label);
    all += n;
    if (s >= d.sampling.eligible) eligible += n;
  }
  equal(all, meta.attempts, 'histogram sums to attempts ' + label);
  equal(eligible, accepted + meta.degenerate, 'eligible attempts partition ' + label);
  close(meta.acceptance, accepted / meta.attempts, 'acceptance ' + label);
}
equal(r.calibration.map(x => x.scenario), d.calibration.scenarios.map(x => x.id), 'calibration scenarios');
equal(r.validation.map(x => x.scenario), d.validation.scenarios.map(x => x.id), 'validation scenarios');
for (const c of r.calibration) support(c, d.calibration.accepted_each, 'calibration ' + c.scenario);
for (const v of r.validation) support(v, d.validation.accepted_each, 'validation ' + v.scenario);
equal(r.calibration_indices.marginal, 5900, 'marginal order statistic index');
equal(r.calibration_indices.six_max, 5700, 'max-six order statistic index');
equal(r.calibration_indices.marginal, Math.ceil((d.calibration.accepted_each + 1) * (1 - d.family_alpha / 3)) - 1, 'marginal quantile rule');
equal(r.calibration_indices.six_max, Math.ceil((d.calibration.accepted_each + 1) * (1 - d.family_alpha)) - 1, 'maximum quantile rule');
const method = id => r.methods.find(x => x.id === id);
for (const m of r.methods) check(m.critical.length === 6 && m.critical.every(x => x > 0 && Number.isFinite(x)), 'critical shape ' + m.id);
for (let k = 0; k < 6; k++) {
  close(method('marginal_envelope_iut').critical[k], Math.max(...r.calibration.map(x => x.marginal_critical[k])), 'marginal envelope ' + k);
  close(method('six_max_envelope').critical[k], Math.max(...r.calibration.map(x => x.six_max_critical)), 'six maximum envelope ' + k);
  close(method('frozen_j_nine_envelope').critical[k], j.methods.find(x => x.id === 'envelope_max').critical, 'unchanged CP54j threshold ' + k, 0);
  close(method('normal_iut').critical[k], r.negative_control.normal_iut_critical, 'shared normal threshold ' + k, 0);
}

function summary(x, n, label) {
  equal(x.components.map(c => c.name), names, 'component labels ' + label);
  equal(x.claims.map(c => c.outcome), keys, 'claim labels ' + label);
  check([...x.components, ...x.claims, x.any_claim, x.all_claims].every(c => c.n === n), 'same accepted sample ' + label);
  const claims = x.claims.map(c => c.count);
  for (let q = 0; q < 3; q++) {
    const b = x.components[2 * q].count, c = x.components[2 * q + 1].count, both = claims[q];
    check(both <= Math.min(b, c) && both >= Math.max(0, b + c - n), 'pair Frechet bounds ' + label + ' ' + q);
  }
  check(x.any_claim.count >= Math.max(...claims) && x.any_claim.count <= Math.min(n, total(claims)), 'any-claim bounds ' + label);
  check(x.all_claims.count <= Math.min(...claims) && x.all_claims.count >= Math.max(0, total(claims) - 2 * n), 'all-claim bounds ' + label);
  check(x.any_claim.count >= x.all_claims.count, 'any/all ordering ' + label);
}
const expectedOrientations = ['BBB', 'CBB', 'BCB', 'CCB', 'BBC', 'CBC', 'BCC', 'CCC'];
for (const v of r.validation) {
  equal(v.methods.map(x => x.id), d.method_ids, 'validation method ordering ' + v.scenario);
  for (const m of v.methods) {
    const label = v.scenario + '/' + m.id;
    summary(m.global, v.accepted, label + '/global');
    equal(m.boundaries.map(x => x.id), expectedOrientations, 'eight fixed orientations ' + label);
    for (const b of m.boundaries) {
      const selected = b.id.split('').map((c, q) => 2 * q + (c === 'C' ? 1 : 0));
      equal(b.selected_indices, selected, 'boundary indices ' + label + '/' + b.id);
      equal(b.any_false_claim.n, v.accepted, 'boundary accepted sample ' + label);
      const componentCounts = selected.map(k => m.global.components[k].count);
      check(b.any_false_claim.count >= Math.max(...componentCounts) && b.any_false_claim.count <= Math.min(v.accepted, total(componentCounts)), 'boundary union bounds ' + label + '/' + b.id);
      check(m.global.any_claim.count <= b.any_false_claim.count, 'global event contained in EACH orientation ' + label + '/' + b.id);
    }
    equal(m.power.map(x => x.id), d.validation.power.map(x => x.id), 'power labels ' + label);
    for (let p = 0; p < m.power.length; p++) {
      const a = m.power[p], configured = d.validation.power[p];
      equal([a.b_percent, a.c_percent], [configured.b_percent, configured.c_percent], 'power shift ' + label + '/' + a.id);
      summary(a, v.accepted, label + '/' + a.id);
      for (let k = 0; k < 6; k++) check(a.components[k].count >= m.global.components[k].count, 'positive shift monotonicity ' + label);
      for (let q = 0; q < 3; q++) check(a.claims[q].count >= m.global.claims[q].count, 'claim positive shift monotonicity ' + label);
    }
    for (const a of m.power) for (const b of m.power) {
      for (let k = 0; k < 6; k++) {
        const da = k % 2 ? a.c_percent : a.b_percent, db = k % 2 ? b.c_percent : b.b_percent;
        if (da <= db) check(a.components[k].count <= b.components[k].count, 'component shift order ' + label + '/' + a.id + '/' + b.id);
        if (da === db) equal(a.components[k].count, b.components[k].count, 'same component shift same count ' + label);
      }
      if (a.b_percent <= b.b_percent && a.c_percent <= b.c_percent) {
        for (let q = 0; q < 3; q++) check(a.claims[q].count <= b.claims[q].count, 'paired power monotonicity ' + label);
        check(a.any_claim.count <= b.any_claim.count && a.all_claims.count <= b.all_claims.count, 'family power monotonicity ' + label);
      }
    }
  }
  // Threshold-order implications use identical draws, not independent approximations.
  for (const a of v.methods) for (const b of v.methods) {
    const ca = method(a.id).critical, cb = method(b.id).critical;
    for (const [sa, sb] of [[a.global, b.global], ...a.power.map((p, k) => [p, b.power[k]])]) {
      for (let k = 0; k < 6; k++) if (ca[k] <= cb[k]) check(sa.components[k].count >= sb.components[k].count, 'component critical nesting');
      for (let q = 0; q < 3; q++) if (ca[2 * q] <= cb[2 * q] && ca[2 * q + 1] <= cb[2 * q + 1]) check(sa.claims[q].count >= sb.claims[q].count, 'claim critical nesting');
      if (ca.every((c, k) => c <= cb[k])) check(sa.any_claim.count >= sb.any_claim.count && sa.all_claims.count >= sb.all_claims.count, 'family critical nesting');
    }
  }
}
equal(r.gates.map(x => x.method), d.method_ids, 'gate methods');
for (const g of r.gates) {
  const cells = [];
  for (const v of r.validation) {
    const m = v.methods.find(x => x.id === g.method);
    cells.push({scenario:v.scenario, null_case:'global', upper:m.global.any_claim.hi});
    for (const b of m.boundaries) cells.push({scenario:v.scenario, null_case:b.id, upper:b.any_false_claim.hi});
  }
  equal(g.cells, 72, 'gate cell count');
  equal(g.cells, cells.length, 'gate exact scenario set');
  const failed = cells.filter(x => x.upper > .06);
  equal(g.failed, failed, 'all failing cells preserved ' + g.method);
  equal(g.pass, failed.length === 0, 'gate truth ' + g.method);
  let worst = cells[0];
  for (const c of cells.slice(1)) if (c.upper >= worst.upper) worst = c;
  equal(g.worst, worst, 'worst gate cell ' + g.method);
}

// Full dense quadratic form: intentionally different from the analyzer's banded loops.
function dense(values, times) {
  const n = values.length, center = avg(values);
  let quadratic = 0;
  for (let a = 0; a < n; a++) for (let b = 0; b < n; b++) {
    const weight = Math.max(0, 1 - Math.abs(times[a] - times[b]) / 5);
    quadratic += (values[a] - center) * weight * (values[b] - center);
  }
  check(quadratic > 0 && Number.isFinite(quadratic), 'positive dense HAC');
  const se = Math.sqrt(quadratic / (n * (n - 1)));
  return {mean:center, se, score:center / se};
}
const day = x => Date.parse(x + 'T00:00:00Z'), week = 604800000;
for (let q = 0; q < 3; q++) {
  const saved = r.historical[q], observations = h.predictions.filter(x => x.outcome === keys[q]);
  equal(saved.outcome, keys[q], 'historical outcome');
  equal(saved.n, observations.length, 'historical supported count');
  equal(saved.n, 65, 'historical 65');
  const e = observations.map(x => [Math.abs(x.actual), Math.abs(x.actual - x.baseline), Math.abs(x.actual - x.hash)]);
  const mae = [0, 1, 2].map(k => avg(e.map(x => x[k])));
  for (const [field, k] of [['zero_mae', 0], ['btc_mae', 1], ['hash_mae', 2]]) close(saved[field], mae[k], 'historical ' + field);
  close(r.zero_mae_scale[q], h.outcomes.find(x => x.outcome === keys[q]).zero.mae, 'fixed M0 scale', 0);
  const times = observations.map(x => (day(x.target) - day(h.first_test)) / week);
  for (let k = 0; k < 2; k++) {
    const base = k === 0 ? 1 : 0, stat = dense(e.map(x => x[base] - x[2]), times);
    equal(saved.components[k].name, names[2 * q + k], 'historical component label');
    for (const field of ['mean', 'se', 'score']) close(saved.components[k][field], stat[field], 'historical dense HAC ' + field);
    close(saved.components[k].relative_improvement, stat.mean / mae[base], 'historical relative improvement');
  }
  for (const c of saved.diagnostic_claims) equal(c.reject, saved.components.every((s, k) => s.score > method(c.method).critical[2 * q + k]), 'historical diagnostic claim');
  equal(saved.inferential_status, 'DESCRIPTIVE_ONLY_65_VS_40_SUPPORT_AND_FROZEN_VINTAGE', 'no prospective inference');
}

// Reconstruct the historical pools and independently check audit vectors' membership.
const historicalDates = [...new Set(h.predictions.map(x => x.target))].sort();
const poolRows = {all:[], backfill:[], exporter:[]};
for (const target of historicalDates) {
  const predictions = keys.map(k => h.predictions.find(x => x.target === target && x.outcome === k));
  check(predictions.every(Boolean), 'complete historical market vector');
  const values = predictions.flatMap(x => [Math.abs(x.actual - x.baseline) - Math.abs(x.actual - x.hash), Math.abs(x.actual) - Math.abs(x.actual - x.hash)]);
  const group = predictions[0].regime === 'backfill' ? 'backfill' : 'exporter';
  poolRows.all.push(values); poolRows[group].push(values);
}
equal(r.pools, {all:{calendar:74, support:65}, backfill:{calendar:40, support:36}, exporter:{calendar:34, support:29}}, 'calendar pools');
const centeredPools = Object.fromEntries(Object.entries(poolRows).map(([name, rows]) => {
  const mu = names.map((_, k) => avg(rows.map(x => x[k])));
  return [name, rows.map(x => x.map((v, k) => v - mu[k]))];
}));
equal(r.audit_samples.length, 24, 'first/last samples for 12 scenarios');
const seen = new Set();
for (const a of r.audit_samples) {
  const configs = a.phase === 'calibration' ? d.calibration : a.phase === 'validation' ? d.validation : null;
  check(configs !== null, 'audit phase');
  const scenario = configs.scenarios.find(x => x.id === a.scenario);
  check(!!scenario && [1, configs.accepted_each].includes(a.accepted_index), 'audit scenario and first/last');
  const label = a.phase + '/' + a.scenario + '/' + a.accepted_index;
  check(!seen.has(label), 'unique audit sample'); seen.add(label);
  check(a.times.length === 40 && a.values.length === 40 && a.stats.length === 6, 'audit dimensions');
  check(a.times.every((t, i) => Number.isInteger(t) && t >= 0 && t < 46 && (i === 0 || t > a.times[i - 1])), 'audit calendar positions');
  check(a.values.every(row => row.length === 6 && row.every(Number.isFinite)), 'audit finite six-vector');
  for (let i = 0; i < 40; i++) {
    const pool = scenario.pool === 'splice' ? (a.times[i] < 23 ? 'backfill' : 'exporter') : scenario.pool;
    const scale = scenario.scale_last_half && a.times[i] >= 23 ? scenario.scale_last_half : 1;
    check(centeredPools[pool].some(row => row.every((x, k) => Math.abs(x * scale - a.values[i][k]) <= 1e-10 * Math.max(1, Math.abs(x * scale)))), 'audit vector is centered source data ' + label);
  }
  for (let k = 0; k < 6; k++) {
    const computed = dense(a.values.map(x => x[k]), a.times);
    for (const field of ['mean', 'se', 'score']) close(a.stats[k][field], computed[field], 'audit dense HAC ' + label + '/' + k + '/' + field);
  }
}

// Independent normal integration via composite Simpson; no analyzer CDF polynomial.
function normalCDF(x) {
  const n = 2048, step = Math.abs(x) / n, density = t => Math.exp(-t * t / 2) / Math.sqrt(2 * Math.PI);
  let integral = density(0) + density(Math.abs(x));
  for (let i = 1; i < n; i++) integral += (i % 2 ? 4 : 2) * density(i * step);
  integral *= step / 3;
  return .5 + Math.sign(x) * integral;
}
const nc = r.negative_control, alpha = d.family_alpha;
const marketTail = -Math.expm1(Math.log1p(-alpha) / 3), componentTail = Math.sqrt(marketTail);
close(nc.alpha, alpha, 'counterexample alpha', 0);
close(nc.component_tail, componentTail, 'counterexample component tail');
close(nc.global_null_false_claim, -Math.expm1(3 * Math.log1p(-componentTail * componentTail)), 'counterexample global-null error');
close(nc.global_null_false_claim, alpha, 'counterexample global-null exact calibration');
close(nc.boundary_false_claim, -Math.expm1(3 * Math.log1p(-componentTail)), 'counterexample partial-null error');
check(nc.boundary_false_claim > alpha, 'counterexample breaks strong control');
close(normalCDF(nc.naive_global_null_critical), 1 - componentTail, 'independent normal CDF at naive threshold', 2e-7);
close(normalCDF(nc.normal_iut_critical), 1 - alpha / 3, 'independent normal CDF at IUT threshold', 2e-7);
equal(r.interpretation.total_calibration, d.calibration.accepted_each * d.calibration.scenarios.length, 'total calibration');
equal(r.interpretation.total_validation, d.validation.accepted_each * d.validation.scenarios.length, 'total validation');
console.log('PASS CP54k independent verification: ' + checks + ' checks; ' + intervals + ' binomial intervals; 144 audit and 6 historical dense-HAC comparisons; no production');
