// CP54l: fixed conditional structural simulations. Node.js 22+, CPU binary64, stdlib.
import {readFileSync, writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {dirname, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, '../..');
const requireCondition = (condition, message) => { if (!condition) throw Error(message); };
const sum = values => values.reduce((a, b) => a + b, 0);
const mean = values => sum(values) / values.length;
const dot = (a, b) => sum(a.map((value, i) => value * b[i]));
const sha256 = bytes => createHash('sha256').update(bytes).digest('hex');
const round = value => typeof value === 'number' ? Number(value.toFixed(12)) :
  Array.isArray(value) ? value.map(round) : value && typeof value === 'object' ?
    Object.fromEntries(Object.entries(value).map(([key, child]) => [key, round(child)])) : value;

function rng(seed) {
  let state = seed >>> 0;
  requireCondition(state !== 0, 'nonzero seed required');
  return () => {
    state ^= state << 13; state ^= state >>> 17; state ^= state << 5;
    return (state >>> 0) / 4294967296;
  };
}

function wilson(count, n) {
  const z = 1.95996398454;
  const rate = count / n;
  const denominator = 1 + z * z / n;
  const center = (rate + z * z / (2 * n)) / denominator;
  const half = z * Math.sqrt(rate * (1 - rate) / n + z * z / (4 * n * n)) / denominator;
  return {count, n, rate, lo: Math.max(0, center - half), hi: Math.min(1, center + half)};
}

function emptyFit() {
  return {xx: Array.from({length: 4}, () => Array(4).fill(0)), xy: Array(4).fill(0)};
}

function addRow(fit, x, y) {
  for (let i = 0; i < 4; i++) {
    fit.xy[i] += x[i] * y;
    for (let j = 0; j < 4; j++) fit.xx[i][j] += x[i] * x[j];
  }
}

function solve(fit, width) {
  const matrix = fit.xx.slice(0, width).map((row, i) => [...row.slice(0, width), fit.xy[i]]);
  for (let i = 0; i < width; i++) {
    let pivot = i;
    for (let j = i + 1; j < width; j++) if (Math.abs(matrix[j][i]) > Math.abs(matrix[pivot][i])) pivot = j;
    [matrix[i], matrix[pivot]] = [matrix[pivot], matrix[i]];
    const diagonal = matrix[i][i];
    requireCondition(Math.abs(diagonal) > 1e-10, 'singular OLS fit');
    for (let k = i; k <= width; k++) matrix[i][k] /= diagonal;
    for (let j = 0; j < width; j++) if (j !== i) {
      const multiplier = matrix[j][i];
      for (let k = i; k <= width; k++) matrix[j][k] -= multiplier * matrix[i][k];
    }
  }
  return matrix.map(row => row[width]);
}

function hac(values, indices) {
  const n = values.length;
  requireCondition(n >= 2 && n === indices.length, 'HAC dimensions');
  const average = mean(values);
  const centered = values.map(value => value - average);
  let meat = sum(centered.map(value => value * value));
  for (let i = 1; i < n; i++) for (let j = i - 1; j >= 0; j--) {
    const lag = indices[i] - indices[j];
    requireCondition(Number.isInteger(lag) && lag > 0, 'strict calendar ordering');
    if (lag > 4) break;
    meat += 2 * (1 - lag / 5) * centered[i] * centered[j];
  }
  if (!(meat > 0) || !Number.isFinite(meat)) return null;
  const se = Math.sqrt(meat / (n * (n - 1)));
  return {mean: average, se, statistic: average / se};
}

function moments() { return {n: 0, sum: 0, sum_squares: 0}; }
function appendMoment(moment, value) {
  requireCondition(Number.isFinite(value), 'finite path metric');
  moment.n++; moment.sum += value; moment.sum_squares += value * value;
}
function finishMoment(moment) {
  const average = moment.sum / moment.n;
  const variance = Math.max(0, (moment.sum_squares - moment.sum * moment.sum / moment.n) / (moment.n - 1));
  return {...moment, mean: average, path_sd: Math.sqrt(variance), mc_se: Math.sqrt(variance / moment.n)};
}

function analyze(design, sources) {
  const prior = JSON.parse(sources.historical_forecasts);
  const claim = JSON.parse(sources.claim_critical_values);
  const reference = JSON.parse(sources.coefficient_reference);
  const keys = design.outcomes;
  requireCondition(keys.length === 3 && prior.outcomes.every((item, i) => item.outcome === keys[i]), 'outcome order');
  const methods = design.method_ids.map(id => {
    const found = claim.methods.find(method => method.id === id);
    requireCondition(found && Array.isArray(found.critical) && found.critical.length === 6 && found.critical.every(x => x > 0 && Number.isFinite(x)), 'CP54k critical values: ' + id);
    return {id, critical: found.critical};
  });
  const lines = sources.weekly_changes.trimEnd().split(/\r?\n/);
  const header = lines.shift().split(',');
  const week = 604800000;
  const time = date => Date.parse(date + 'T00:00:00Z');
  const rows = lines.map((line, i) => {
    const fields = line.split(',');
    requireCondition(fields.length === header.length, 'CSV column count');
    const row = Object.fromEntries(header.map((key, j) => [key, fields[j]]));
    requireCondition(time(row.week_ending) === time('2024-06-09') + i * week, 'CP36 weekly calendar');
    return row;
  });
  requireCondition(rows.length === 130, 'CP36 row count');
  const value = (row, key) => row && row[key] !== '' && row[key] != null && Number.isFinite(Number(row[key])) ? Number(row[key]) : null;
  const eligible = rows.map((row, i) => i >= 2 && keys.every(key => value(row, key) !== null && value(rows[i - 2], key) !== null) &&
    ['btc_usd_log_pp', 'hashrate_eh_s_log_pp'].every(key => value(rows[i - 2], key) !== null) &&
    ['h100_regime', 'a100_regime'].every(key => row[key] && row[key] === rows[i - 2][key]));
  const eligibleIndices = rows.flatMap((row, i) => eligible[i] ? [i] : []);
  requireCondition(eligibleIndices.length === 118, '118 common eligible rows');
  const dates = rows.map(row => row.week_ending);
  const observed = rows.map(row => keys.map(key => value(row, key)));
  const price = rows.map((row, i) => i < 2 ? 0 : value(rows[i - 2], 'btc_usd_log_pp') ?? 0);
  const hash = rows.map((row, i) => i < 2 ? 0 : value(rows[i - 2], 'hashrate_eh_s_log_pp') ?? 0);
  const first = dates.indexOf(prior.first_test), last = dates.indexOf(prior.last_test);
  requireCondition(first >= 2 && last === 129, 'forecast span');

  const coefficients = keys.map((key, j) => {
    const fit = emptyFit();
    for (const i of eligibleIndices) addRow(fit, [1, observed[i - 2][j], price[i], hash[i]], observed[i][j]);
    return solve(fit, 3);
  });
  for (let j = 0; j < 3; j++) {
    requireCondition(Math.abs(coefficients[j][1]) < 1, 'stable generator AR2');
    for (let k = 0; k < 3; k++) requireCondition(Math.abs(coefficients[j][k] - reference.refit.coefficients[j][k]) < 1e-8, 'CP54i coefficient match');
  }
  const residuals = eligibleIndices.map(i => keys.map((key, j) => observed[i][j] - dot(coefficients[j], [1, observed[i - 2][j], price[i]])));
  const residualMeans = keys.map((key, j) => mean(residuals.map(row => row[j])));
  const innovations = residuals.map(row => row.map((v, j) => v - residualMeans[j]));
  const innovationSd = keys.map((key, j) => Math.sqrt(mean(innovations.map(row => row[j] * row[j]))));
  const hashMean = mean(eligibleIndices.map(i => hash[i]));
  const hashSd = Math.sqrt(mean(eligibleIndices.map(i => (hash[i] - hashMean) ** 2)));
  requireCondition(hashSd > 0 && innovationSd.every(x => x > 0), 'positive generator scales');
  const standardizedHash = hash.map(x => (x - hashMean) / hashSd);

  function replay(y) {
    const fits = keys.map(emptyFit), predictions = [];
    let trainN = 0, trainEnd = null;
    for (let i = 2; i < rows.length; i++) {
      const k = i - 2;
      if (k >= 2 && eligible[k]) {
        for (let j = 0; j < 3; j++) addRow(fits[j], [1, y[k - 2][j], price[k], hash[k]], y[k][j]);
        trainN++; trainEnd = k;
      }
      if (!eligible[i] || trainN < 52) continue;
      const baseline = [], full = [];
      for (let j = 0; j < 3; j++) {
        const x = [1, y[i - 2][j], price[i], hash[i]];
        baseline.push(dot(solve(fits[j], 3), x));
        full.push(dot(solve(fits[j], 4), x));
      }
      requireCondition(trainEnd <= i - 2, 'no future training targets');
      predictions.push({target_index: i, feature_index: i - 2, train_n: trainN, train_end_index: trainEnd, baseline, hash: full});
    }
    requireCondition(predictions.length === 65, '65 fixed evaluation targets');
    return predictions;
  }

  const historicalPredictions = replay(observed);
  let historicalChecks = 0;
  for (const prediction of historicalPredictions) for (let j = 0; j < 3; j++) {
    const original = prior.predictions.find(row => row.target === dates[prediction.target_index] && row.outcome === keys[j]);
    requireCondition(original && original.train_n === prediction.train_n && original.train_end === dates[prediction.train_end_index], 'CP54h training match');
    requireCondition(Math.abs(original.baseline - prediction.baseline[j]) < 1e-7 && Math.abs(original.hash - prediction.hash[j]) < 1e-7, 'CP54h historical prediction match');
    historicalChecks += 2;
  }

  const windows = [{id: 'early46', lo: first, hi: first + 45}, {id: 'late46', lo: last - 45, hi: last}].map(window => {
    const supported = historicalPredictions.filter(row => row.target_index >= window.lo && row.target_index <= window.hi).map(row => row.target_index);
    const testable = supported.length >= 40;
    return {...window, first: dates[window.lo], last: dates[window.hi], calendar_slots: 46, supported: supported.length,
      used: testable ? supported.slice(0, 40) : supported, testable,
      status: testable ? 'CONDITIONAL_DIAGNOSTIC_ONLY' : 'WITHHOLD_SUPPORT_BELOW_40'};
  });
  requireCondition(windows[0].supported === 42 && windows[0].used.length === 40 && windows[1].supported === 37 && !windows[1].testable, 'window support gates');
  const fixture = [1, -2, 3, 1, -1], fixtureTimes = [0, 1, 4, 5, 9], fixtureMean = mean(fixture);
  let denseMeat = 0;
  for (let i = 0; i < fixture.length; i++) for (let j = 0; j < fixture.length; j++) denseMeat +=
    (fixture[i] - fixtureMean) * (fixture[j] - fixtureMean) * Math.max(0, 1 - Math.abs(fixtureTimes[i] - fixtureTimes[j]) / 5);
  requireCondition(Math.abs(hac(fixture, fixtureTimes).se - Math.sqrt(denseMeat / 20)) < 1e-12, 'dense HAC fixture');
  requireCondition(Math.abs(hac(fixture.map(x => x + 9), fixtureTimes).se - hac(fixture, fixtureTimes).se) < 1e-12 && hac([0, 0], [0, 1]) === null, 'HAC invariance/degeneracy');

  const metricNames = ['zero_mae', 'baseline_mae', 'hash_mae', 'mean_b', 'mean_c', 'relative_b', 'relative_c'];
  const scenarios = [], auditScenarios = [];
  const replicates = design.replicates_per_scenario;
  for (const scenario of design.scenarios) {
    const random = rng(scenario.seed), audits = [];
    const accumulators = windows.map(window => ({
      window,
      series: keys.map(() => ({metrics: Object.fromEntries(metricNames.map(key => [key, moments()])), zero_best: 0, both_sample_means_positive: 0, degenerate: 0})),
      methods: methods.map(method => ({...method, per_series: keys.map(() => ({b: 0, c: 0, both: 0, withheld: 0})), any: 0, all: 0}))
    }));
    for (let replicate = 0; replicate < replicates; replicate++) {
      const draws = [];
      while (draws.length < 128) {
        const start = Math.floor(random() * innovations.length);
        for (let j = 0; j < scenario.innovation_block && draws.length < 128; j++) draws.push((start + j) % innovations.length);
      }
      const y = [observed[0].map(x => x ?? 0), observed[1].map(x => x ?? 0)];
      for (let i = 2; i < rows.length; i++) {
        const strength = scenario.reverse_at_first_target && i >= first ? -scenario.signal_strength : scenario.signal_strength;
        y.push(keys.map((key, j) => dot(coefficients[j], [1, y[i - 2][j], price[i]]) + strength * innovationSd[j] * standardizedHash[i] + innovations[draws[i - 2]][j]));
      }
      const predictions = replay(y);
      if (replicate === 0 || replicate === replicates - 1) audits.push({replicate, draw_indices: draws, y, predictions});
      for (const accumulator of accumulators) {
        const selected = predictions.filter(row => accumulator.window.used.includes(row.target_index));
        const indices = selected.map(row => row.target_index);
        requireCondition(selected.length === accumulator.window.used.length, 'fixed scenario support');
        const statistics = [];
        for (let j = 0; j < 3; j++) {
          const errors = selected.map(row => [Math.abs(y[row.target_index][j]), Math.abs(y[row.target_index][j] - row.baseline[j]), Math.abs(y[row.target_index][j] - row.hash[j])]);
          const maes = [0, 1, 2].map(k => mean(errors.map(row => row[k])));
          requireCondition(maes[0] > 0 && maes[1] > 0, 'positive relative-loss denominators');
          const differences = [maes[1] - maes[2], maes[0] - maes[2]];
          const values = [...maes, ...differences, differences[0] / maes[1], differences[1] / maes[0]];
          for (let k = 0; k < metricNames.length; k++) appendMoment(accumulator.series[j].metrics[metricNames[k]], values[k]);
          accumulator.series[j].zero_best += +(maes[0] <= maes[1] && maes[0] <= maes[2]);
          accumulator.series[j].both_sample_means_positive += +(differences[0] > 0 && differences[1] > 0);
          const pair = accumulator.window.testable ? [hac(errors.map(row => row[1] - row[2]), indices), hac(errors.map(row => row[0] - row[2]), indices)] : [null, null];
          if (accumulator.window.testable && pair.some(x => x === null)) accumulator.series[j].degenerate++;
          statistics.push(pair);
        }
        for (const method of accumulator.methods) {
          let any = false, all = true;
          for (let j = 0; j < 3; j++) {
            const pair = statistics[j], count = method.per_series[j];
            if (!accumulator.window.testable || pair.some(x => x === null)) { count.withheld++; all = false; continue; }
            const b = pair[0].statistic > method.critical[2 * j], c = pair[1].statistic > method.critical[2 * j + 1];
            count.b += +b; count.c += +c; count.both += +(b && c);
            any ||= b && c; all &&= b && c;
          }
          method.any += +any; method.all += +all;
        }
      }
    }
    scenarios.push({...scenario, replicates, windows: accumulators.map(accumulator => ({
      ...accumulator.window,
      per_series: keys.map((outcome, j) => ({outcome,
        metrics: Object.fromEntries(Object.entries(accumulator.series[j].metrics).map(([key, value]) => [key, finishMoment(value)])),
        zero_best: wilson(accumulator.series[j].zero_best, replicates),
        both_sample_means_positive: wilson(accumulator.series[j].both_sample_means_positive, replicates),
        degenerate: accumulator.series[j].degenerate})),
      methods: accumulator.methods.map(method => ({id: method.id, critical: method.critical,
        per_series: method.per_series.map((count, j) => ({outcome: keys[j], withheld: count.withheld,
          b: accumulator.window.testable ? wilson(count.b, replicates) : null,
          c: accumulator.window.testable ? wilson(count.c, replicates) : null,
          conjunction: accumulator.window.testable ? wilson(count.both, replicates) : null})),
        any_market: accumulator.window.testable ? wilson(method.any, replicates) : null,
        all_markets: accumulator.window.testable ? wilson(method.all, replicates) : null}))
    }))});
    auditScenarios.push({id: scenario.id, paths: audits});
  }
  const audit = round({schema_version: 1, checkpoint: '54l', role: 'fixed first and last simulation paths for independent verification', scenarios: auditScenarios});
  const auditBytes = JSON.stringify(audit) + '\n';
  const result = round({checkpoint: '54l', scope: 'CONDITIONAL_STRUCTURAL_REFIT_DIAGNOSTIC_ONLY',
    production_enabled: false, production_forecasts: 0, new_market_observations: 0,
    replicates_per_scenario: replicates, scenario_count: scenarios.length, total_simulated_paths: replicates * scenarios.length,
    calendar_rows: rows.length, eligible_rows: eligibleIndices.length, forecast_origins_per_path: historicalPredictions.length,
    methods, generator: {coefficients, residual_means: residualMeans, innovation_sd: innovationSd, innovation_vectors: innovations.length,
      hash_mean: hashMean, hash_sd: hashSd, coefficient_fit_uses_full_frozen_history: true, sign_reversal_date: prior.first_test},
    windows, scenarios, audit_file: {path: 'audit_paths.json', sha256: sha256(auditBytes), paths: auditScenarios.reduce((n, row) => n + row.paths.length, 0)},
    checks: {historical_prediction_values: historicalChecks, historical_cutoff_origins: historicalPredictions.length, generator_coefficient_values: 9,
      dense_hac_fixture: true, shift_invariant_hac: true, zero_variance_withheld: true,
      fixed_mask_support: true, late37_inference_withheld: true},
    interpretation: design.interpretation});
  return {result, auditBytes};
}

const mode = process.argv[2];
requireCondition(process.argv.length === 3 && ['--check', '--write', '--stdout'].includes(mode), 'use --check, --write or --stdout');
const design = JSON.parse(readFileSync(resolve(here, 'design.json'), 'utf8'));
const sources = {};
for (const input of design.inputs) {
  const bytes = readFileSync(resolve(root, input.path));
  const gitBlob = createHash('sha1').update('blob ' + bytes.length + '\0').update(bytes).digest('hex');
  requireCondition(gitBlob === input.git_blob, 'input git-blob pin: ' + input.path);
  if (input.sha256) requireCondition(sha256(bytes) === input.sha256, 'input SHA256 pin: ' + input.path);
  sources[input.id] = bytes.toString('utf8');
}
const {result, auditBytes} = analyze(design, sources);
const resultBytes = JSON.stringify(result, null, 2) + '\n';
if (mode === '--write') {
  writeFileSync(resolve(here, 'audit_paths.json'), auditBytes);
  writeFileSync(resolve(here, 'result.json'), resultBytes);
  console.log('SAVED CP54l: ' + result.total_simulated_paths + ' structural paths and ' + result.audit_file.paths + ' fixed audit paths; no production');
} else if (mode === '--stdout') process.stdout.write(resultBytes);
else {
  requireCondition(readFileSync(resolve(here, 'result.json'), 'utf8') === resultBytes, 'CP54l deterministic result mismatch');
  requireCondition(readFileSync(resolve(here, 'audit_paths.json'), 'utf8') === auditBytes, 'CP54l deterministic audit mismatch');
  console.log('PASS CP54l deterministic replay: ' + result.total_simulated_paths + ' paths; early40 diagnostics, late37 withheld; no production');
}
