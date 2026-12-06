import test from "node:test";
import assert from "node:assert/strict";
import { CREDIT_ADJUSTMENTS, getCreditAdjustment } from "./credit-adjustments";
import {
  COIN_CURRENCY_NAME,
  COIN_CURRENCY_SYMBOL,
  COIN_EXCHANGE_VALUE,
  GAME_MANAGER_ROLE_ID,
  MANAGEMENT_ROLE_ID,
  TRADING_ROLE_ID,
  calculateGameManagerFeePool,
  splitEqualShares,
} from "./store";

test("credit adjustments enforce fraud -25 and exclude savings entries", () => {
  assert.equal(getCreditAdjustment("fraud")?.delta, -25);
  assert.equal(getCreditAdjustment("savings_maturity"), undefined);
  assert.equal(getCreditAdjustment("savings_early"), undefined);
  const keys = CREDIT_ADJUSTMENTS.map((entry) => entry.key);
  assert.equal(keys.includes("fraud"), true);
});

test("COIN currency constants, role IDs, and Game Manager 35% equal distribution", () => {
  assert.equal(COIN_CURRENCY_NAME, "coin");
  assert.equal(COIN_CURRENCY_SYMBOL, "COIN");
  assert.equal(COIN_EXCHANGE_VALUE, 10);
  assert.equal(MANAGEMENT_ROLE_ID, "1523122946032275456");
  assert.equal(TRADING_ROLE_ID, "1523122304295506020");
  assert.equal(GAME_MANAGER_ROLE_ID, "1578671683756228609");

  const pool = calculateGameManagerFeePool(100);
  assert.equal(pool, 35);
  assert.deepEqual(splitEqualShares(pool, ["u2", "u1", "u2"]), {
    u1: 17,
    u2: 17,
  });
});
