import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";

const root = path.resolve("..");
const out = path.join(root, "artifacts", "gate3");
const sha = file => crypto.createHash("sha256").update(fs.readFileSync(file)).digest("hex").toUpperCase();
const manifest = JSON.parse(fs.readFileSync(path.join(out, "gate3_manifest.json"), "utf8"));
for (const [name, expected] of Object.entries(manifest.locked_gate1_gate2_sha256)) {
  if (sha(path.join(root, name)) !== expected) throw new Error(`locked file changed: ${name}`);
}
const frozen = JSON.parse(fs.readFileSync(path.join(root, "artifacts/gate2/frozen_config.json"), "utf8"));
if (frozen.selected.M1 !== "M1_1" || frozen.parameters.M1.cap_fraction !== .0025 ||
    frozen.selected.M2 !== "M2_3" || frozen.parameters.M2.b_min !== .03 ||
    frozen.parameters.M2.b_slope !== .1 || frozen.parameters.M2.b_max !== .08 ||
    frozen.selected.M3 !== "M3_3" || frozen.parameters.M3.alpha !== .4) {
  throw new Error("Gate 3 mode defaults no longer correspond to frozen Gate 2 choices");
}
for (const [name, expected] of Object.entries(manifest.artifacts)) {
  if (sha(path.join(out, name)) !== expected) throw new Error(`artifact SHA-256 mismatch: ${name}`);
}
const summary = JSON.parse(fs.readFileSync(path.join(out, "gas_benchmark_summary.json"), "utf8"));
const csvLines = fs.readFileSync(path.join(out, "gas_benchmark.csv"), "utf8").trimEnd().split("\n");
if (csvLines.length !== summary.total_receipts + 1) throw new Error("CSV receipt row count mismatch");
if (summary.total_receipts < 100 || summary.comparable_receipts.length !== 17) throw new Error("incomplete benchmark matrix");
for (const row of summary.comparable_receipts) {
  if (row.gas_used <= 0) throw new Error(`missing gas: ${row.mode} ${row.action}`);
  const expected = row.action.startsWith("revert") ? 0 : 1;
  if (row.status !== expected) throw new Error(`wrong mined status: ${row.mode} ${row.action}`);
}
console.log(`Gate 3 manifest verified: ${summary.total_receipts} mined receipts, ${summary.comparable_receipts.length} comparison rows`);
