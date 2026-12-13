import assert from "node:assert/strict";
import { createHash } from "node:crypto";

const repo = "vincentarelbundock/Rdatasets";
const commit = "cc03c29690889dbe83089f5206e2422db8c3f71f";
const path = "csv/datasets/HairEyeColor.csv";
const fields = ["Hair", "Eye", "Freq"];
const url = `https://raw.githubusercontent.com/${repo}/${commit}/${path}`;
const mask = 307;
export const deploymentArgs = [repo, commit, path, fields];
export const sha = input => createHash("sha256").update(input).digest("hex");

export function canonical(value) {
  if (typeof value === "bigint") {
    assert(Number.isSafeInteger(Number(value)));
    return Number(value);
  }
  if (Array.isArray(value)) return value.map(canonical);
  if (value instanceof Map) return canonical(Object.fromEntries(value));
  if (value !== null && typeof value === "object") {
    return Object.fromEntries(Object.keys(value).sort().map(key => [key, canonical(value[key])]));
  }
  return value;
}

async function acquire() {
  const response = await fetch(url, { signal: AbortSignal.timeout(18000) });
  assert(response.ok, `Archive HTTP ${response.status}`);
  const [header, ...lines] = (await response.text()).trim().split(/\r?\n/);
  assert.equal(header, "rownames,Hair,Eye,Sex,Freq");
  assert.equal(lines.length, 32);
  const records = lines.map(line => line.split(","));
  const rows = [...new Set(records.map(row => row[1]))].sort();
  const columns = [...new Set(records.map(row => row[2]))].sort();
  const cells = rows.flatMap(hair => columns.map(eye => {
    const pair = records.filter(row => row[1] === hair && row[2] === eye);
    assert.equal(pair.length, 2);
    assert(pair.every(row => /^\d+$/.test(row[4])));
    return pair.reduce((sum, row) => sum + Number(row[4]), 0);
  }));
  assert.equal(cells.reduce((sum, total) => sum + total, 0), 592);
  return { rows, columns, cells };
}

function audit(table, target) {
  const { rows, columns, cells } = table;
  const width = columns.length;
  const sum = values => values.reduce((total, value) => total + value, 0);
  const row_totals = rows.map((_, row) => sum(cells.slice(row * width, (row + 1) * width)));
  const column_totals = columns.map((_, col) => sum(rows.map((_, row) => cells[row * width + col])));
  const visible = cells.map((value, i) => mask & (1 << i) ? null : value);
  const evidence = { url, fields, rows, columns, row_totals, column_totals, visible, hidden_mask: mask, target };
  const rowLeft = [...row_totals], colLeft = [...column_totals], draft = [...visible];
  const hidden = [];
  for (const [i, value] of visible.entries()) {
    if (value === null) hidden.push(i);
    else {
      rowLeft[Math.floor(i / width)] -= value;
      colLeft[i % width] -= value;
    }
  }
  let lower, upper;
  let completions = 0;

  // Exhaustive enumeration keeps this published example independent of the flow solver.
  function enumerate(position) {
    if (position === hidden.length) {
      if (rowLeft.some(Boolean) || colLeft.some(Boolean)) return;
      completions++;
      const value = draft[target];
      if (!lower || value < lower.value) lower = { value, cells: [...draft] };
      if (!upper || value > upper.value) upper = { value, cells: [...draft] };
      return;
    }
    const i = hidden[position], row = Math.floor(i / width), col = i % width;
    const high = Math.min(rowLeft[row], colLeft[col]);
    const lastInRow = !hidden.slice(position + 1).some(next => Math.floor(next / width) === row);
    const lastInCol = !hidden.slice(position + 1).some(next => next % width === col);
    const low = Math.max(lastInRow ? rowLeft[row] : 0, lastInCol ? colLeft[col] : 0);
    for (let value = low; value <= high; value++) {
      draft[i] = value;
      rowLeft[row] -= value;
      colLeft[col] -= value;
      enumerate(position + 1);
      rowLeft[row] += value;
      colLeft[col] += value;
    }
  }
  enumerate(0);
  assert(completions > 0);
  return canonical({ evidence, lower, upper });
}

export async function independentlyEvaluate() {
  const table = await acquire();
  const audits = [0, 8].map(target => audit(table, target));
  assert.deepEqual(audits.map(({ lower, upper }) => [lower.value, upper.value]), [[13, 88], [84, 84]]);
  const checks = [[0, 12], [0, 13], [0, 88], [0, 89], [8, 84], [8, 85]].map(([target, value]) => {
    const { lower, upper } = audits[target === 0 ? 0 : 1];
    return canonical({ hidden_mask: mask, target, value,
      result: { possible: value >= lower.value && value <= upper.value, uniquely_determined: lower.value === upper.value } });
  });
  const steps = [{ label: "deploy" }, ...audits.map((record, i) => ({
    label: i === 0 ? "interval" : "unique", method: "audit", args: [BigInt(mask), BigInt(record.evidence.target)], record,
  }))];
  return { audits, checks, steps };
}
