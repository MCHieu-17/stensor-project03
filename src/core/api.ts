import { ZodError } from "zod";

export function apiError(error: unknown): Response {
  if (error instanceof ZodError) {
    const message = error.issues
      .map((issue) => `${issue.path.join(".") || "body"}: ${issue.message}`)
      .join("; ");
    return Response.json({ error: message }, { status: 400 });
  }

  const message = error instanceof Error ? error.message : String(error);
  let status = 500;
  if (/không tìm thấy/i.test(message)) status = 404;
  else if (/bắt buộc|vui lòng|phải|chưa sẵn sàng|đã chọn|đang chạy|không hợp lệ/i.test(message))
    status = 409;
  else if (/Unexpected token|JSON/i.test(message)) status = 400;

  return Response.json({ error: message }, { status });
}
