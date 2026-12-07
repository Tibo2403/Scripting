import assert from "node:assert/strict";
import { test } from "node:test";
import { BrowserProvider, ContractFactory, ZeroAddress, parseUnits, toBeHex } from "ethers";
import { artifacts, network } from "hardhat";

const tokenUnit = parseUnits("1");
const supply = 1_000_000n * tokenUnit;

async function setup(context) {
  const connection = await network.create({ network: "rafaleLocal" });
  context.after(() => connection.close());
  const provider = new BrowserProvider(connection.provider, undefined, { cacheTimeout: -1 });
  const holder = await provider.getSigner(0);
  const alice = await provider.getSigner(1);
  const bob = await provider.getSigner(2);
  const { abi, bytecode } = await artifacts.readArtifact("Rafale");
  const factory = new ContractFactory(abi, bytecode, holder);
  const deploy = async () => (await factory.deploy(holder.address)).waitForDeployment();
  return { holder, alice, bob, factory, deploy };
}

function recipientsFor(count) {
  return Array.from({ length: count }, (_, index) => toBeHex(0x10000 + index, 20));
}

function revertsWith(name) {
  return (error) => error.code === "CALL_EXCEPTION" && error.revert?.name === name;
}

test("offre fixe, portefeuille initial explicite et transferts ERC-20 délégués", async (context) => {
  const { holder, alice, bob, factory } = await setup(context);
  const token = await (await factory.deploy(alice.address)).waitForDeployment();
  assert.equal(await token.name(), "Rafale");
  assert.equal(await token.symbol(), "RFL");
  assert.equal(await token.decimals(), 18n);
  assert.equal(await token.INITIAL_SUPPLY(), supply);
  assert.equal(await token.totalSupply(), supply);
  assert.equal(await token.balanceOf(alice.address), supply);
  assert.equal(await token.balanceOf(holder.address), 0n);

  await (await token.connect(alice).approve(bob.address, 2n * tokenUnit)).wait();
  await (await token.connect(bob).transferFrom(alice.address, holder.address, tokenUnit)).wait();
  assert.equal(await token.allowance(alice.address, bob.address), tokenUnit);
  assert.equal(await token.balanceOf(holder.address), tokenUnit);
  assert.equal(await token.totalSupply(), supply);

  const deployment = await factory.getDeployTransaction(ZeroAddress);
  await assert.rejects(
    holder.estimateGas(deployment),
    (error) => error.code === "CALL_EXCEPTION" &&
      error.data === factory.interface.encodeErrorResult("ERC20InvalidReceiver", [ZeroAddress]),
  );
});

test("le lot conserve l'ordre et les événements ERC-20, y compris les montants nuls", async (context) => {
  const { holder, alice, bob, deploy } = await setup(context);
  const token = await deploy();
  const recipients = [alice.address, holder.address, alice.address, bob.address];
  const amounts = [tokenUnit, tokenUnit, 2n * tokenUnit, 0n];
  assert.equal(await token.transferBatch.staticCall(recipients, amounts), true);
  const receipt = await (await token.transferBatch(recipients, amounts)).wait();

  assert.deepEqual(
    receipt.logs.map((log) => {
      const event = token.interface.parseLog(log);
      assert.equal(event.name, "Transfer");
      return [...event.args];
    }),
    recipients.map((recipient, index) => [holder.address, recipient, amounts[index]]),
  );
  assert.equal(await token.balanceOf(alice.address), 3n * tokenUnit);
  assert.equal(await token.balanceOf(bob.address), 0n);
  assert.equal(await token.balanceOf(holder.address), supply - 3n * tokenUnit);
});

test("un lot mal formé est refusé et la limite de 200 destinataires fonctionne", async (context) => {
  const { deploy } = await setup(context);
  const token = await deploy();
  const limit = Number(await token.MAX_BATCH_SIZE());
  assert.equal(limit, 200);
  const recipients = recipientsFor(limit + 1);
  const amounts = recipients.map(() => tokenUnit);
  await assert.rejects(token.transferBatch.staticCall([], []), revertsWith("InvalidBatchSize"));
  await assert.rejects(
    token.transferBatch.staticCall(recipients, amounts),
    revertsWith("InvalidBatchSize"),
  );
  await assert.rejects(
    token.transferBatch.staticCall(recipients.slice(0, 1), []),
    revertsWith("BatchLengthMismatch"),
  );

  const receipt = await (
    await token.transferBatch(recipients.slice(0, limit), amounts.slice(0, limit))
  ).wait();
  assert.equal(receipt.logs.length, limit);
  assert.equal(await token.balanceOf(recipients[limit - 1]), tokenUnit);
  context.diagnostic(`Gaz pour ${limit} nouveaux destinataires : ${receipt.gasUsed}`);
});

test("un échec annule les crédits précédents et leurs événements", async (context) => {
  const { holder, alice, bob, deploy } = await setup(context);
  const token = await deploy();

  for (const [recipient, amount, errorName] of [
    [ZeroAddress, tokenUnit, "ERC20InvalidReceiver"],
    [bob.address, supply, "ERC20InsufficientBalance"],
  ]) {
    const recipients = [alice.address, recipient];
    const amounts = [tokenUnit, amount];
    await assert.rejects(token.transferBatch.staticCall(recipients, amounts), revertsWith(errorName));
    const transaction = await token.transferBatch(recipients, amounts, { gasLimit: 200_000 });
    await assert.rejects(transaction.wait(), (error) => {
      assert.equal(error.receipt?.status, 0);
      assert.equal(error.receipt.logs.length, 0);
      return error.code === "CALL_EXCEPTION";
    });
    assert.equal(await token.balanceOf(alice.address), 0n);
    assert.equal(await token.balanceOf(holder.address), supply);
  }
});

test("mesure le gaz des lots et des virements séparés à partir des reçus", async (context) => {
  const { holder, deploy } = await setup(context);

  for (const count of [1, 2, 10, 50]) {
    const separate = await deploy();
    const batched = await deploy();
    const recipients = recipientsFor(count);
    let separateGas = 0n;
    for (const recipient of recipients) {
      const receipt = await (await separate.transfer(recipient, tokenUnit)).wait();
      separateGas += receipt.gasUsed;
    }

    const amounts = recipients.map(() => tokenUnit);
    const batchReceipt = await (await batched.transferBatch(recipients, amounts)).wait();
    const batchGas = batchReceipt.gasUsed;
    assert.equal(batchReceipt.logs.length, count);
    assert.equal(await batched.balanceOf(holder.address), await separate.balanceOf(holder.address));
    for (const recipient of recipients) {
      assert.equal(await batched.balanceOf(recipient), await separate.balanceOf(recipient));
    }
    if (count > 1) assert.ok(batchGas < separateGas, `gain attendu pour ${count} paiements`);

    const savings = Number(separateGas - batchGas) / Number(separateGas) * 100;
    context.diagnostic(
      `${count} paiement(s) : ${separateGas} séparés, ${batchGas} en lot, ${savings.toFixed(1)} % de gain`,
    );
  }
});
