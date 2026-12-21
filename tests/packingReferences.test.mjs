import assert from "node:assert/strict";
import test from "node:test";
import { packingReferences } from "../src/frontend/packingReferences.ts";

const sheet = { sheet: 2, kind: "packing", fields: { qty: 27, item: 3 } };
const pl = {
  sheet: 2,
  row: 8,
  formulas: { qty: "='Order ''A'''!$Z$7", item: "=Invoice!D9", net: "=B8*C8" },
};

test("shows the mapped PL cells in column order, preserving Excel references", () => {
  const refs = packingReferences(pl, { documents: { sheets: [sheet] } });
  assert.deepEqual(refs.map(r => [r.field, r.cell, r.source]), [
    ["Mã hàng", "C8", "Invoice!D9"],
    ["Số lượng", "AA8", "'Order ''A'''!$Z$7"],
  ]);
});

test("uses the original PL sheet in a separate file", () => {
  const refs = packingReferences({ ...pl, sheet: 5, file_sheet: 2 }, {
    packing: { sheets: [sheet] },
  });
  assert.equal(refs[0].cell, "C8");
});

test("keeps expressions intact and never guesses a missing column", () => {
  for (const formula of ["=SUM(Ref!A1:A9)", "=A1+Ref!B2", "=Ref!B2*2", '="!"']) {
    const [ref] = packingReferences({ ...pl, formulas: { qty: formula } }, {});
    assert.equal(ref.cell, "hàng 8");
    assert.equal(ref.source, undefined);
    assert.equal(ref.formula, formula);
  }
  assert.deepEqual(packingReferences({ ...pl, formulas: {} }, {}), []);
});
