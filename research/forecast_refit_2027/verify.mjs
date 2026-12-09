// Independent CP54l verifier: batch Householder QR and dense calendar HAC.
// No import from analyze.mjs; Node.js 22+, standard library, CPU binary64.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {dirname, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const here = dirname(fileURLToPath(import.meta.url)), root = resolve(here, '../..');
const design = JSON.parse(readFileSync(resolve(here, 'design.json'), 'utf8'));
const result = JSON.parse(readFileSync(resolve(here, 'result.json'), 'utf8'));
const auditBytes = readFileSync(resolve(here, 'audit_paths.json'));
const audit = JSON.parse(auditBytes);
let checks = 0;
function assert(condition, message) { checks++; if (!condition) throw Error(message); }
function close(a, b, label, tolerance = 1e-8) { assert(Number.isFinite(a) && Number.isFinite(b) && Math.abs(a - b) <= tolerance * Math.max(1, Math.abs(a), Math.abs(b)), label); }
const sum = values => values.reduce((a, b) => a + b, 0);
const mean = values => sum(values) / values.length;
const dot = (a, b) => sum(a.map((x, i) => x * b[i]));
const hash = (algorithm, bytes) => createHash(algorithm).update(bytes).digest('hex');
assert(hash('sha256', auditBytes) === result.audit_file.sha256, 'audit byte hash');
const sources = {};
for (const input of design.inputs) {
  const bytes = readFileSync(resolve(root, input.path));
  assert(createHash('sha1').update('blob ' + bytes.length + '\0').update(bytes).digest('hex') === input.git_blob, 'input blob ' + input.id);
  if (input.sha256) assert(hash('sha256', bytes) === input.sha256, 'input SHA256 ' + input.id);
  sources[input.id] = bytes.toString('utf8');
}

// QR acts on the rectangular data matrix, independently of normal equations.
function batchLeastSquares(x, response) {
  const a = x.map(row => row.slice()), b = response.slice(), n = a.length, p = a[0].length;
  for (let k = 0; k < p; k++) {
    const norm = Math.hypot(...a.slice(k).map(row => row[k]));
    assert(norm > 1e-10, 'QR nonzero column');
    const target = a[k][k] >= 0 ? -norm : norm;
    const v = a.slice(k).map(row => row[k]); v[0] -= target;
    const vv = dot(v, v);
    assert(vv > 0, 'QR reflector');
    for (let j = k; j < p; j++) {
      const scale = 2 * sum(v.map((value, i) => value * a[k + i][j])) / vv;
      for (let i = 0; i < v.length; i++) a[k + i][j] -= scale * v[i];
    }
    const scale = 2 * sum(v.map((value, i) => value * b[k + i])) / vv;
    for (let i = 0; i < v.length; i++) b[k + i] -= scale * v[i];
  }
  const coefficient = Array(p).fill(0);
  for (let k = p - 1; k >= 0; k--) coefficient[k] = (b[k] - sum(coefficient.slice(k + 1).map((value, j) => value * a[k][k + 1 + j]))) / a[k][k];
  return coefficient;
}

function denseHac(values, positions) {
  const n = values.length, average = mean(values), deviation = values.map(x => x - average);
  let meat = 0;
  for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) meat += deviation[i] * deviation[j] * Math.max(0, 1 - Math.abs(positions[i] - positions[j]) / 5);
  if (!(meat > 0)) return null;
  const se = Math.sqrt(meat / (n * (n - 1)));
  return {mean: average, se, statistic: average / se};
}

const prior = JSON.parse(sources.historical_forecasts), claim = JSON.parse(sources.claim_critical_values);
const keys = design.outcomes;
const lines = sources.weekly_changes.trimEnd().split(/\r?\n/), header = lines.shift().split(',');
const rows = lines.map(line => Object.fromEntries(line.split(',').map((value, j) => [header[j], value])));
const number = (row, key) => row && row[key] !== '' && row[key] != null && Number.isFinite(Number(row[key])) ? Number(row[key]) : null;
const mask = rows.map((row, i) => i >= 2 && keys.every(key => number(row, key) !== null && number(rows[i - 2], key) !== null) &&
  ['btc_usd_log_pp', 'hashrate_eh_s_log_pp'].every(key => number(rows[i - 2], key) !== null) &&
  ['h100_regime', 'a100_regime'].every(key => row[key] && row[key] === rows[i - 2][key]));
const eligible = mask.flatMap((value, i) => value ? [i] : []);
const observed = rows.map(row => keys.map(key => number(row, key)));
const price = rows.map((row, i) => i >= 2 ? number(rows[i - 2], 'btc_usd_log_pp') ?? 0 : 0);
const hashes = rows.map((row, i) => i >= 2 ? number(rows[i - 2], 'hashrate_eh_s_log_pp') ?? 0 : 0);
const first = rows.findIndex(row => row.week_ending === prior.first_test), last = rows.findIndex(row => row.week_ending === prior.last_test);
const training = target => eligible.filter(i => i <= target - 2);
const targets = eligible.filter(i => training(i).length >= 52);
assert(rows.length === 130 && eligible.length === 118 && targets.length === 65, 'fixed source dimensions');
const coefficient = keys.map((key, j) => batchLeastSquares(eligible.map(i => [1, observed[i - 2][j], price[i]]), eligible.map(i => observed[i][j])));
const residuals = eligible.map(i => keys.map((key, j) => observed[i][j] - dot(coefficient[j], [1, observed[i - 2][j], price[i]])));
const residualMeans = keys.map((key, j) => mean(residuals.map(row => row[j])));
const innovation = residuals.map(row => row.map((value, j) => value - residualMeans[j]));
const scale = keys.map((key, j) => Math.sqrt(mean(innovation.map(row => row[j] ** 2))));
const hashMean = mean(eligible.map(i => hashes[i]));
const hashSd = Math.sqrt(mean(eligible.map(i => (hashes[i] - hashMean) ** 2)));
close(hashMean, result.generator.hash_mean, 'hash mean'); close(hashSd, result.generator.hash_sd, 'hash SD');
for (let j = 0; j < 3; j++) {
  close(scale[j], result.generator.innovation_sd[j], 'innovation scale');
  close(residualMeans[j], result.generator.residual_means[j], 'innovation centering');
  for (let k = 0; k < 3; k++) close(coefficient[j][k], result.generator.coefficients[j][k], 'independent generator coefficient');
}

function checkWilson(node) {
  if (!node || typeof node !== 'object') return;
  if (['count', 'n', 'rate', 'lo', 'hi'].every(key => Object.hasOwn(node, key))) {
    const k = node.count, n = node.n, z = 1.95996398454, p = k / n;
    assert(Number.isInteger(k) && Number.isInteger(n) && n > 0 && k >= 0 && k <= n, 'binomial dimensions');
    const denominator = 1 + z * z / n, center = (p + z * z / (2 * n)) / denominator;
    const half = z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denominator;
    close(node.rate, p, 'rate'); close(node.lo, Math.max(0, center - half), 'Wilson lower'); close(node.hi, Math.min(1, center + half), 'Wilson upper');
  }
  for (const child of Object.values(node)) checkWilson(child);
}
checkWilson(result);

function checkFrequencyDenominators(node, expected) {
  if (!node || typeof node !== 'object') return;
  if (['count', 'n', 'rate', 'lo', 'hi'].every(key => Object.hasOwn(node, key))) assert(node.n === expected, 'every frequency uses all predeclared path replicates');
  for (const child of Object.values(node)) checkFrequencyDenominators(child, expected);
}

assert(result.total_simulated_paths === design.scenarios.length * design.replicates_per_scenario, 'simulation count');
assert(result.scenarios.length === 10 && result.audit_file.paths === 20 && audit.scenarios.length === 10, 'declared scenarios and audit paths');
assert(JSON.stringify(result.methods.map(method => method.id)) === JSON.stringify(design.method_ids), 'predeclared method order');
for (let m = 0; m < result.methods.length; m++) {
  const method = result.methods[m], fixed = claim.methods.find(row => row.id === method.id);
  assert(fixed && design.method_ids.includes(method.id), 'predeclared method');
  for (let k = 0; k < 6; k++) close(method.critical[k], fixed.critical[k], 'fixed CP54k critical');
}
const early = targets.filter(i => i >= first && i <= first + 45), late = targets.filter(i => i >= last - 45 && i <= last);
assert(early.length === 42 && late.length === 37, '42/37 support');
assert(JSON.stringify(result.windows[0].used) === JSON.stringify(early.slice(0, 40)), 'early first40');
assert(JSON.stringify(result.windows[1].used) === JSON.stringify(late), 'late descriptive37');
assert(!result.windows[1].testable && result.windows[1].status === 'WITHHOLD_SUPPORT_BELOW_40', 'late withholding');

for (const scenario of result.scenarios) {
  const specification = design.scenarios.find(row => row.id === scenario.id);
  assert(specification && scenario.replicates === 1000 && scenario.seed === specification.seed, 'scenario specification');
  checkFrequencyDenominators(scenario, scenario.replicates);
  for (const window of scenario.windows) {
    const n = scenario.replicates;
    assert(JSON.stringify(window.methods.map(method => method.id)) === JSON.stringify(result.methods.map(method => method.id)), 'window method id/order');
    for (let m = 0; m < window.methods.length; m++) {
      assert(window.methods[m].critical.length === 6, 'window six-component critical array');
      for (let k = 0; k < 6; k++) close(window.methods[m].critical[k], result.methods[m].critical[k], 'window critical equals fixed method');
    }
    for (const series of window.per_series) {
      for (const metric of Object.values(series.metrics)) {
        assert(metric.n === n, 'metric replicate count');
        close(metric.mean, metric.sum / metric.n, 'metric mean');
        const variance = Math.max(0, (metric.sum_squares - metric.sum * metric.sum / metric.n) / (metric.n - 1));
        close(metric.path_sd, Math.sqrt(variance), 'path SD'); close(metric.mc_se, Math.sqrt(variance / metric.n), 'MC SE');
      }
      close(series.metrics.mean_b.mean, series.metrics.baseline_mae.mean - series.metrics.hash_mae.mean, 'mean B algebra');
      close(series.metrics.mean_c.mean, series.metrics.zero_mae.mean - series.metrics.hash_mae.mean, 'mean C algebra');
      assert(series.degenerate >= 0 && series.degenerate <= n, 'degenerate denominator');
    }
    for (const method of window.methods) {
      if (!window.testable) {
        assert(method.any_market === null && method.all_markets === null && method.per_series.every(x => x.b === null && x.c === null && x.conjunction === null && x.withheld === n), 'no inference on37');
      } else {
        const counts = method.per_series.map(x => x.conjunction.count);
        assert(method.any_market.count >= Math.max(...counts) && method.any_market.count <= Math.min(n, sum(counts)), 'any-market bounds');
        assert(method.all_markets.count <= Math.min(...counts), 'all-market bound');
        for (let j = 0; j < 3; j++) {
          const series = method.per_series[j];
          assert(series.conjunction.count <= Math.min(series.b.count, series.c.count), 'IUT intersection bound');
          assert(series.conjunction.count >= Math.max(0, series.b.count + series.c.count - n), 'IUT Frechet bound');
          assert(series.withheld === window.per_series[j].degenerate && series.b.count + series.withheld <= n && series.c.count + series.withheld <= n, 'withheld stays in denominator');
        }
      }
    }
    if (window.testable) for (const easier of window.methods) for (const harder of window.methods) if (easier.critical.every((c, i) => c <= harder.critical[i])) {
      for (let j = 0; j < 3; j++) for (const comparison of ['b', 'c', 'conjunction']) assert(easier.per_series[j][comparison].count >= harder.per_series[j][comparison].count, 'critical-value monotonicity');
    }
  }
}

let historicalValues = 0, auditPredictions = 0, recursionValues = 0, auditedConjunctions = 0;
for (const target of targets) {
  const tr = training(target);
  for (let j = 0; j < 3; j++) {
    const original = prior.predictions.find(row => row.target === rows[target].week_ending && row.outcome === keys[j]);
    assert(original && original.train_n === tr.length && original.train_end === rows[tr.at(-1)].week_ending, 'historical cutoff');
    for (const width of [3, 4]) {
      const coeff = batchLeastSquares(tr.map(i => [1, observed[i - 2][j], price[i], hashes[i]].slice(0, width)), tr.map(i => observed[i][j]));
      close(dot(coeff, [1, observed[target - 2][j], price[target], hashes[target]].slice(0, width)), width === 3 ? original.baseline : original.hash, 'historical QR prediction', 1e-7);
      historicalValues++;
    }
  }
}

for (const auditScenario of audit.scenarios) {
  const specification = design.scenarios.find(row => row.id === auditScenario.id);
  const summary = result.scenarios.find(row => row.id === auditScenario.id);
  assert(specification && summary && auditScenario.paths.length === 2, 'audit scenario match');
  assert(auditScenario.paths[0].replicate === 0 && auditScenario.paths[1].replicate === 999, 'predeclared audit selection');
  let state = specification.seed >>> 0;
  const draw = () => { state ^= state << 13; state ^= state >>> 17; state ^= state << 5; return (state >>> 0) / 4294967296; };
  const selectedIndices = new Map();
  for (let replicate = 0; replicate < design.replicates_per_scenario; replicate++) {
    const sequence = [];
    while (sequence.length < 128) {
      const start = Math.floor(draw() * innovation.length);
      for (let j = 0; j < specification.innovation_block && sequence.length < 128; j++) sequence.push((start + j) % innovation.length);
    }
    if (replicate === 0 || replicate === 999) selectedIndices.set(replicate, sequence);
  }
  const auditCounts = result.methods.map(() => Array(3).fill(0));
  for (const path of auditScenario.paths) {
    assert(path.y.length === 130 && path.predictions.length === 65 && path.draw_indices.length === 128, 'audit path dimensions');
    assert(JSON.stringify(path.draw_indices) === JSON.stringify(selectedIndices.get(path.replicate)), 'seeded innovation draws');
    for (let i = 0; i < 2; i++) for (let j = 0; j < 3; j++) close(path.y[i][j], observed[i][j] ?? 0, 'fixed starting value');
    for (let i = 2; i < rows.length; i++) for (let j = 0; j < 3; j++) {
      const strength = specification.reverse_at_first_target && i >= first ? -specification.signal_strength : specification.signal_strength;
      const expected = dot(coefficient[j], [1, path.y[i - 2][j], price[i]]) + strength * scale[j] * (hashes[i] - hashMean) / hashSd + innovation[path.draw_indices[i - 2]][j];
      close(path.y[i][j], expected, 'independent synthetic recursion', 1e-7); recursionValues++;
    }
    for (let t = 0; t < targets.length; t++) {
      const target = targets[t], saved = path.predictions[t], tr = training(target);
      assert(saved.target_index === target && saved.feature_index === target - 2 && saved.train_n === tr.length && saved.train_end_index === tr.at(-1) && tr.at(-1) <= target - 2, 'audit training cutoff');
      for (let j = 0; j < 3; j++) for (const width of [3, 4]) {
        const coeff = batchLeastSquares(tr.map(i => [1, path.y[i - 2][j], price[i], hashes[i]].slice(0, width)), tr.map(i => path.y[i][j]));
        const prediction = dot(coeff, [1, path.y[target - 2][j], price[target], hashes[target]].slice(0, width));
        close(prediction, width === 3 ? saved.baseline[j] : saved.hash[j], 'audit QR prediction', 1e-7); auditPredictions++;
      }
    }
    const evaluation = path.predictions.filter(row => early.slice(0, 40).includes(row.target_index));
    assert(evaluation.length === 40, 'audit first40');
    for (let j = 0; j < 3; j++) {
      const errors = evaluation.map(row => [Math.abs(path.y[row.target_index][j]), Math.abs(path.y[row.target_index][j] - row.baseline[j]), Math.abs(path.y[row.target_index][j] - row.hash[j])]);
      const positions = evaluation.map(row => row.target_index);
      const stats = [denseHac(errors.map(x => x[1] - x[2]), positions), denseHac(errors.map(x => x[0] - x[2]), positions)];
      for (let m = 0; m < result.methods.length; m++) {
        const critical = result.methods[m].critical;
        const selected = stats.every((statistic, k) => statistic && statistic.statistic > critical[2 * j + k]);
        auditCounts[m][j] += +selected; auditedConjunctions++;
      }
    }
  }
  for (let m = 0; m < result.methods.length; m++) for (let j = 0; j < 3; j++) {
    const total = summary.windows[0].methods[m].per_series[j].conjunction.count;
    assert(total >= auditCounts[m][j] && total <= auditCounts[m][j] + 998, 'audit conjunction included in overall count');
  }
}
assert(historicalValues === 390 && auditPredictions === 7800 && recursionValues === 7680 && auditedConjunctions === 120, 'independent audit totals');
assert(result.production_enabled === false && result.production_forecasts === 0 && result.new_market_observations === 0, 'no production or new observations');
console.log('PASS CP54l independent verification: ' + checks + ' assertions; 390 historical QR values, 7800 audited QR predictions, 7680 recursive values, 120 audited conjunctions; late37 withheld');
