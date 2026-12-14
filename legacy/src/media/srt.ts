import type { RenderChapter } from "../video/spec";

function timecode(seconds: number): string {
  const total = Math.max(0, seconds);
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = Math.floor(total % 60);
  const ms = Math.round((total - Math.floor(total)) * 1000);
  return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(s).padStart(
    2,
    "0",
  )},${String(ms).padStart(3, "0")}`;
}

/** Builds an SRT from the real TTS alignment (word timings), 1–2 lines per cue. */
export function buildSrt(chapters: RenderChapter[]): string {
  const fps = 30;
  const cues: string[] = [];
  let index = 1;

  for (const chapter of chapters) {
    const lead = chapter.leadFrames / fps;
    const words = chapter.words;
    if (!words.length) continue;

    let bucket: typeof words = [];
    const flush = () => {
      if (!bucket.length) return;
      const text = bucket.map((w) => w.text).join(" ");
      const start = lead + bucket[0].start;
      const end = lead + bucket[bucket.length - 1].end;
      cues.push(
        `${index}\n${timecode(start)} --> ${timecode(Math.max(end, start + 0.4))}\n${wrap(text)}\n`,
      );
      index += 1;
      bucket = [];
    };

    for (const word of words) {
      const preview = [...bucket, word].map((w) => w.text).join(" ");
      if (bucket.length >= 7 || preview.length > 42) flush();
      bucket.push(word);
    }
    flush();
  }

  return cues.join("\n");
}

function wrap(text: string): string {
  if (text.length <= 42) return text;
  const words = text.split(" ");
  const mid = Math.ceil(words.length / 2);
  return `${words.slice(0, mid).join(" ")}\n${words.slice(mid).join(" ")}`;
}
