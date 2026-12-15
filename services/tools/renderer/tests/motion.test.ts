import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";
import {
  CAMERA,
  EMPHASIS,
  ENTER,
  LOOP,
  TRANSITION,
  clockPolygon,
  countValue,
  drawOffset,
  implementedEffects,
  mergeLooks,
  typedText,
} from "../remotion/motion";

const schema = JSON.parse(fs.readFileSync(new URL("../../../../packages/contracts/generated/schemas.json", import.meta.url), "utf8"));

function enumOf(def: string, field: string): string[] {
  const prop = schema.$defs[def].properties[field];
  const node = prop.enum ? prop : (prop.anyOf ?? []).find((x: { enum?: string[] }) => x.enum);
  assert.ok(node, `${def}.${field} has no enum`);
  return node.enum;
}

test("the renderer implements exactly the names of the contract vocabulary", () => {
  assert.deepEqual(Object.keys(ENTER).sort(), enumOf("RenderShot", "enter").sort());
  assert.deepEqual(Object.keys(CAMERA).sort(), enumOf("RenderShot", "camera").sort());
  assert.deepEqual(Object.keys(TRANSITION).sort(), enumOf("RenderShot", "transition").sort());
  assert.deepEqual(Object.keys(EMPHASIS).sort(), enumOf("CanvasElement", "emphasis").sort());
  assert.deepEqual(Object.keys(LOOP).sort(), enumOf("CanvasElement", "loop").sort());
  assert.equal(new Set(implementedEffects()).size, implementedEffects().length);
});

const finite = (look: Record<string, unknown>) =>
  Object.values(look).every((v) => (typeof v === "number" ? Number.isFinite(v) : typeof v === "string" ? !/NaN|undefined|Infinity/.test(v) : true));

test("the renderer implements every effect named in the generated motion.json", () => {
  const motion = JSON.parse(fs.readFileSync(new URL("../../../../packages/contracts/generated/motion.json", import.meta.url), "utf8"));
  const wanted = Object.entries(motion.effects as Record<string, string[]>).flatMap(([family, names]) => names.map((n) => `${family}:${n}`));
  assert.deepEqual(implementedEffects().sort(), wanted.sort());
  assert.ok(motion.transitionFrames > 0 && motion.enterFrames > 0 && motion.beatMinFrames < motion.beatMaxFrames);
});

test("every enter effect starts hidden or displaced and ends settled", () => {
  for (const [name, fn] of Object.entries(ENTER)) {
    const start = fn(0);
    const end = fn(1);
    assert.ok(finite(start) && finite(end), name);
    const moved = start.opacity === 0 || !!start.transform || !!start.clipPath || !!start.filter;
    assert.ok(moved, `${name} shows nothing different at p=0`);
    assert.ok((end.opacity ?? 1) === 1, `${name} not fully visible at p=1`);
    assert.ok(!end.filter || /blur\(0\.00px\)/.test(end.filter), `${name} still filtered at p=1`);
  }
});

test("every emphasis effect leaves the element as it was when it is over", () => {
  for (const [name, fn] of Object.entries(EMPHASIS)) {
    assert.ok(finite(fn(0.5, "#f00")), name);
    const done = fn(1, "#f00");
    const text = JSON.stringify(done);
    assert.ok(!/scale\((?!1\))/.test(text) || /scale\(1\)/.test(text), `${name} ends scaled: ${text}`);
    assert.ok(finite(done), name);
  }
  assert.equal(EMPHASIS.underline(0, "#f00").underline, 0);
  assert.equal(EMPHASIS.underline(1, "#f00").underline, 1);
  assert.equal(EMPHASIS.circle(1, "#f00").circle, 1);
});

test("a camera move is gentle and every transition ends on the incoming shot", () => {
  for (const [name, fn] of Object.entries(CAMERA)) assert.ok(finite(fn(0)) && finite(fn(1)), name);
  assert.equal(CAMERA.none(0).transform, undefined);
  for (const [name, fn] of Object.entries(TRANSITION)) {
    const end = fn(1);
    assert.ok(finite(end.in) && finite(end.out), name);
    assert.ok((end.in.opacity ?? 1) === 1, `${name}: incoming not visible at the end`);
    assert.ok((end.out.opacity ?? 1) <= 0.0001 || name === "wipe" || name === "clock", `${name}: outgoing still visible at the end`);
  }
});

test("loops stay finite for a long time", () => {
  for (const [name, fn] of Object.entries(LOOP)) for (const f of [0, 1, 999, 100000]) assert.ok(finite(fn(f)), `${name}@${f}`);
});

test("typedText, countValue and drawOffset reveal gradually", () => {
  assert.equal(typedText("xin chào", 0), "");
  assert.equal(typedText("xin chào", 1), "xin chào");
  assert.equal(countValue("867", 0), "0");
  assert.equal(countValue("867", 1), "867");
  assert.equal(countValue("62%", 1), "62%");
  assert.equal(countValue("3.5 tỷ", 1), "3.5 tỷ");
  assert.equal(countValue("không có số", 0.5), "không có số");
  assert.equal(drawOffset(200, 0), 200);
  assert.equal(drawOffset(200, 1), 0);
});

test("clockPolygon grows from nothing to the whole box", () => {
  assert.match(clockPolygon(0), /^polygon\(50% 50%, 50% 0%, 50\.00% 0\.00%\)$/);
  assert.match(clockPolygon(0.5), /100% 0%.*100% 100%/);
  assert.match(clockPolygon(1), /0% 0%/);
});

test("mergeLooks stacks transforms and filters and multiplies opacity", () => {
  const out = mergeLooks({ transform: "scale(2)", opacity: 0.5 }, { transform: "translateX(3px)", filter: "blur(1px)", opacity: 0.5 }, null);
  assert.equal(out.transform, "scale(2) translateX(3px)");
  assert.equal(out.filter, "blur(1px)");
  assert.equal(out.opacity, 0.25);
  assert.deepEqual(mergeLooks(), {});
});
