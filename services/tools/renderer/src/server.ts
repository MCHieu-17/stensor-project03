import http from "node:http";
import { timingSafeEqual } from "node:crypto";
import { ZodError, z } from "zod";
import { config } from "./config";
import { capabilities } from "./capabilities";
import { startFileServer } from "./files";
import { Storage } from "./storage";
import {
  HttpEventSink,
  TaskRunner,
  UnknownCapability,
  type Capability,
  type EventSink,
  type TaskEnvelope,
} from "./tasks";

const NAME = "renderer";

export function manifest(caps: Map<string, Capability<any>>) {
  return {
    name: NAME,
    department: "tools",
    version: "0.1.0",
    protocol_version: "1", // Agent Contract version (stensor_contracts.PROTOCOL_VERSION)
    capabilities: [...caps.values()].map((cap) => ({
      name: cap.name,
      description: cap.description,
      max_concurrency: cap.maxConcurrency,
      input_schema: z.toJSONSchema(cap.input, { unrepresentable: "any" }),
      output_schema: {},
    })),
  };
}

function send(res: http.ServerResponse, status: number, body: unknown): void {
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
}

async function readJson(req: http.IncomingMessage, limit = 50_000_000): Promise<unknown> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const chunk of req) {
    size += chunk.length;
    if (size > limit) throw new Error("body too large");
    chunks.push(chunk as Buffer);
  }
  return chunks.length ? JSON.parse(Buffer.concat(chunks).toString("utf8")) : {};
}

function authorized(req: http.IncomingMessage, token: string): boolean {
  const given = Buffer.from(req.headers.authorization ?? "");
  const expected = Buffer.from(`Bearer ${token}`);
  return given.length === expected.length && timingSafeEqual(given, expected);
}

export function createApp(runner: TaskRunner, caps: Map<string, Capability<any>>, token: string) {
  const info = manifest(caps);
  return http.createServer(async (req, res) => {
    try {
      const url = new URL(req.url ?? "/", "http://localhost");
      const path = url.pathname;
      if (req.method === "GET" && path === "/health") return send(res, 200, { status: "ok", name: NAME });
      if (req.method === "GET" && path === "/manifest") return send(res, 200, info);

      if (!path.startsWith("/v1/tasks")) return send(res, 404, { detail: "not found" });
      if (!authorized(req, token)) return send(res, 401, { detail: "invalid internal token" });

      if (req.method === "POST" && path === "/v1/tasks") {
        const envelope = (await readJson(req)) as TaskEnvelope;
        if (!envelope?.task_id || !envelope.capability) {
          return send(res, 422, { detail: "task_id and capability are required" });
        }
        return send(res, 202, runner.submit({ ...envelope, input: envelope.input ?? {} }));
      }
      const match = /^\/v1\/tasks\/([^/]+)(\/cancel)?$/.exec(path);
      if (match) {
        const id = decodeURIComponent(match[1]);
        if (req.method === "GET" && !match[2]) {
          const state = runner.get(id);
          return state ? send(res, 200, state) : send(res, 404, { detail: "task not found" });
        }
        if (req.method === "POST" && match[2]) {
          const state = runner.cancel(id);
          return state ? send(res, 200, state) : send(res, 404, { detail: "task not found" });
        }
      }
      return send(res, 404, { detail: "not found" });
    } catch (error) {
      if (error instanceof UnknownCapability) return send(res, 404, { detail: `unknown capability: ${error.message}` });
      if (error instanceof ZodError) return send(res, 422, { detail: error.issues });
      if (error instanceof SyntaxError) return send(res, 400, { detail: "invalid JSON" });
      console.error("[renderer] request failed:", error);
      return send(res, 500, { detail: "internal error" });
    }
  });
}

export async function main(sink: EventSink = new HttpEventSink(config.internalToken)): Promise<void> {
  const storage = new Storage(config.storageRoot);
  const files = await startFileServer(storage, config.fontsDir);
  const caps = capabilities({ storage, files });
  const runner = new TaskRunner(caps, sink, storage);
  const server = createApp(runner, caps, config.internalToken).listen(config.port, "0.0.0.0", () =>
    console.log(`[renderer] listening on :${config.port} (files ${files.base})`),
  );
  const stop = async () => {
    server.close();
    await runner.shutdown();
    await files.close();
    process.exit(0);
  };
  process.on("SIGTERM", stop);
  process.on("SIGINT", stop);
}

if (import.meta.url === `file://${process.argv[1]}`) void main();
