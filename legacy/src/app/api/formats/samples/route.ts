import fs from "node:fs";
import fsp from "node:fs/promises";
import path from "node:path";
import { Readable } from "node:stream";
import { pipeline } from "node:stream/promises";
import { apiError } from "@/core/api";
import { shortId, slugify } from "@/core/util";
import { VIDEOS_DIR, listSamples, registerSampleFile } from "@/format/samples";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const ALLOWED = new Set([".mp4", ".mov", ".m4v", ".webm", ".mkv"]);

function maxBytes(): number {
  const mb = Number(process.env.SAMPLE_MAX_MB ?? 300);
  return (Number.isFinite(mb) && mb > 0 ? mb : 300) * 1024 * 1024;
}

export async function GET() {
  try {
    return Response.json({ samples: await listSamples() });
  } catch (error) {
    return apiError(error);
  }
}

/**
 * Streams the video straight to disk instead of buffering a multipart body in
 * memory. The browser sends the File as the request body.
 */
export async function POST(request: Request) {
  let temp: string | null = null;
  let finalFile: string | null = null;
  try {
    const rawName = request.headers.get("x-filename") ?? "sample.mp4";
    const original = (() => {
      try {
        return decodeURIComponent(rawName).normalize("NFC");
      } catch {
        return rawName.normalize("NFC");
      }
    })();
    const ext = path.extname(original).toLowerCase();
    if (!ALLOWED.has(ext)) {
      throw new Error("Chỉ nhận video .mp4, .mov, .m4v, .webm hoặc .mkv.");
    }
    const length = Number(request.headers.get("content-length") ?? 0);
    if (length > maxBytes()) {
      throw new Error(`Video vượt giới hạn ${Math.round(maxBytes() / 1024 / 1024)}MB.`);
    }
    if (!request.body) throw new Error("Không nhận được dữ liệu video.");

    await fsp.mkdir(VIDEOS_DIR, { recursive: true });
    const base = slugify(path.basename(original, ext), "sample");
    finalFile = path.join(VIDEOS_DIR, `${base}-${shortId(3)}${ext}`);
    temp = path.join(VIDEOS_DIR, `.upload-${shortId(4)}.tmp`);

    let written = 0;
    const body = Readable.fromWeb(request.body as never);
    body.on("data", (chunk: Buffer) => {
      written += chunk.length;
      if (written > maxBytes()) body.destroy(new Error("Video vượt giới hạn dung lượng."));
    });
    await pipeline(body, fs.createWriteStream(temp));
    if (written === 0) throw new Error("Tệp video rỗng.");
    await fsp.rename(temp, finalFile);
    temp = null;

    const sample = await registerSampleFile(finalFile);
    const sampleFile = path.join(VIDEOS_DIR, path.basename(sample.relativePath));
    if (sampleFile !== path.resolve(finalFile)) {
      // Same bytes already exist in the library: keep the original file.
      await fsp.rm(finalFile, { force: true }).catch(() => undefined);
    }
    return Response.json({ sample }, { status: 201 });
  } catch (error) {
    if (temp) await fsp.rm(temp, { force: true }).catch(() => undefined);
    if (finalFile) await fsp.rm(finalFile, { force: true }).catch(() => undefined);
    return apiError(error);
  }
}
