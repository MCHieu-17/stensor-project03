import fs from "node:fs/promises";
import path from "node:path";
import OpenAI from "openai";
import type { ZodType } from "zod";
import { LOGS_DIR } from "../store";
import { nowIso, truncate } from "../util";

let client: OpenAI | null = null;

export function isMockAgents(): boolean {
  return process.env.MOCK_AGENTS === "1";
}

function getClient(): OpenAI {
  const apiKey = process.env.OPENAI_API_KEY?.trim();
  if (!apiKey) {
    throw new Error(
      "Thiếu OPENAI_API_KEY. Hãy copy .env.example thành .env.local và điền key (OpenAI-compatible).",
    );
  }
  if (!client) {
    client = new OpenAI({
      apiKey,
      baseURL: process.env.OPENAI_BASE_URL?.trim() || undefined,
      timeout: Number(process.env.OPENAI_TIMEOUT_MS ?? 180_000),
      maxRetries: 2,
    });
  }
  return client;
}

/** Extracts the first balanced JSON object from a model reply. */
export function extractJson(text: string): string {
  let out = text.trim();
  const fence = out.match(/```(?:json)?\s*([\s\S]*?)```/i);
  if (fence) out = fence[1].trim();

  const start = out.indexOf("{");
  if (start < 0) throw new Error("Model không trả về JSON object.");

  let depth = 0;
  let inString = false;
  let escaped = false;
  for (let i = start; i < out.length; i += 1) {
    const ch = out[i];
    if (inString) {
      if (escaped) escaped = false;
      else if (ch === "\\") escaped = true;
      else if (ch === '"') inString = false;
      continue;
    }
    if (ch === '"') inString = true;
    else if (ch === "{") depth += 1;
    else if (ch === "}") {
      depth -= 1;
      if (depth === 0) return out.slice(start, i + 1);
    }
  }
  throw new Error("JSON trả về bị cắt cụt (không cân bằng ngoặc).");
}

type CallOptions<T> = {
  label: string;
  system: string;
  user: string;
  schema: ZodType<T>;
  temperature?: number;
};

type ChatMessage = { role: "system" | "user" | "assistant"; content: string };

async function callOnce(
  messages: ChatMessage[],
  options: CallOptions<unknown>,
): Promise<string> {
  const openai = getClient();
  const mode = process.env.OPENAI_JSON_MODE ?? "json_object";
  const base: Record<string, unknown> = {
    model: process.env.OPENAI_MODEL?.trim() || "gpt-4.1",
    messages,
    temperature: options.temperature ?? 0.6,
    max_tokens: 8000,
  };
  if (mode === "json_object") base.response_format = { type: "json_object" };

  const attempt = async (body: Record<string, unknown>) => {
    const res = await openai.chat.completions.create(body as never);
    return {
      content: res.choices[0]?.message?.content ?? "",
      usage: res.usage,
    };
  };

  let result;
  try {
    result = await attempt(base);
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    const retryBody = { ...base };
    let retry = false;
    if (/temperature|max_tokens|max_completion_tokens|Unsupported parameter/i.test(message)) {
      retry = true;
      delete retryBody.temperature;
      delete retryBody.max_tokens;
    }
    if (!retry) throw error;
    result = await attempt(retryBody);
  }

  await fs.mkdir(LOGS_DIR, { recursive: true });
  const stamp = nowIso().replace(/[:.]/g, "-");
  await fs
    .writeFile(
      path.join(LOGS_DIR, `${options.label}-${stamp}.json`),
      JSON.stringify({ at: nowIso(), messages, content: result.content, usage: result.usage }, null, 2),
      "utf8",
    )
    .catch(() => undefined);

  return result.content;
}

/**
 * Calls an OpenAI-compatible chat model and returns validated JSON.
 * One repair round is attempted when the reply is invalid.
 */
export async function completeJson<T>(options: CallOptions<T>): Promise<T> {
  const messages: ChatMessage[] = [
    { role: "system", content: options.system },
    { role: "user", content: options.user },
  ];

  let raw = await callOnce(messages, options);
  let lastError: Error | null = null;

  for (let i = 0; i < 2; i += 1) {
    try {
      const json = JSON.parse(extractJson(raw));
      const parsed = options.schema.safeParse(json);
      if (parsed.success) return parsed.data;
      lastError = new Error(
        parsed.error.issues
          .map((issue) => `${issue.path.join(".") || "(root)"}: ${issue.message}`)
          .join(" | "),
      );
    } catch (error) {
      lastError = error instanceof Error ? error : new Error(String(error));
    }

    if (i === 1) break;
    console.warn(`[llm:${options.label}] JSON lỗi, gọi sửa lỗi: ${lastError.message}`);
    messages.push({ role: "assistant", content: truncate(raw, 6000) });
    messages.push({
      role: "user",
      content: `JSON trên không hợp lệ hoặc sai schema. Lỗi cụ thể:\n${lastError.message}\n\nHãy trả lại DUY NHẤT một JSON object hợp lệ, đúng schema, không giải thích, không markdown.`,
    });
    raw = await callOnce(messages, options);
  }

  throw new Error(`Không nhận được JSON hợp lệ từ model: ${lastError?.message ?? "unknown"}`);
}
