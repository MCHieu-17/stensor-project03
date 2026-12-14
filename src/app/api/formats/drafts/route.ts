import { z } from "zod";
import { apiError } from "@/core/api";
import { shortId } from "@/core/util";
import { listSamples } from "@/format/samples";
import { activeProfile, createDraft, listDrafts } from "@/format/store";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const bodySchema = z.object({
  instruction: z.string().trim().min(10, "Hãy mô tả rõ yêu cầu (ít nhất 10 ký tự).").max(2000),
  sampleHashes: z.array(z.string().regex(/^[a-f0-9]{64}$/)).max(20).optional(),
});

export async function GET() {
  try {
    return Response.json({ drafts: await listDrafts() });
  } catch (error) {
    return apiError(error);
  }
}

export async function POST(request: Request) {
  try {
    const body = bodySchema.parse(await request.json());
    const [active, samples, drafts] = await Promise.all([
      activeProfile(),
      listSamples(),
      listDrafts(),
    ]);
    if (drafts.some((draft) => draft.status === "queued" || draft.status === "running")) {
      throw new Error("Đang có một bản nháp format chạy. Hãy chờ hoặc huỷ trước.");
    }

    const selected = body.sampleHashes?.length
      ? samples.filter((sample) => body.sampleHashes?.includes(sample.hash))
      : samples.filter((sample) => sample.status === "ready");
    if (!selected.length) {
      throw new Error("Cần ít nhất một video mẫu đã phân tích xong.");
    }
    if (selected.some((sample) => sample.status !== "ready")) {
      throw new Error("Có video mẫu chưa phân tích xong. Hãy chờ thêm.");
    }

    const draft = await createDraft({
      id: `draft-${shortId(4)}`,
      instruction: body.instruction,
      baseVersion: active.id,
      sampleHashes: selected.map((sample) => sample.hash),
    });
    return Response.json({ draft }, { status: 201 });
  } catch (error) {
    return apiError(error);
  }
}
