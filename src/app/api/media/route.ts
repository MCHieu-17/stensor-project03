import fs from "node:fs";
import fsp from "node:fs/promises";
import path from "node:path";
import { Readable } from "node:stream";
import { ACCEPTED_DIR, PROJECTS_DIR } from "@/core/store";
import { apiError } from "@/core/api";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const MIME: Record<string, string> = {
  ".mp4": "video/mp4",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".png": "image/png",
  ".srt": "text/plain; charset=utf-8",
  ".json": "application/json; charset=utf-8",
};

function inside(base: string, relative: string): string | null {
  const clean = relative.replace(/\\/g, "/").replace(/^\/+/, "");
  if (clean.split("/").includes("..")) return null;
  const file = path.resolve(base, clean);
  const root = path.resolve(base);
  return file.startsWith(root + path.sep) ? file : null;
}

export async function GET(request: Request) {
  try {
    const url = new URL(request.url);
    const projectPath = url.searchParams.get("p");
    const acceptedPath = url.searchParams.get("a");
    const file = projectPath
      ? inside(PROJECTS_DIR, projectPath)
      : acceptedPath
        ? inside(ACCEPTED_DIR, acceptedPath)
        : null;
    if (!file) return new Response("Not found", { status: 404 });

    const stat = await fsp.stat(file);
    const type = MIME[path.extname(file).toLowerCase()] ?? "application/octet-stream";
    const range = request.headers.get("range");

    if (range) {
      const match = /^bytes=(\d*)-(\d*)$/.exec(range.trim());
      if (match) {
        const start = match[1] ? Number(match[1]) : 0;
        const end = Math.min(match[2] ? Number(match[2]) : stat.size - 1, stat.size - 1);
        if (start <= end && start < stat.size) {
          const stream = Readable.toWeb(
            fs.createReadStream(file, { start, end }),
          ) as unknown as ReadableStream;
          return new Response(stream, {
            status: 206,
            headers: {
              "Content-Type": type,
              "Accept-Ranges": "bytes",
              "Content-Range": `bytes ${start}-${end}/${stat.size}`,
              "Content-Length": String(end - start + 1),
              "Cache-Control": "no-store",
            },
          });
        }
        return new Response(null, {
          status: 416,
          headers: { "Content-Range": `bytes */${stat.size}` },
        });
      }
    }

    const stream = Readable.toWeb(fs.createReadStream(file)) as unknown as ReadableStream;
    return new Response(stream, {
      headers: {
        "Content-Type": type,
        "Content-Length": String(stat.size),
        "Accept-Ranges": "bytes",
        "Cache-Control": "no-store",
      },
    });
  } catch (error) {
    return apiError(error);
  }
}
