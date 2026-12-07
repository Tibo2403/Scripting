import { createRequire } from "node:module";
import { defineConfig } from "hardhat/config";

const require = createRequire(import.meta.url);

export default defineConfig({
  solidity: {
    version: "0.8.39",
    path: require.resolve("solc/soljson.js"),
    preferWasm: true,
    settings: {
      evmVersion: "prague",
      optimizer: { enabled: true, runs: 200 },
    },
  },
  networks: {
    rafaleLocal: {
      type: "edr-simulated",
      chainType: "l1",
      hardfork: "prague",
      throwOnTransactionFailures: false,
    },
  },
});
