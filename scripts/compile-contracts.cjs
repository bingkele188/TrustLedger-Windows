const fs = require("node:fs"),
  path = require("node:path"),
  solc = require("solc");
const root = path.resolve(__dirname, "..");
const source = fs.readFileSync(
  path.join(root, "contracts/TrustLedger.sol"),
  "utf8",
);
const out = JSON.parse(
  solc.compile(
    JSON.stringify({
      language: "Solidity",
      sources: { "TrustLedger.sol": { content: source } },
      settings: {
        optimizer: { enabled: true, runs: 200 },
        evmVersion: "istanbul",
        outputSelection: { "*": { "*": ["abi", "evm.bytecode.object"] } },
      },
    }),
  ),
);
for (const e of out.errors || []) console.error(e.formattedMessage);
if ((out.errors || []).some((e) => e.severity === "error")) process.exit(1);
for (const [name, c] of Object.entries(out.contracts["TrustLedger.sol"])) {
  const dest = path.join(root, "src/main/resources/contracts");
  fs.mkdirSync(dest, { recursive: true });
  fs.writeFileSync(path.join(dest, name + ".abi"), JSON.stringify(c.abi));
  fs.writeFileSync(path.join(dest, name + ".bin"), c.evm.bytecode.object);
  console.log(name, c.evm.bytecode.object.length / 2, "bytes");
}
