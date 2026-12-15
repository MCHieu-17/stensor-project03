/** Reports text that does not fit its box, measured in the real browser with the real fonts. */
import React, { useEffect, useState } from "react";
import { continueRender, delayRender } from "remotion";
import { MEASURE_MARKER } from "./measure-marker";

export type OverflowItem = { text: string; kind: "clipped-x" | "clipped-y" | "off-canvas"; detail: string };

const MAX_ITEMS = 12;

/** Scans the scene that is on screen; pure DOM, so it can be called from any test page too. */
export function scanOverflow(root: ParentNode, width = 1080, height = 1920): OverflowItem[] {
  const items: OverflowItem[] = [];
  const seen = new Set<string>();
  const push = (item: OverflowItem) => {
    const key = `${item.kind}:${item.text}`;
    if (!seen.has(key) && items.length < MAX_ITEMS) {
      seen.add(key);
      items.push(item);
    }
  };
  for (const el of Array.from(root.querySelectorAll<HTMLElement>("*"))) {
    if (el.closest("[data-st-ignore]")) continue; // decorative glyphs (a big quote mark) are not content
    const own = Array.from(el.childNodes)
      .filter((n) => n.nodeType === Node.TEXT_NODE)
      .map((n) => n.textContent ?? "")
      .join("")
      .trim();
    if (!own) continue;
    const text = own.slice(0, 40);
    const rect = el.getBoundingClientRect();
    if (rect.width > 0 && (rect.left < -2 || rect.right > width + 2 || rect.top < -2 || rect.bottom > height + 2)) {
      push({ text, kind: "off-canvas", detail: `${Math.round(rect.left)},${Math.round(rect.top)}–${Math.round(rect.right)},${Math.round(rect.bottom)}` });
    }
    // Where the glyphs really are, versus the box that is supposed to hold them. Vietnamese marks and tight
    // line-heights make the text box a bit taller than the element, so the vertical check has a font-size margin.
    const range = document.createRange();
    range.selectNodeContents(el);
    const glyphs = range.getBoundingClientRect();
    const style = getComputedStyle(el);
    const fontSize = parseFloat(style.fontSize) || 16;
    if (rect.width > 0 && glyphs.width > rect.width + 2) {
      push({ text, kind: "clipped-x", detail: `${Math.round(glyphs.width)}px in ${Math.round(rect.width)}px` });
    }
    if (rect.height > 0 && glyphs.height > rect.height + fontSize * 0.45) {
      push({ text, kind: "clipped-y", detail: `${Math.round(glyphs.height)}px in ${Math.round(rect.height)}px` });
    }
    const hides = style.overflow !== "visible" || style.overflowX !== "visible" || style.overflowY !== "visible";
    if (hides && el.scrollHeight > el.clientHeight + fontSize * 0.45) {
      push({ text, kind: "clipped-y", detail: `${el.scrollHeight}px in ${el.clientHeight}px (hidden)` });
    }
    if (hides && el.scrollWidth > el.clientWidth + 2) {
      push({ text, kind: "clipped-x", detail: `${el.scrollWidth}px in ${el.clientWidth}px (hidden)` });
    }
  }
  return items;
}

export const OverflowProbe: React.FC<{ enabled: boolean }> = ({ enabled }) => {
  const [handle] = useState(() => (enabled ? delayRender("Measuring text fit") : null));
  useEffect(() => {
    if (handle === null) return;
    let done = false;
    const run = () => {
      if (done) return;
      done = true;
      const root = document.querySelector("[data-st-scene]") ?? document.body;
      console.log(MEASURE_MARKER + JSON.stringify(scanOverflow(root)));
      continueRender(handle);
    };
    // after the brand fonts are in and two frames have laid the text out
    void document.fonts.ready.then(() => requestAnimationFrame(() => requestAnimationFrame(run)));
    const guard = setTimeout(run, 4000);
    return () => clearTimeout(guard);
  }, [handle]);
  return null;
};
