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

const MOTION_SCENES: any[] = [
  { layout: "kineticText", lines: ["SẼ KHÁC", "chỉ sau 2 năm"], accent: 0, enter: "pop", note: "theo dự báo" },
  { layout: "barChart", title: "Thời gian huấn luyện", unit: "giờ", bars: [{ label: "Cũ", value: 120 }, { label: "Mới", value: 62 }, { label: "Tối ưu", value: 18, display: "18 giờ" }] },
  { layout: "checklist", title: "Cần chuẩn bị", items: [{ text: "Dữ liệu sạch" }, { text: "Một mục tiêu rõ" }, { text: "Không cần GPU", done: false }] },
  { layout: "chatBubbles", messages: [{ who: "user", text: "Vẽ cho tôi một ngôi làng trên núi tuyết" }, { who: "ai", text: "Xong rồi, đây là cảnh làng lúc hoàng hôn." }] },
  { layout: "processFlow", title: "Từ câu lệnh tới video", steps: [{ label: "Viết lệnh", icon: "document" }, { label: "Mô hình đọc", icon: "chip" }, { label: "Dựng cảnh", icon: "world-grid" }, { label: "Xuất video", icon: "play" }] },
  {
    layout: "canvas",
    elements: [
      { kind: "number", x: 1, y: 1, w: 6, h: 3, text: "867", unit: "tham số", tone: "coral", enter: "countUp", emphasis: "underline" },
      { kind: "icon", x: 8, y: 1, w: 3, h: 3, icon: "chip", enter: "pop", loop: "float" },
      { kind: "arrow", x: 2, y: 5, w: 8, h: 1, direction: "right", tone: "navy", enter: "draw" },
      { kind: "shape", x: 1, y: 7, w: 5, h: 2, shape: "pill", tone: "yellow", text: "nhỏ gọn", enter: "draw" },
      { kind: "text", x: 6, y: 7, w: 5, h: 2, text: "chạy được trên laptop", tone: "navy", enter: "typewriter", emphasis: "circle" },
    ],
  },
];

test("the motion layouts render and fit their boxes, at the start and at the end of the shot", { skip: !run, timeout: 600_000 }, async () => {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), "render-motion-"));
  const storage = new Storage(root);
  const files = await startFileServer(storage, path.resolve("assets/fonts"));
  const ctx = (): TaskContext => ({ taskId: "mo", storage, signal: new AbortController().signal, progress: () => {} });
  try {
    const base = await writeFixture(root, 4);
    for (const scene of MOTION_SCENES) {
      const props = structuredClone(base) as any;
      props.chapters[0].scene = scene;
      for (const frame of [20, 100]) {
        const out = (await renderStill(ctx(), { props, output_file: `out/${scene.layout}-${frame}.jpg`, frame, measure: true }, { storage, files })) as any;
        assert.deepEqual(out.overflow, [], `${scene.layout}@${frame}`);
      }
    }
    if (process.env.KEEP_STILLS) await fs.cp(path.join(root, "out"), process.env.KEEP_STILLS, { recursive: true });
  } finally {
    await files.close();
  }
});

test("a chapter with shots, cues and transitions renders", { skip: !run, timeout: 600_000 }, async () => {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), "render-shots-"));
  const storage = new Storage(root);
  const files = await startFileServer(storage, path.resolve("assets/fonts"));
  const ctx = (): TaskContext => ({ taskId: "sh", storage, signal: new AbortController().signal, progress: () => {} });
  try {
    const props = (await writeFixture(root, 4)) as any;
    const chapter = props.chapters[0];
    chapter.scene = MOTION_SCENES[0];
    chapter.shots = [
      { startFrame: 0, scene: MOTION_SCENES[0], enter: "pop", camera: "push", cues: [{ frame: 40, effect: "punch" }] },
      { startFrame: 50, scene: MOTION_SCENES[1], enter: "slideUp", transition: "slide", camera: "drift", cues: [] },
      { startFrame: 90, scene: MOTION_SCENES[5], transition: "clock", cues: [{ frame: 100, effect: "flash" }] },
    ];
    for (const frame of [5, 52, 55, 95, 110]) {
      const out = (await renderStill(ctx(), { props, output_file: `out/shots-${frame}.jpg`, frame }, { storage, files })) as any;
      assert.ok((await fs.stat(path.join(root, out.file))).size > 5_000, `frame ${frame}`);
    }
    if (process.env.KEEP_STILLS) await fs.cp(path.join(root, "out"), process.env.KEEP_STILLS, { recursive: true });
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
