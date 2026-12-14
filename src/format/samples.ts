import crypto from "node:crypto";
import fs from "node:fs";
import fsp from "node:fs/promises";
import path from "node:path";
import { DATA_DIR, ROOT, readJson, writeJsonAtomic, withNamedLock } from "../core/store";
import { nowIso } from "../core/util";
import { sampleRecordSchema, type SampleRecord } from "./schema";
import { z } from "zod";

export const VIDEOS_DIR = path.join(ROOT, "videos");
export const SAMPLES_DIR = path.join(DATA_DIR, "samples");
const INDEX_FILE = path.join(SAMPLES_DIR, "index.json");
const VIDEO_EXTENSIONS = new Set([".mp4", ".mov", ".m4v", ".webm", ".mkv"]);

const indexSchema = z
  .object({
    schemaVersion: z.literal(1),
    samples: z.array(sampleRecordSchema),
  })
  .strict();

type SampleIndex = z.infer<typeof indexSchema>;

export async function ensureSampleDirs(): Promise<void> {
  await Promise.all([
    fsp.mkdir(VIDEOS_DIR, { recursive: true }),
    fsp.mkdir(SAMPLES_DIR, { recursive: true }),
  ]);
}

async function readIndex(): Promise<SampleIndex> {
  try {
    return indexSchema.parse(await readJson<unknown>(INDEX_FILE));
  } catch {
    return { schemaVersion: 1, samples: [] };
  }
}

async function writeIndex(index: SampleIndex): Promise<void> {
  await ensureSampleDirs();
  await writeJsonAtomic(INDEX_FILE, indexSchema.parse(index));
}

export async function listSamples(): Promise<SampleRecord[]> {
  const index = await readIndex();
  return [...index.samples].sort((a, b) => b.uploadedAt.localeCompare(a.uploadedAt));
}

export async function getSample(id: string): Promise<SampleRecord | null> {
  const index = await readIndex();
  return index.samples.find((sample) => sample.id === id) ?? null;
}

export async function saveSample(sample: SampleRecord): Promise<void> {
  await withNamedLock("samples", async () => {
    const index = await readIndex();
    const samples = index.samples.filter((item) => item.id !== sample.id);
    samples.push(sampleRecordSchema.parse(sample));
    await writeIndex({ schemaVersion: 1, samples });
  });
}

export async function deleteSample(id: string, removeFile: boolean): Promise<void> {
  await withNamedLock("samples", async () => {
    const index = await readIndex();
    const sample = index.samples.find((item) => item.id === id);
    if (!sample) return;
    await writeIndex({
      schemaVersion: 1,
      samples: index.samples.filter((item) => item.id !== id),
    });
    await fsp.rm(path.join(SAMPLES_DIR, id), { recursive: true, force: true }).catch(() => undefined);
    if (removeFile) {
      const file = safeSamplePath(sample);
      if (file) await fsp.rm(file, { force: true }).catch(() => undefined);
    }
  });
}

export function safeSamplePath(sample: SampleRecord): string | null {
  const root = path.resolve(VIDEOS_DIR);
  const file = path.resolve(ROOT, sample.relativePath);
  return file.startsWith(root + path.sep) ? file : null;
}

export async function hashFile(file: string): Promise<{ hash: string; size: number }> {
  return new Promise((resolve, reject) => {
    const hash = crypto.createHash("sha256");
    let size = 0;
    fs.createReadStream(file)
      .on("data", (chunk) => {
        hash.update(chunk);
        size += chunk.length;
      })
      .on("error", reject)
      .on("end", () => resolve({ hash: hash.digest("hex"), size }));
  });
}

/** Registers a file already inside `videos/`, deduplicating by SHA-256. */
export async function registerSampleFile(file: string): Promise<SampleRecord> {
  await ensureSampleDirs();
  const absolute = path.resolve(file);
  const root = path.resolve(VIDEOS_DIR);
  if (!absolute.startsWith(root + path.sep)) {
    throw new Error("Video mẫu phải nằm trong thư mục videos/.");
  }
  const relative = path.relative(ROOT, absolute).replace(/\\/g, "/");
  const { hash, size } = await hashFile(absolute);
  const id = `sample-${hash.slice(0, 8)}`;

  return withNamedLock("samples", async () => {
    const index = await readIndex();
    const existing = index.samples.find((sample) => sample.hash === hash);
    if (existing) return existing;
    const record: SampleRecord = {
      schemaVersion: 1,
      id,
      fileName: path.basename(absolute),
      relativePath: relative,
      hash,
      size,
      uploadedAt: nowIso(),
      status: "queued",
    };
    await writeIndex({ schemaVersion: 1, samples: [...index.samples, record] });
    return record;
  });
}

export async function scanVideosFolder(): Promise<SampleRecord[]> {
  await ensureSampleDirs();
  const entries = await fsp.readdir(VIDEOS_DIR, { withFileTypes: true });
  const found: SampleRecord[] = [];
  for (const entry of entries) {
    if (!entry.isFile()) continue;
    if (!VIDEO_EXTENSIONS.has(path.extname(entry.name).toLowerCase())) continue;
    found.push(await registerSampleFile(path.join(VIDEOS_DIR, entry.name)));
  }
  return found;
}

export async function recoverStaleSamples(): Promise<void> {
  const index = await readIndex();
  const stale = index.samples.filter((sample) => sample.status === "processing");
  if (!stale.length) return;
  await withNamedLock("samples", async () => {
    const fresh = await readIndex();
    await writeIndex({
      schemaVersion: 1,
      samples: fresh.samples.map((sample) =>
        sample.status === "processing"
          ? { ...sample, status: "queued" as const, error: undefined }
          : sample,
      ),
    });
  });
}
