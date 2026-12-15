/** Renders `<dir>/props.json` (see scripts/motion_check.py) and prints the measured motion of the result. */
import fs from "node:fs/promises";
import path from "node:path";
import { startFileServer } from "../src/files";
import { inspectMedia } from "../src/inspect";
import { renderVideo } from "../src/render";
import { Storage } from "../src/storage";

const root = process.argv[2];
const storage = new Storage(root);
const files = await startFileServer(storage, path.resolve("assets/fonts"));
const ctx: any = { taskId: "m4", storage, signal: new AbortController().signal, progress: () => {} };
try {
  const props = JSON.parse(await fs.readFile(path.join(root, "props.json"), "utf8"));
  const t0 = Date.now();
  const out: any = await renderVideo(ctx, { props, output_file: "out/m4.mp4", concurrency: 4 }, { storage, files });
  console.log("rendered", out.frames, "frames in", Math.round((Date.now() - t0) / 1000), "s");
  const info: any = await inspectMedia(ctx, { file: "out/m4.mp4", frames_dir: "out/frames", frame_count: 4, motion_strips: 3 });
  const { energy, peaks, ...rest } = info.motion;
  console.log(JSON.stringify({ ...rest, peaks, duration: info.tech.duration_sec, cuts: info.scene_cuts.length }, null, 1));
  await fs.cp(path.join(root, "out/frames"), path.join(root, "kept-frames"), { recursive: true });
} finally {
  await files.close();
}
