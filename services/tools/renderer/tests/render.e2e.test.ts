/**
 * Real Remotion render. Skipped unless RENDER_E2E=1 (needs Chrome: `npx remotion browser ensure`).
 *   RENDER_E2E=1 npm test
 */
import assert from "node:assert/strict";
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { startFileServer } from "../src/files";
import { inspectMedia } from "../src/inspect";
import { renderStill, renderVideo } from "../src/render";
import { Storage } from "../src/storage";
import type { TaskContext } from "../src/tasks";
import { writeFixture } from "./fixture";

const run = process.env.RENDER_E2E === "1";

test("renders a fixture to mp4 + still, then inspects it", { skip: !run, timeout: 600_000 }, async () => {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), "render-e2e-"));
  const storage = new Storage(root);
  const files = await startFileServer(storage, path.resolve("assets/fonts"));
  const progress: number[] = [];
  const ctx = (signal = new AbortController().signal): TaskContext => ({
    taskId: "e2e",
    storage,
    signal,
    progress: (fraction) => void progress.push(fraction),
  });
  try {
    const props = await writeFixture(root);
    const video = await renderVideo(ctx(), { props, output_file: "out/fixture.mp4", concurrency: 2 }, { storage, files });
    assert.equal(video.frames, 135);
    const stat = await fs.stat(path.join(root, "out/fixture.mp4"));
    assert.ok(stat.size > 10_000);
    assert.ok(progress.some((p) => p > 0.5));

    await renderStill(ctx(), { props, output_file: "out/fixture.jpg", frame: 60 }, { storage, files });
    assert.ok((await fs.stat(path.join(root, "out/fixture.jpg"))).size > 5_000);

    const info = (await inspectMedia(ctx(), {
      file: "out/fixture.mp4",
      frames_dir: "out/frames",
      audio_file: "out/audio.wav",
      frame_count: 3,
    })) as any;
    assert.equal(info.tech.width, 1080);
    assert.equal(info.tech.height, 1920);
    assert.equal(info.tech.video_codec, "h264");
    assert.equal(info.frames.length, 3);
    assert.ok(info.palette.length > 0);
    assert.equal(info.audio_file, "out/audio.wav");
  } finally {
    await files.close();
  }
});

test("measure reports text that overflows its box, and nothing for a fitting scene", { skip: !run, timeout: 600_000 }, async () => {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), "render-measure-"));
  const storage = new Storage(root);
  const files = await startFileServer(storage, path.resolve("assets/fonts"));
  const ctx = (): TaskContext => ({ taskId: "m", storage, signal: new AbortController().signal, progress: () => {} });
  try {
    const props = await writeFixture(root);
    const frame = 40;
    const fits = (await renderStill(ctx(), { props, output_file: "out/fits.jpg", frame, measure: true }, { storage, files })) as any;
    assert.deepEqual(fits.overflow, []);

    const broken = structuredClone(props) as any;
    broken.chapters[0].scene = { layout: "definitionCard", icon: "globe", term: "SIÊUCỰCKỲDÀIKHÔNGNGẮTDÒNGĐƯỢCĐÂUNHÉ", subtitle: "x" };
    const out = (await renderStill(ctx(), { props: broken, output_file: "out/long.jpg", frame, measure: true }, { storage, files })) as any;
    assert.ok(out.overflow.length > 0, "an unbreakable long term must be reported");
    assert.ok(out.overflow.some((o: any) => o.text.includes("SIÊUCỰC")));

    const plain = (await renderStill(ctx(), { props, output_file: "out/plain.jpg", frame }, { storage, files })) as any;
    assert.deepEqual(plain.overflow, []); // without the flag nothing is measured
  } finally {
    await files.close();
  }
});

test("the new layouts render and fit their boxes", { skip: !run, timeout: 600_000 }, async () => {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), "render-layouts-"));
  const storage = new Storage(root);
  const files = await startFileServer(storage, path.resolve("assets/fonts"));
  const ctx = (): TaskContext => ({ taskId: "l", storage, signal: new AbortController().signal, progress: () => {} });
  const scenes: any[] = [
    { layout: "quoteCard", quote: "Chúng tôi muốn AI hiểu được thế giới vật lý, không chỉ văn bản.", author: "Demis Hassabis", role: "CEO Google DeepMind" },
    { layout: "entityGrid", title: "Ai đang làm", items: [{ name: "DeepMind", note: "Genie", icon: "globe" }, { name: "OpenAI", note: "Sora" }, { name: "NVIDIA", icon: "chip" }, { name: "Meta" }, { name: "Runway", note: "Gen-4" }, { name: "Google" }] },
    { layout: "codeSnippet", title: "terminal", lines: ["pip install stensor", "stensor run video.json --fast", "# xong sau 40 giây"], caption: "hai lệnh là đủ" },
    { layout: "beforeAfter", beforeLabel: "TRƯỚC", afterLabel: "SAU", beforeText: "viết từng cảnh bằng tay", afterText: "mô tả một câu, máy dựng cả cảnh", arrowLabel: "nhờ AI" },
  ];
  try {
    const base = await writeFixture(root);
    for (const scene of scenes) {
      const props = structuredClone(base) as any;
      props.chapters[0].scene = scene;
      const out = (await renderStill(ctx(), { props, output_file: `out/${scene.layout}.jpg`, frame: 40, measure: true }, { storage, files })) as any;
      assert.deepEqual(out.overflow, [], scene.layout);
      assert.ok((await fs.stat(path.join(root, `out/${scene.layout}.jpg`))).size > 5_000);
    }
  } finally {
    await files.close();
  }
});

test("cancelling aborts a render", { skip: !run, timeout: 600_000 }, async () => {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), "render-cancel-"));
  const storage = new Storage(root);
  const files = await startFileServer(storage, path.resolve("assets/fonts"));
  const abort = new AbortController();
  try {
    const props = await writeFixture(root, 6);
    const task = renderVideo(
      { taskId: "c", storage, signal: abort.signal, progress: (f) => f > 0.1 && abort.abort() },
      { props, output_file: "out/c.mp4", concurrency: 1 },
      { storage, files },
    );
    await assert.rejects(task);
  } finally {
    await files.close();
  }
});
