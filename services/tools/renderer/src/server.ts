import { createServer } from "node:http";

const PORT = Number(process.env.PORT ?? 8003);

const manifest = {
  name: "renderer",
  department: "tools",
  version: "0.1.0",
  capabilities: [] as unknown[],
};

function send(res: import("node:http").ServerResponse, status: number, body: unknown): void {
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
}

createServer((req, res) => {
  if (req.method === "GET" && req.url === "/health") return send(res, 200, { status: "ok", name: manifest.name });
  if (req.method === "GET" && req.url === "/manifest") return send(res, 200, manifest);
  send(res, 404, { error: "not_found" });
}).listen(PORT, "0.0.0.0", () => console.log(`[renderer] listening on :${PORT}`));
