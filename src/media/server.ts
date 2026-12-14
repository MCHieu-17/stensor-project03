import fs from "node:fs";
import fsp from "node:fs/promises";
import http from "node:http";
import path from "node:path";
import { ACCEPTED_DIR, CACHE_DIR, PROJECTS_DIR, PUBLIC_DIR, TTS_CACHE_DIR } from "../core/store";

const MIME: Record<string, string> = {
  ".mp3": "audio/mpeg",
  ".wav": "audio/wav",
  ".m4a": "audio/mp4",
  ".mp4": "video/mp4",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".png": "image/png",
  ".ttf": "font/ttf",
  ".woff2": "font/woff2",
  ".srt": "text/plain; charset=utf-8",
  ".json": "application/json; charset=utf-8",
};

export interface MediaServer {
  base: string;
  port: number;
  close: () => Promise<void>;
}

function resolveInside(baseDir: string, relative: string): string | null {
  const clean = decodeURIComponent(relative).replace(/\\/g, "/").replace(/^\/+/, "");
  if (clean.split("/").includes("..")) return null;
  const file = path.resolve(baseDir, clean);
  const root = path.resolve(baseDir);
  return file.startsWith(root + path.sep) || file === root ? file : null;
}

function routeFor(urlPath: string): string | null {
  if (urlPath.startsWith("/fonts/"))
    return resolveInside(path.join(PUBLIC_DIR, "fonts"), urlPath.slice(7));
  if (urlPath.startsWith("/tts/")) return resolveInside(TTS_CACHE_DIR, urlPath.slice(5));
  if (urlPath.startsWith("/bgm/")) return resolveInside(path.join(CACHE_DIR, "bgm"), urlPath.slice(5));
  if (urlPath.startsWith("/projects/")) return resolveInside(PROJECTS_DIR, urlPath.slice(10));
  if (urlPath.startsWith("/accepted/")) return resolveInside(ACCEPTED_DIR, urlPath.slice(10));
  return null;
}

/**
 * Small static file server with HTTP Range support. Remotion's headless
 * browser pulls chapter audio + fonts from here, and the <video> tag in the
 * review UI streams rendered videos from the same place.
 */
export async function startMediaServer(
  port: number,
  status?: () => Record<string, unknown>,
): Promise<MediaServer> {
  const server = http.createServer(async (req, res) => {
    res.setHeader("Access-Control-Allow-Origin", "*");
    res.setHeader("Access-Control-Allow-Headers", "Range, Content-Type");
    res.setHeader("Access-Control-Expose-Headers", "Content-Length, Content-Range, Accept-Ranges");

    if (req.method === "OPTIONS") {
      res.writeHead(204);
      res.end();
      return;
    }

    const url = new URL(req.url ?? "/", "http://127.0.0.1");
    if (url.pathname === "/health") {
      res.writeHead(200, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ ok: true, ...(status?.() ?? {}) }));
      return;
    }

    const file = routeFor(url.pathname);
    if (!file) {
      res.writeHead(404, { "Content-Type": "text/plain" });
      res.end("Not found");
      return;
    }

    try {
      const stat = await fsp.stat(file);
      if (!stat.isFile()) throw new Error("not a file");

      const contentType = MIME[path.extname(file).toLowerCase()] ?? "application/octet-stream";
      const range = req.headers.range;

      if (range) {
        const match = /^bytes=(\d*)-(\d*)$/.exec(range.trim());
        if (match) {
          const start = match[1] ? Number(match[1]) : 0;
          const rawEnd = match[2] ? Number(match[2]) : stat.size - 1;
          const end = Math.min(rawEnd, stat.size - 1);
          if (start <= end && start < stat.size) {
            res.writeHead(206, {
              "Content-Type": contentType,
              "Accept-Ranges": "bytes",
              "Content-Range": `bytes ${start}-${end}/${stat.size}`,
              "Content-Length": end - start + 1,
            });
            fs.createReadStream(file, { start, end }).pipe(res);
            return;
          }
          res.writeHead(416, { "Content-Range": `bytes */${stat.size}` });
          res.end();
          return;
        }
      }

      res.writeHead(200, {
        "Content-Type": contentType,
        "Accept-Ranges": "bytes",
        "Content-Length": stat.size,
      });
      if (req.method === "HEAD") {
        res.end();
        return;
      }
      fs.createReadStream(file).pipe(res);
    } catch {
      res.writeHead(404, { "Content-Type": "text/plain" });
      res.end("Not found");
    }
  });

  await new Promise<void>((resolve, reject) => {
    const onError = (error: NodeJS.ErrnoException) => {
      server.removeListener("listening", onListening);
      reject(error);
    };
    const onListening = () => {
      server.removeListener("error", onError);
      resolve();
    };
    server.once("error", onError);
    server.once("listening", onListening);
    server.listen(port, "127.0.0.1");
  });

  return {
    port,
    base: `http://127.0.0.1:${port}`,
    close: () =>
      new Promise<void>((resolve) => {
        server.close(() => resolve());
      }),
  };
}
