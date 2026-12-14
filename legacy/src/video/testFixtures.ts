import type { PlanVariant } from "./spec";

/** Exactly 30 words, ~150 characters: inside the 28–36 / 220 budget. */
export const BASE_TEXT =
  "Đây là một câu giải thích ngắn gọn về công nghệ. Nó cho thấy cách hệ thống học từ dữ liệu, đưa ra dự đoán trong thực tế hằng ngày.";

export function wordsText(count: number, word = "từ"): string {
  return Array.from({ length: count }, () => word).join(" ");
}

export function validVariant(overrides: Partial<PlanVariant> = {}): PlanVariant {
  return {
    platform: "tiktok",
    angle: "Giải thích cơ chế bằng ví dụ đời thường.",
    title: "Hiểu nhanh trong hai phút",
    hook: "Bạn có bao giờ tự hỏi công nghệ này hoạt động thế nào?",
    caption: "Công nghệ này đơn giản hơn bạn tưởng. Xem hết để hiểu cơ chế và giới hạn của nó.",
    hashtags: ["ai", "congnghe", "stensor"],
    whyItWorks: "Hook bằng câu hỏi và lời hứa giải thích rõ ràng.",
    estDurationSec: 100,
    outline: Array.from({ length: 8 }, (_, index) => ({
      label: `CHƯƠNG ${index + 1}`,
      narration: BASE_TEXT,
      visualIdea: "Card minh hoạ đơn giản.",
      ...(index === 4 ? { source: "nguồn minh hoạ" } : {}),
    })),
    ...overrides,
  };
}
