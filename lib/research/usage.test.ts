import assert from "node:assert/strict";
import test from "node:test";
import { canSpend, usageDateKey, usageMonthKey, type UsageLedger } from "./usage";

function ledger(credits: number): UsageLedger {
  return {
    version: 1,
    month: "2026-12",
    days: { "2026-12-14": { credits, searches: 3, projects: 1 } },
  };
}

test("canSpend respects the daily limit", () => {
  assert.equal(canSpend(ledger(9), 2, 25), true);
  assert.equal(canSpend(ledger(24), 2, 25), false);
  assert.equal(canSpend(ledger(24), 1, 25), true);
});

test("canSpend blocks after Tavily reports quota exhaustion", () => {
  const value = ledger(1);
  value.quotaExhaustedAt = "2026-12-14T00:00:00.000Z";
  assert.equal(canSpend(value, 1, 25), false);
});

test("usage date keys are stable in the app timezone", () => {
  const date = new Date("2026-12-14T12:00:00.000Z");
  assert.match(usageDateKey(date), /^\d{4}-\d{2}-\d{2}$/);
  assert.match(usageMonthKey(date), /^\d{4}-\d{2}$/);
});
