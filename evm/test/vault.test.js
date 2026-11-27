import { expect } from "chai";
import { network } from "hardhat";

const W = 10n ** 18n;
const debtA = 88709677419354838709n;

async function deploy(mode = 0, maliciousStable = false) {
  const connection = await network.create();
  const { ethers } = connection;
  const [owner, liquidator, borrower, other] = await ethers.getSigners();
  const collateral = await ethers.deployContract("MockERC20", ["ETH collateral", "cETH"]);
  const stable = await ethers.deployContract(maliciousStable ? "ReentrantMockERC20" : "MockERC20", ["USD stable", "USD"]);
  const oracle = await ethers.deployContract("MockOracle", [owner.address]);
  const pool = await ethers.deployContract("SimpleCPMM", [collateral.target, stable.target, 30, owner.address]);
  const vault = await ethers.deployContract("LiquidationVault", [collateral.target, stable.target, oracle.target, pool.target, mode, owner.address]);
  for (const x of [collateral, stable, oracle, pool, vault]) await x.waitForDeployment();
  await collateral.mint(owner.address, 2000n * W);
  await stable.mint(owner.address, 100000n * W);
  await stable.mint(liquidator.address, 100000n * W);
  await stable.mint(other.address, 100000n * W);
  await collateral.approve(pool.target, 1000n * W);
  await stable.approve(pool.target, 10000n * W);
  await pool.seedLiquidity(100n * W, 10000n * W);
  await oracle.setPrice(collateral.target, 100n * W);
  await collateral.approve(vault.target, 1000n * W);
  await stable.connect(liquidator).approve(vault.target, 100000n * W);
  await stable.connect(other).approve(vault.target, 100000n * W);
  return { connection, ethers, owner, liquidator, borrower, other, collateral, stable, oracle, pool, vault };
}

async function addPosition(f, protocolId = 0, debt = debtA, amount = W) {
  const id = await f.vault.nextPositionId();
  await f.vault.createPosition(f.borrower.address, protocolId, debt, amount);
  return id;
}

async function liquidation(f, id = 0n, signer = f.liquidator, minQuoteOut = 0n, cover = 1000n * W) {
  return f.vault.connect(signer).liquidate(id, cover, minQuoteOut, signer.address, { gasLimit: 1000000 });
}

describe("Gate 3 EVM arithmetic and security", function () {
  it("uses 18-decimal USD/asset units and constant product with fee retention", async function () {
    const f = await deploy();
    const x = await f.pool.reserveX(), y = await f.pool.reserveY();
    const amount = W / 2n;
    const effective = amount * 9970n / 10000n;
    const expected = y * effective / (x + effective);
    expect(await f.pool.quoteSell(amount)).to.equal(expected);
    await f.collateral.approve(f.pool.target, amount);
    await f.pool.sellCollateral(amount, expected, f.owner.address);
    const nx = await f.pool.reserveX(), ny = await f.pool.reserveY();
    expect(nx * ny).to.be.gte(x * y);
    expect(await f.pool.spotWad()).to.equal(ny * W / nx);
  });

  it("computes HF and fixed M0 close-factor liquidation near Gate 1 arithmetic", async function () {
    const f = await deploy();
    const id = await addPosition(f);
    const hf = await f.vault.healthFactorWad(id);
    expect(hf).to.be.closeTo(930000000000000000n, 2n);
    const before = await f.vault.positions(id);
    const tx = await liquidation(f, id);
    const receipt = await tx.wait();
    expect(receipt.gasUsed).to.be.gt(0n);
    const after = await f.vault.positions(id);
    const repay = before.debt - after.debt;
    const seized = before.collateralAmount - after.collateralAmount;
    expect(repay).to.be.closeTo(before.debt / 2n, 100n);
    expect(seized).to.be.closeTo(465725806451612903n, 1000n);
    expect(await f.vault.protocolCash(0)).to.equal(repay);
  });

  it("matches the 50 repayment, 5% bonus, 10000x10000 Gate 0 CPMM witness", async function () {
    const f = await deploy();
    const witness = await f.ethers.deployContract("SimpleCPMM", [f.collateral.target, f.stable.target, 0, f.owner.address]);
    await f.collateral.mint(f.owner.address, 10000n * W);
    await f.collateral.approve(witness.target, 10000n * W);
    await f.stable.approve(witness.target, 10000n * W);
    await witness.seedLiquidity(10000n * W, 10000n * W);
    const qFive = 525n * W / 10n, qTwo = 51n * W;
    const outFive = await witness.quoteSell(qFive), outTwo = await witness.quoteSell(qTwo);
    expect(outFive).to.equal(10000n * W * qFive / (10000n * W + qFive));
    expect(outTwo).to.equal(10000n * W * qTwo / (10000n * W + qTwo));
    expect(outFive - 51n * W).to.be.gt(0n); // repay 50 + $1 assumed gas
    expect(outTwo - 51n * W).to.be.lt(0n);
  });

  it("applies M2 HF-scaled bonus and parameter bounds", async function () {
    const f = await deploy(2);
    expect(await f.vault.bMinBps()).to.equal(300n);
    expect(await f.vault.bSlopeBps()).to.equal(1000n);
    expect(await f.vault.bMaxBps()).to.equal(800n);
    const id = await addPosition(f);
    const hf = await f.vault.healthFactorWad(id);
    expect(await f.vault.bonusBps(0, hf)).to.equal(370n);
    await expect(f.vault.setParameters(5000, 25, 900, 1000, 800, 4000)).to.be.revertedWith("invalid parameters");
    await expect(f.vault.setParameters(5000, 25, 200, 1000, 800, 10001)).to.be.revertedWith("invalid parameters");
  });

  it("rejects zero addresses at all public boundaries", async function () {
    const f = await deploy();
    const zero = f.ethers.ZeroAddress;
    await expect(f.ethers.deployContract("MockOracle", [zero])).to.be.revert(f.ethers);
    await expect(f.ethers.deployContract("SimpleCPMM", [zero, f.stable.target, 30, f.owner.address])).to.be.revert(f.ethers);
    await expect(f.ethers.deployContract("SimpleCPMM", [f.collateral.target, zero, 30, f.owner.address])).to.be.revert(f.ethers);
    await expect(f.ethers.deployContract("LiquidationVault", [zero, f.stable.target, f.oracle.target, f.pool.target, 0, f.owner.address])).to.be.revert(f.ethers);
    await expect(f.ethers.deployContract("LiquidationVault", [f.collateral.target, f.stable.target, zero, f.pool.target, 0, f.owner.address])).to.be.revert(f.ethers);
    await expect(f.ethers.deployContract("LiquidationVault", [f.collateral.target, f.stable.target, f.oracle.target, zero, 0, f.owner.address])).to.be.revert(f.ethers);
    await expect(f.oracle.setPrice(zero, W)).to.be.revertedWith("zero asset");
    await expect(f.vault.createPosition(zero, 0, debtA, W)).to.be.revertedWith("zero borrower");
    await addPosition(f);
    await expect(f.vault.connect(f.liquidator).liquidate(0, 100n * W, 0, zero)).to.be.revertedWith("zero recipient");
    await expect(f.pool.sellCollateral(W, 0, zero)).to.be.revertedWith("zero recipient");
  });

  it("rejects healthy, zero-debt, zero-cover, missing balance and allowance", async function () {
    const f = await deploy();
    const healthy = await addPosition(f, 0, 70n * W);
    await expect(liquidation(f, healthy)).to.be.revertedWith("healthy");
    await expect(liquidation(f, 999n)).to.be.revertedWith("no debt");
    const sick = await addPosition(f);
    await expect(liquidation(f, sick, f.liquidator, 0n, 0n)).to.be.revertedWith("zero cover");
    await f.stable.connect(f.other).approve(f.vault.target, 0);
    await expect(liquidation(f, sick, f.other)).to.be.revert(f.ethers);
    await f.stable.connect(f.liquidator).approve(f.vault.target, 0);
    await expect(liquidation(f, sick)).to.be.revert(f.ethers);
    await f.stable.connect(f.borrower).approve(f.vault.target, 100000n * W);
    await expect(liquidation(f, sick, f.borrower)).to.be.revert(f.ethers);
  });

  it("rolls back every ledger and reserve on slippage revert, which still consumes gas", async function () {
    const f = await deploy(3);
    const id = await addPosition(f);
    const before = await f.vault.positions(id), x = await f.pool.reserveX(), y = await f.pool.reserveY();
    const reserve = await f.vault.rebateReserve(0);
    const beforeBlock = await f.ethers.provider.getBlockNumber();
    try { await (await liquidation(f, id, f.liquidator, 1000000n * W)).wait(); }
    catch (_) { /* Hardhat reports the on-chain revert to the caller. */ }
    const lastBlock = await f.ethers.provider.getBlock("latest");
    expect(lastBlock.number).to.be.gt(beforeBlock);
    const receipt = await f.ethers.provider.getTransactionReceipt(lastBlock.transactions.at(-1));
    expect(receipt?.status).to.equal(0);
    expect(receipt.gasUsed).to.be.gt(0n);
    expect((await f.vault.positions(id)).debt).to.equal(before.debt);
    expect((await f.vault.positions(id)).collateralAmount).to.equal(before.collateralAmount);
    expect(await f.pool.reserveX()).to.equal(x);
    expect(await f.pool.reserveY()).to.equal(y);
    expect(await f.vault.rebateReserve(0)).to.equal(reserve);
    expect(await f.vault.protocolCash(0)).to.equal(0n);
  });

  it("blocks ERC20 callback reentrancy", async function () {
    const f = await deploy(0, true);
    await addPosition(f);
    await f.stable.arm(f.vault.target);
    await expect(liquidation(f)).to.be.revertedWithCustomError(f.vault, "ReentrancyGuardReentrantCall");
    expect((await f.vault.positions(0)).debt).to.equal(debtA);
  });

  it("keeps M3 reserve B separate from A write-off", async function () {
    const f = await deploy(3);
    expect(await f.vault.alphaBps()).to.equal(4000n);
    const b = await addPosition(f, 1, 80n * W);
    await liquidation(f, b);
    const bReserve = await f.vault.rebateReserve(1);
    expect(bReserve).to.be.gt(0n);
    await f.oracle.setPrice(f.collateral.target, 120n * W);
    await f.vault.setParameters(10000, 25, 200, 1000, 800, 4000);
    const a = await addPosition(f, 0, 200n * W, W);
    await liquidation(f, a);
    expect(await f.vault.writtenOffDebt(0)).to.be.gt(0n);
    expect(await f.vault.netWrittenOff(0)).to.equal(await f.vault.writtenOffDebt(0));
    expect(await f.vault.rebateReserve(1)).to.equal(bReserve);
    expect(await f.vault.rebateReserve(0)).to.equal(0n);
    await expect(liquidation(f, a)).to.be.revertedWith("no debt");
  });

  it("caps M1 across two transactions in one block and resets in the next", async function () {
    const f = await deploy(1);
    expect(await f.vault.capBps()).to.equal(25n);
    const first = await addPosition(f);
    const second = await addPosition(f);
    const third = await addPosition(f);
    await f.connection.provider.request({ method: "evm_setAutomine", params: [false] });
    const tx1 = await liquidation(f, first, f.liquidator);
    const tx2 = await liquidation(f, second, f.other);
    await f.connection.provider.request({ method: "evm_mine", params: [] });
    await f.connection.provider.request({ method: "evm_setAutomine", params: [true] });
    const r1 = await f.ethers.provider.getTransactionReceipt(tx1.hash);
    const r2 = await f.ethers.provider.getTransactionReceipt(tx2.hash);
    expect(r1.blockNumber).to.equal(r2.blockNumber);
    expect(r1.status).to.equal(1);
    expect(r2.status).to.equal(0);
    expect(await f.vault.capUsed()).to.equal(25n * W / 100n);
    await liquidation(f, third);
    expect(await f.vault.capBlock()).to.be.gt(BigInt(r1.blockNumber));
    expect((await f.vault.positions(third)).collateralAmount).to.be.lt(W);
  });

  it("enforces owner-only oracle, position and parameter management", async function () {
    const f = await deploy();
    await expect(f.oracle.connect(f.liquidator).setPrice(f.collateral.target, W)).to.be.revert(f.ethers);
    await expect(f.vault.connect(f.liquidator).setParameters(5000, 25, 200, 1000, 800, 4000)).to.be.revert(f.ethers);
    await expect(f.vault.connect(f.liquidator).createPosition(f.borrower.address, 0, debtA, W)).to.be.revert(f.ethers);
    await expect(f.oracle.setPrice(f.collateral.target, 0)).to.be.revertedWith("zero price");
  });
});
