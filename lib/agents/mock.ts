import type { PlanVariant, VideoSpec, Scene } from "../video/spec";

function chapterTexts(idea: string): string[] {
  return [
    `Bạn có bao giờ tự hỏi ${idea} hoạt động thế nào chưa? Nghe phức tạp, nhưng bản chất chỉ là chuỗi quyết định đơn giản mà ai cũng hiểu.`,
    `Hiểu đơn giản, đây là cách máy tính biến dữ liệu thô thành dự đoán. Nó không cần biết mọi thứ, chỉ cần đủ tốt cho câu hỏi bạn đang đặt ra.`,
    `Câu chuyện bắt đầu từ rất lâu, khi các nhà nghiên cứu nhận ra rằng học từ ví dụ hiệu quả hơn viết luật thủ công cho từng trường hợp.`,
    `Ngày nay, ${idea} xuất hiện trong những sản phẩm quen thuộc: gợi ý nội dung, trợ lý giọng nói, những công cụ tạo hình chỉ từ một câu mô tả.`,
    `Điều đáng chú ý là quy mô. Chỉ cần thêm dữ liệu và sức tính toán, chất lượng có thể tăng lên rõ rệt mà không phải viết lại cả hệ thống.`,
    `Các ông lớn đều đang chạy đua ở đây, từ những phòng thí nghiệm nhỏ đến các công ty tỷ đô, vì ai làm chủ nền tảng sẽ có lợi thế lớn.`,
    `Nhưng vẫn có giới hạn. Kết quả chỉ đáng tin khi dữ liệu đủ tốt và con người kiểm tra lại những quyết định quan trọng trước khi dùng thật.`,
    `Tóm lại, hiểu cơ chế sẽ giúp bạn dùng ${idea} thông minh hơn. Bạn muốn mình phân tích phần nào tiếp theo? Bình luận và theo dõi stensor nhé.`,
  ];
}

const LABELS = [
  "GIỚI THIỆU",
  "ĐỊNH NGHĨA",
  "GỐC RỄ",
  "SẢN PHẨM",
  "BẰNG CHỨNG",
  "NGƯỜI CHƠI LỚN",
  "GIỚI HẠN",
  "KẾT",
];

const VISUALS = [
  "Một ví dụ đời thường: quả bóng rơi khỏi bàn, người quan sát đoán trước.",
  "Card định nghĩa ngắn với biểu tượng khối 3D.",
  "Dòng thời gian ba mốc: 2018, 2024, 2026.",
  "Sơ đồ hai bước: dữ liệu vào, dự đoán ra.",
  "Lưới ô vuông thể hiện 62 giờ dữ liệu.",
  "So sánh hai cột: làm được và chưa làm được.",
  "Thanh đo tỉ lệ thành công 80 phần trăm.",
  "Card kêu gọi bình luận và theo dõi kênh.",
];

export function mockPlans(idea: string, feedback?: string): PlanVariant[] {
  // Keep inserted topic short so mock narration stays inside the caption budget.
  const topic = idea.trim().split(/\s+/).slice(0, 3).join(" ");
  const texts = chapterTexts(topic);

  const angles = [
    {
      platform: "tiktok" as const,
      angle: "Đi từ câu hỏi quen thuộc để kéo người xem vào cơ chế bên trong.",
      title: `${idea}: hiểu trong hai phút`,
      hook: `Bạn có bao giờ tự hỏi ${idea} thực sự hoạt động thế nào?`,
      caption: `${idea} nghe phức tạp, nhưng cơ chế bên trong lại dễ hiểu hơn bạn tưởng. Xem hết để biết nó hoạt động ra sao và giới hạn ở đâu.`,
      whyItWorks:
        "Hook bằng câu hỏi trực tiếp, giữ chân người xem bằng lời hứa giải thích rõ ràng.",
      hashtags: ["ai", "congnghe", "giaithich", "stensor", "worldmodel"],
      estDurationSec: 112,
    },
    {
      platform: "reels" as const,
      angle: "Mở bằng một con số gây bất ngờ rồi mới giải thích.",
      title: `${idea} qua những con số`,
      hook: `Chỉ với vài con số, ${idea} trở nên dễ hiểu hơn rất nhiều.`,
      caption: `Ba con số đủ để hiểu ${idea} đang thay đổi cách máy tính xử lý thế giới. Lưu lại để xem sau.`,
      whyItWorks:
        "Con số tạo cảm giác cụ thể và đáng tin, phù hợp nhịp đọc nhanh của Reels.",
      hashtags: ["ai", "reels", "congnghe", "stensor", "learnonreels"],
      estDurationSec: 118,
    },
    {
      platform: "shorts" as const,
      angle: "So sánh hiểu lầm phổ biến với cách nó thực sự vận hành.",
      title: `${idea}: không phải như bạn nghĩ`,
      hook: `${idea} không phải phép thuật, và cũng không chỉ là tra cứu.`,
      caption: `Nhiều người nghĩ ${idea} chỉ là tra cứu thông tin. Thực tế nó học quy luật để dự đoán điều tiếp theo. Xem để biết khác biệt nằm ở đâu.`,
      whyItWorks:
        "Đánh vào hiểu lầm phổ biến, tạo khoảng trống thông tin khiến người xem muốn xem tiếp.",
      hashtags: ["ai", "shorts", "giaithich", "stensor", "congnghe"],
      estDurationSec: 124,
    },
  ];

  return angles.map((angle, index) => ({
    platform: angle.platform,
    angle: angle.angle,
    title: angle.title,
    hook: angle.hook,
    caption: feedback ? `${angle.caption} (đã cập nhật theo feedback)` : angle.caption,
    hashtags: angle.hashtags,
    whyItWorks: angle.whyItWorks,
    estDurationSec: angle.estDurationSec,
    outline: texts.map((narration, chapterIndex) => ({
      label: LABELS[chapterIndex],
      narration:
        index === 2 && chapterIndex === 0
          ? `Nhiều người nghĩ ${topic} chỉ là tra cứu thông tin. Nhưng thực tế nó học quy luật từ dữ liệu để dự đoán điều gì xảy ra tiếp theo.`
          : narration,
      visualIdea: VISUALS[chapterIndex],
      ...(chapterIndex === 4 ? { source: "ví dụ minh hoạ, số liệu giả định" } : {}),
    })),
  }));
}

function words(text: string): string[] {
  return text.trim().split(/\s+/);
}

function chunk(text: string, start: number, size: number): string {
  const slice = words(text).slice(start, start + size).join(" ");
  return slice.replace(/[,.;:!?]+$/, "").trim();
}

function highlightsFor(copy: string): string[] {
  const total = words(copy).length;
  const candidates = [
    chunk(copy, 0, 3),
    chunk(copy, Math.max(0, Math.floor(total / 2)), 4),
    chunk(copy, Math.max(0, total - 4), 3),
  ];
  const picked: string[] = [];
  for (const candidate of candidates) {
    if (candidate.length < 2 || candidate.length > 44) continue;
    if (picked.includes(candidate)) continue;
    picked.push(candidate);
  }
  if (!picked.length) picked.push(copy.slice(0, Math.min(30, copy.length)));
  return picked.slice(0, 3);
}

export function mockSpec(variant: PlanVariant): VideoSpec {
  const scenes: Scene[] = [
    {
      layout: "hookAnalogy",
      badge: "CÂU HỎI",
      payoff: "thì ra!",
      illustration: "ball-fall",
      sideNote: "ĐƠN GIẢN HƠN BẠN NGHĨ",
      supportingText: "Một ví dụ quen thuộc giúp bạn thấy ngay vấn đề.",
    },
    {
      layout: "definitionCard",
      icon: "cube",
      term: "BẢN CHẤT",
      subtitle: "Máy tính học quy luật từ dữ liệu để đưa ra dự đoán",
      chips: ["dự đoán", "quy luật"],
    },
    {
      layout: "timeline",
      items: [
        { year: "2018", label: "những mô hình đầu tiên" },
        { year: "2024", label: "bùng nổ mô hình sinh" },
        { year: "2026", label: "đi vào sản phẩm hằng ngày" },
      ],
    },
    {
      layout: "flowDiagram",
      badge: "CƠ CHẾ",
      leftLabel: "DỮ LIỆU",
      rightLabel: "DỰ ĐOÁN",
      leftIllustration: "database",
      rightIllustration: "spark",
      arrowLabel: "học",
    },
    {
      layout: "countGrid",
      value: "62",
      label: "giờ dữ liệu để robot học gắp vật",
      total: 100,
      filled: 62,
    },
    {
      layout: "comparisonSplit",
      leftTitle: "LÀM ĐƯỢC",
      rightTitle: "CHƯA LÀM ĐƯỢC",
      leftItems: ["dự đoán tình huống quen", "tạo phương án nhanh"],
      rightItems: ["đảm bảo đúng tuyệt đối", "thay con người quyết định"],
      leftTone: "good",
    },
    {
      layout: "capabilityMeter",
      value: "80",
      unit: "phần trăm",
      label: "độ chính xác trong thử nghiệm",
      percent: 80,
      note: "con số thay đổi theo bài toán",
    },
    {
      layout: "ctaCard",
      title: "Bình luận cho mình biết",
      action: "Theo dõi stensor",
      subtitle: "để xem thêm video giải thích công nghệ",
      illustration: "comment",
    },
  ];

  return {
    title: variant.title,
    chapters: variant.outline.map((outline, index) => {
      const copy = outline.narration;
      return {
        label: outline.label,
        narration: copy,
        caption: copy,
        highlights: highlightsFor(copy),
        source: outline.source,
        scene: scenes[index % scenes.length],
      };
    }),
  };
}
