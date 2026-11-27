import { network } from "hardhat";
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";

const W = 10n ** 18n;
const ROOT = path.resolve("..");
const OUT = path.join(ROOT, "artifacts", "gate3");
const names = ["M0", "M1", "M2", "M3"];
const rows = [];

function hash(file) { return crypto.createHash("sha256").update(fs.readFileSync(file)).digest("hex").toUpperCase(); }
function add(mode, payer, action, phase, receipt, note = "") {
  if (!receipt || receipt.gasUsed <= 0n) throw new Error(`missing mined receipt ${mode} ${action}`);
  rows.push({ mode, payer, action, phase, status: receipt.status, gas_used: Number(receipt.gasUsed),
              block_number: receipt.blockNumber, transaction_hash: receipt.hash, note });
}
async function deploy(mode, tag) {
  const connection = await network.create();
  const { ethers } = connection;
  const [admin, liq1, borrower, liq2] = await ethers.getSigners();
  const c = await ethers.deployContract("MockERC20", ["ETH collateral", "cETH"]);
  const s = await ethers.deployContract("MockERC20", ["USD stable", "USD"]);
  const o = await ethers.deployContract("MockOracle", [admin.address]);
  const p = await ethers.deployContract("SimpleCPMM", [c.target, s.target, 30, admin.address]);
  const v = await ethers.deployContract("LiquidationVault", [c.target, s.target, o.target, p.target, mode, admin.address]);
  for (const [label, contract] of [["deploy_collateral", c], ["deploy_stable", s], ["deploy_oracle", o],
                                   ["deploy_pool", p], ["deploy_vault", v]]) {
    await contract.waitForDeployment();
    add(names[mode], "protocol_admin", label, tag, await contract.deploymentTransaction().wait());
  }
  for (const [label, tx] of [
    ["mint_collateral", await c.mint(admin.address, 2000n * W)],
    ["mint_stable_admin", await s.mint(admin.address, 100000n * W)],
    ["mint_stable_liq1", await s.mint(liq1.address, 100000n * W)],
    ["mint_stable_liq2", await s.mint(liq2.address, 100000n * W)],
    ["approve_collateral_pool", await c.approve(p.target, 1000n * W)],
    ["approve_stable_pool", await s.approve(p.target, 10000n * W)],
    ["seed_pool", await p.seedLiquidity(100n * W, 10000n * W)],
    ["update_oracle_price", await o.setPrice(c.target, 100n * W)],
    ["approve_collateral_vault", await c.approve(v.target, 1000n * W)]
  ]) add(names[mode], "protocol_admin", label, tag, await tx.wait());
  add(names[mode], "liquidator", "approve_stable_vault_liq1", tag,
      await (await s.connect(liq1).approve(v.target, 100000n * W)).wait());
  add(names[mode], "liquidator", "approve_stable_vault_liq2", tag,
      await (await s.connect(liq2).approve(v.target, 100000n * W)).wait());
  return { connection, ethers, admin, liq1, liq2, borrower, c, s, o, p, v };
}
async function position(f, mode, tag, debt = 88709677419354838709n, amount = W, protocol = 0) {
  const id = await f.v.nextPositionId();
  const tx = await f.v.createPosition(f.borrower.address, protocol, debt, amount);
  add(names[mode], "protocol_admin", "create_position", tag, await tx.wait());
  return id;
}
async function minedRevert(f, mode, action, phase, send) {
  const before = await f.ethers.provider.getBlockNumber();
  try { await (await send()).wait(); } catch (_) { /* Receipt is read from the mined block. */ }
  const block = await f.ethers.provider.getBlock("latest");
  if (block.number <= before) throw new Error("revert was not mined");
  const receipt = await f.ethers.provider.getTransactionReceipt(block.transactions.at(-1));
  if (receipt.status !== 0) throw new Error("expected on-chain revert");
  add(names[mode], "liquidator", action, phase, receipt);
}
async function successPair(mode) {
  const f = await deploy(mode, "success_pair");
  const a = await position(f, mode, "success_pair");
  const b = await position(f, mode, "success_pair");
  await f.connection.provider.request({ method: "evm_setAutomine", params: [false] });
  const tx1 = await f.v.connect(f.liq1).liquidate(a, 10n * W, 0, f.liq1.address, { gasLimit: 1000000 });
  const tx2 = await f.v.connect(f.liq2).liquidate(b, 10n * W, 0, f.liq2.address, { gasLimit: 1000000 });
  await f.connection.provider.request({ method: "evm_mine", params: [] });
  await f.connection.provider.request({ method: "evm_setAutomine", params: [true] });
  const r1 = await f.ethers.provider.getTransactionReceipt(tx1.hash);
  const r2 = await f.ethers.provider.getTransactionReceipt(tx2.hash);
  if (r1.blockNumber !== r2.blockNumber || r1.status !== 1 || r2.status !== 1) throw new Error("success pair invalid");
  add(names[mode], "liquidator", "success_cold", "success_pair", r1, "first transaction in block");
  add(names[mode], "liquidator", "success_warm", "success_pair", r2,
      "second transaction in same block; EIP-2929 access warmth resets per transaction");
  const c = await position(f, mode, "success_pair");
  await minedRevert(f, mode, "revert_slippage", "success_pair", () =>
    f.v.connect(f.liq1).liquidate(c, 10n * W, 1000000n * W, f.liq1.address, { gasLimit: 1000000 }));
}
async function writeoff(mode) {
  const f = await deploy(mode, "writeoff");
  add(names[mode], "protocol_admin", "update_parameters", "writeoff",
      await (await f.v.setParameters(10000, 10000, 200, 1000, 800, 4000)).wait());
  add(names[mode], "protocol_admin", "update_oracle_price", "writeoff",
      await (await f.o.setPrice(f.c.target, 120n * W)).wait());
  const id = await position(f, mode, "writeoff", 200n * W);
  const tx = await f.v.connect(f.liq1).liquidate(id, 1000n * W, 0, f.liq1.address, { gasLimit: 1000000 });
  const receipt = await tx.wait();
  if ((await f.v.writtenOffDebt(0)) <= 0n) throw new Error("writeoff fixture failed");
  add(names[mode], "liquidator", "success_writeoff", "writeoff", receipt);
}
async function capRevert() {
  const mode = 1, f = await deploy(mode, "cap_exhausted");
  const a = await position(f, mode, "cap_exhausted");
  const b = await position(f, mode, "cap_exhausted");
  await f.connection.provider.request({ method: "evm_setAutomine", params: [false] });
  const tx1 = await f.v.connect(f.liq1).liquidate(a, 1000n * W, 0, f.liq1.address, { gasLimit: 1000000 });
  const tx2 = await f.v.connect(f.liq2).liquidate(b, 1000n * W, 0, f.liq2.address, { gasLimit: 1000000 });
  await f.connection.provider.request({ method: "evm_mine", params: [] });
  await f.connection.provider.request({ method: "evm_setAutomine", params: [true] });
  const r1 = await f.ethers.provider.getTransactionReceipt(tx1.hash);
  const r2 = await f.ethers.provider.getTransactionReceipt(tx2.hash);
  if (r1.status !== 1 || r2.status !== 0 || r1.blockNumber !== r2.blockNumber) throw new Error("cap revert fixture failed");
  add("M1", "liquidator", "cap_first_success", "cap_exhausted", r1);
  add("M1", "liquidator", "revert_cap_exhausted", "cap_exhausted", r2);
}
function csvValue(x) { const s = String(x ?? ""); return /[",\r\n]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s; }
async function main() {
  fs.mkdirSync(OUT, { recursive: true });
  for (let mode = 0; mode < 4; mode++) { await successPair(mode); await writeoff(mode); }
  await capRevert();
  const comparable = ["success_cold", "success_warm", "success_writeoff", "revert_slippage"];
  const baseline = Object.fromEntries(comparable.map(a => [a, rows.find(r => r.mode === "M0" && r.action === a).gas_used]));
  for (const row of rows) {
    const reference = baseline[row.action];
    row.m0_reference_gas = reference ?? "N/A";
    row.delta_gas_vs_m0 = reference == null ? "N/A" : row.gas_used - reference;
    row.overhead_percent_vs_m0 = reference == null ? "N/A" : 100 * (row.gas_used - reference) / reference;
    row.gate2_assumed_gas = row.action.startsWith("revert") ? 90000 : row.action.startsWith("success") ? 210000 : "N/A";
    row.delta_vs_gate2_assumption = row.gate2_assumed_gas === "N/A" ? "N/A" : row.gas_used - row.gate2_assumed_gas;
  }
  const header = Object.keys(rows[0]);
  const csv = [header.join(","), ...rows.map(row => header.map(k => csvValue(row[k])).join(","))].join("\n") + "\n";
  fs.writeFileSync(path.join(OUT, "gas_benchmark.csv"), csv);
  const selected = rows.filter(r => comparable.includes(r.action) || r.action === "revert_cap_exhausted");
  const economics = selected.filter(r => r.action.startsWith("success") || r.action.startsWith("revert")).map(r => ({
    mode: r.mode, action: r.action, gas_used: r.gas_used, delta_gas_vs_m0: r.delta_gas_vs_m0,
    incremental_usd_at_eth_100_tip_10gwei: Object.fromEntries([20,80,158,456].map(g =>
      [g, r.delta_gas_vs_m0 === "N/A" ? "N/A" : r.delta_gas_vs_m0 * (g + 10) * 100 / 1e9]))
  }));
  const lifecycle = {};
  for (const row of rows) {
    const key = `${row.mode}|${row.phase}|${row.payer}`;
    lifecycle[key] = (lifecycle[key] ?? 0) + row.gas_used;
  }
  const summary = {
    kind: "mined_hardhat_local_receipts_only", measurement_method: "transaction receipt.gasUsed; no estimateGas",
    versions: { node: process.version, hardhat: "3.23.0", solidity: "0.8.28", openzeppelin: "5.6.1" },
    token_decimals: { collateral: 18, stablecoin: 18 },
    cold_warm_note: "First versus second transaction in the same block. EIP-2929 access warmth resets per transaction; storage value transitions can differ.",
    payer_note: "protocol_admin pays deployment/setup/oracle updates; liquidator pays successful and reverted liquidation",
    gate2_assumptions: { success_gas: 210000, revert_gas: 90000 },
    comparable_receipts: selected, economics, lifecycle_gas_by_mode_phase_payer: lifecycle,
    total_receipts: rows.length
  };
  fs.writeFileSync(path.join(OUT, "gas_benchmark_summary.json"), JSON.stringify(summary, null, 2) + "\n");
  const locked = Object.fromEntries([
    ["docs/MATH_SPEC.md", "D5EFED9516BA48953459BD52D0E267D57330F37F290F705369918D0A240B91B2"],
    ["data/manifest.json", "FAB0A30DBED176AB8617891321D70BDDAB88D4F98C3489313F0384D9943FE7F3"],
    ["docs/EXPERIMENT_PROTOCOL.md", "DFCBAEC5C458F97B96F0C2EB3E12D84E8CF98A25AB93F25961FF86C7B1E2C0AE"],
    ["artifacts/gate2/frozen_config.json", "4D07DEA4A85108549C461BBED3CCA5E9DB36FAD256DD190B30FF2424A8459A72"],
    ["artifacts/gate2/gate2_manifest.json", "7980C12BDFE616312BE05D01B776C0F24B2F9A34E9088F6B62170EFABAE669B1"]
  ]);
  for (const [file, digest] of Object.entries(locked)) if (hash(path.join(ROOT, file)) !== digest) throw new Error(`locked hash changed: ${file}`);
  const manifest = { locked_gate1_gate2_sha256: locked, artifacts: {
    "gas_benchmark.csv": hash(path.join(OUT, "gas_benchmark.csv")),
    "gas_benchmark_summary.json": hash(path.join(OUT, "gas_benchmark_summary.json"))
  }};
  fs.writeFileSync(path.join(OUT, "gate3_manifest.json"), JSON.stringify(manifest, null, 2) + "\n");
  console.log(JSON.stringify({ receipts: rows.length, comparable: selected.map(r => [r.mode,r.action,r.gas_used,r.delta_gas_vs_m0]) }, null, 2));
}
await main();
