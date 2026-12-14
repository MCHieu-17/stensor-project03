import { useEffect, useState } from "react";
import { cancelRender, continueRender, delayRender } from "remotion";
import { C, FONT_FILES } from "./theme";

let loadedBase: string | null = null;
let loadPromise: Promise<void> | null = null;

async function loadFonts(mediaBase: string): Promise<void> {
  if (loadedBase === mediaBase && loadPromise) return loadPromise;
  loadedBase = mediaBase;
  loadPromise = (async () => {
    await Promise.all(
      FONT_FILES.map(async (font) => {
        const face = new FontFace(
          font.family,
          `url("${mediaBase}/fonts/${font.file}") format("truetype")`,
          { weight: font.weight, style: "normal" },
        );
        await face.load();
        document.fonts.add(face);
      }),
    );
  })();
  return loadPromise;
}

/** Loads the three brand font families before the first frame is captured. */
export function useBrandFonts(mediaBase: string): void {
  const [handle] = useState(() => delayRender("Loading stensor brand fonts"));

  useEffect(() => {
    if (!mediaBase) {
      continueRender(handle);
      return;
    }
    let cancelled = false;
    loadFonts(mediaBase)
      .then(() => {
        if (!cancelled) continueRender(handle);
      })
      .catch((error) => {
        cancelRender(error instanceof Error ? error : new Error(String(error)));
      });
    return () => {
      cancelled = true;
    };
  }, [mediaBase, handle]);
}
