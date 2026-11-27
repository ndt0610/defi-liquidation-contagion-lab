import { defineConfig } from "hardhat/config";
import toolbox from "@nomicfoundation/hardhat-toolbox-mocha-ethers";

export default defineConfig({
  plugins: [toolbox],
  solidity: { version: "0.8.28", settings: { optimizer: { enabled: true, runs: 200 } } },
  networks: {
    hardhat: { type: "edr-simulated", chainType: "l1", throwOnTransactionFailures: false,
               mining: { auto: true, mempool: { order: "fifo" } } },
  },
  test: { mocha: { timeout: 120000 } },
});
