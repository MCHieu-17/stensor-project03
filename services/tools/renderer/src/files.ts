import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import type { AddressInfo } from "node:net";
import type { Storage } from "./storage";

const MIME: Record<string, string> = {
  ".mp3": "audio/mpeg",
  ".wav": "audio/wav",
  ".m4a": "audio/mp4",
  ".mp4": "video/mp4",
  ".jpg": "image/jpeg",
  ".png": "image/png",
  ".ttf": "font/ttf",
  ".woff2": "font/woff2",
};

export interface FileServer {
  base: string;
  close(): Promise<void>;
}

/**
 * Loopback-only file server with HTTP Range support. Remotion's headless browser pulls chapter
 * audio (from storage) and brand fonts from here; nothing outside these two roots is reachable.
 */
export async function startFileServer(storage: Storage, fontsDir: string): Promise<FileServer> {
  const server = http.createServer((req, res) => {
    res.setHeader("Access-Control-Allow-Origin", "*");
    const pathname = decodeURIComponent((req.url ?? "/").split("?")[0]);
    let file: string | null = null;
    try {
      if (pathname.startsWith("/storage/")) file = storage.resolve(pathname.slice(9));
      else if (pathname.startsWith("/fonts/")) {
        const name = path.basename(pathname);
        file = path.join(fontsDir, name);
      }
    } catch {
      file = null;
    }
    if (!file || (req.method !== "GET" && req.method !== "HEAD")) {
      res.writeHead(404).end();
      return;
    }
    fs.stat(file, (err, stat) => {
      if (err || !stat.isFile()) {
        res.writeHead(404).end();
        return;
      }
      const type = MIME[path.extname(file!).toLowerCase()] ?? "application/octet-stream";
      const range = /^bytes=(\d*)-(\d*)$/.exec(req.headers.range ?? "");
      let start = 0;
      let end = stat.size - 1;
      let status = 200;
      if (range && (range[1] || range[2])) {
        if (range[1]) {
          start = Number(range[1]);
          if (range[2]) end = Math.min(end, Number(range[2]));
        } else {
          start = Math.max(0, stat.size - Number(range[2]));
        }
        if (start > end || start >= stat.size) {
          res.writeHead(416, { "Content-Range": `bytes */${stat.size}` }).end();
          return;
        }
        status = 206;
      }
      const headers: Record<string, string | number> = {
        "Content-Type": type,
        "Accept-Ranges": "bytes",
        "Content-Length": end - start + 1,
      };
      if (status === 206) headers["Content-Range"] = `bytes ${start}-${end}/${stat.size}`;
      res.writeHead(status, headers);
      if (req.method === "HEAD") return void res.end();
      fs.createReadStream(file!, { start, end }).pipe(res);
    });
  });

  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  const { port } = server.address() as AddressInfo;
  return {
    base: `http://127.0.0.1:${port}`,
    close: () => new Promise((resolve) => server.close(() => resolve())),
  };
}
