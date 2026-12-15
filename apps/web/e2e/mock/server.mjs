import http from "node:http";
import fs from "node:fs";
const fmt = JSON.parse(fs.readFileSync(new URL("../../../backend/departments/marketing/fixtures/format_v1.json", import.meta.url), "utf8"));
const now = new Date().toISOString();
const ago = (m) => new Date(Date.now() - m * 60000).toISOString();

const outline = (n) => Array.from({ length: n }, (_, i) => ({ label: ["Mở bài", "Vấn đề", "Ví dụ", "Cơ chế", "So sánh", "Hệ quả", "Cảnh báo", "Kết"][i], narration: "Thử tưởng tượng bạn học lái xe bằng cách nhìn người khác lái: não bạn dựng sẵn một mô hình về thế giới, rồi dùng nó để đoán điều sắp xảy ra.", visualIdea: "Thẻ định nghĩa", source: i === 3 ? "Nguồn: Wired, 2024" : null }));
const variant = (i, title) => ({ angle: ["Ví dụ đời thường", "Câu hỏi gây tò mò", "So sánh trước–sau"][i % 3], title, hook: "Bạn có biết AI đang học cách “tưởng tượng” thế giới?", captions: [{ platform: "tiktok", caption: "World model là cách AI dựng một bản sao thu nhỏ của thế giới trong đầu để đoán điều sắp xảy ra trước khi hành động. Nhờ vậy robot không cần thử sai hàng nghìn lần ngoài đời thật mà vẫn biết đưa tay vào đâu để không làm vỡ cốc nước trên bàn. Xem hết video rồi bình luận nhé.", hashtags: ["#AI", "#WorldModel", "#CongNghe", "#fyp"] }, { platform: "reels", caption: "AI cũng biết tưởng tượng: nó dựng thế giới thu nhỏ trong đầu để đoán trước điều sắp xảy ra. Lưu lại để xem sau nhé.", hashtags: ["#AI", "#WorldModel", "#Reels"] }, { platform: "shorts", caption: "Vì sao robot không làm vỡ cốc nước? Nhờ world model. Theo dõi kênh để xem thêm video giải thích.", hashtags: ["#AI", "#WorldModel", "#Shorts"] }], whyItWorks: "Mở bằng câu hỏi, dùng ví dụ quen thuộc, kết bằng lời mời xem hết.", estDurationSec: 95 + i * 10, outline: outline(8) });
const legacy = (v, i) => ({ ...v, captions: [v.captions[1]] }); // plans saved before per-platform captions (backend upgrades them to one caption)
const attempt = (status = "done", n = 3, legacy_ = false) => ({ id: "a1", version: 1, mode: "initial", feedback: "", status, createdAt: ago(30), updatedAt: ago(29), variants: status === "done" ? [variant(0, "World model: AI tưởng tượng thế giới"), variant(1, "Robot học từ giấc mơ"), variant(2, "Vì sao ai cũng nói về world model")].slice(0, n).map((v, i) => (legacy_ ? legacy(v, i) : v)) : [], error: status === "failed" ? "Timeout khi gọi planner sau 120s\nTraceback…" : null, formatVersion: "v1" });
const post = (id, status, extra = {}) => ({ id, attemptId: "a1", createdAt: ago(20), updatedAt: ago(2), variant: variant(Number(id.slice(-1)) % 3, ["World model: AI tưởng tượng thế giới", "Robot học từ giấc mơ", "Vì sao ai cũng nói về world model"][Number(id.slice(-1)) % 3]), status, queuedReason: "generate", progress: 0.4, note: "Đang render cảnh 3/8", durationSec: 118, voice: { provider: "local", engine: "zerotts", voice: "maichi", speed: 1 }, generationAttempt: 1, ...extra });
const base = (id, idea, stage, extra) => ({ id, idea, slug: id, createdAt: ago(300), updatedAt: ago(5), stage, attempts: [attempt()], activeAttemptId: "a1", posts: [], events: [{ at: ago(30), message: "Agent 01 bắt đầu lên kế hoạch" }, { at: ago(29), message: "Đã có 3 phương án" }], research: { attemptId: "a1", status: "done", needsSearch: true, sourceCount: 5 }, formatVersion: "v1", ...extra });
const projects = {
  "p-plan": base("p-plan", "World model là gì và vì sao ai cũng nói về nó", "plan_review"),
  "p-plan3": base("p-plan3", "Dự án cũ chỉ có 1 caption mỗi phương án", "plan_review", { attempts: [attempt("done", 3, true)] }),
  "p-planning": base("p-planning", "OpenClaw hoạt động như thế nào", "planning", { attempts: [attempt("running")], research: { attemptId: "a1", status: "running", needsSearch: true } }),
  "p-prod": base("p-prod", "Giải thích Reverse anything cho người mới", "producing", { posts: [post("post-0", "synthesizing", { progress: 0.35, note: "Đang tạo giọng" }), post("post-1", "rendering", { progress: 0.7 }), post("post-2", "queued", { progress: 0, note: "" })] }),
  "p-final": base("p-final", "Prompt engineering còn quan trọng không", "final_review", { posts: [post("post-0", "ready", { progress: 1, videoUrl: "/mock/video.mp4", srtUrl: "/mock/a.srt", thumbUrls: [] }), post("post-1", "failed", { error: "Render failed: ffmpeg exit 1" }), post("post-2", "approved", { progress: 1, acceptedDir: "x", acceptedUrls: { video: "/mock/video.mp4", thumbnail: null, subtitles: null, description: null, caption: null } })] }),
  "p-done": base("p-done", "Vector database cho người không làm kỹ thuật", "done", { posts: [post("post-0", "approved", { progress: 1, acceptedDir: "x", acceptedUrls: { video: "/mock/video.mp4", thumbnail: null, subtitles: null, description: null, caption: null } })] }),
};
const summary = (p) => ({ id: p.id, idea: p.idea, stage: p.stage, updatedAt: p.updatedAt, variants: p.attempts[0]?.variants.length ?? 0, posts: p.posts.length, approved: p.posts.filter((x) => x.status === "approved").length, coverUrl: null, running: false });

let tts = { provider: "local", engine: "zerotts", voice: "maichi", speed: 1 };
const voice = (id, label, gender, region, character) => ({ id, label, gender, region, character, tags: [] });
const catalog = { online: true, engines: [
  { id: "zerotts", label: "ZeroTTS", requiresGpu: false, license: "MIT", commercialUse: true, note: "", available: true, voices: [voice("maichi", "Mai Chi", "nữ", "Bắc", null), voice("baotrang", "Bảo Trang", "nữ", "Nam", null), voice("giahuy", "Gia Huy", "nam", "Bắc", null), voice("quangminh", "Quang Minh", "nam", "Nam", null)] },
  { id: "omnivoice", label: "OmniVoice", requiresGpu: true, license: "Apache-2.0", commercialUse: true, note: "", available: true, voices: [voice("nu-bac-tin-tuc", "Nữ Bắc · Tin tức", "nữ", "Bắc", "thiết kế"), voice("nam-tre-tiktok", "Nam trẻ · TikTok", "nam", null, "thiết kế")] },
] };

const sample = (id, name, status) => ({ id, fileName: name, relativePath: name, hash: id, size: 1, uploadedAt: now, status, error: status === "failed" ? "Không đọc được video" : null, analysis: status === "ready" ? { durationSec: 128, width: 1080, height: 1920, fps: 30, videoCodec: "h264", bitrate: 1, speechRateWpm: 170, estimatedChapters: 8, palette: ["#F2EDE1", "#10203A", "#F55B2D"], visualNotes: "Nền kem, tiêu đề đậm, thẻ định nghĩa.", transcriptExcerpt: "Thử tưởng tượng bạn học lái xe…", warnings: [] } : null });
const proposed = { ...fmt, id: "v2", status: "draft", summary: "Nhịp nhanh hơn, caption ngắn hơn", limits: { ...fmt.limits, chapters: 7, captionCharsMax: 200 } };
const formats = { active: fmt, versions: [{ id: "v1", status: "active", createdAt: ago(9000), checksum: "x", sampleHashes: [], summary: fmt.summary }, { id: "v0", status: "archived", createdAt: ago(20000), checksum: "y", sampleHashes: [], summary: "Bản đầu tiên" }], samples: [sample("s1", "world-model.mp4", "ready"), sample("s2", "bad.mp4", "failed"), sample("s3", "new.mp4", "processing")], drafts: [{ id: "d1", status: "ready", instruction: "Nhịp nhanh hơn", baseVersion: "v1", sampleHashes: ["s1"], createdAt: ago(10), updatedAt: ago(9), proposed, rationale: "Mẫu có nhịp nhanh hơn luật hiện tại.", warnings: ["Giảm số chương có thể làm video ngắn hơn 85s."] }] };

const wav = (() => { const n = 8000, b = Buffer.alloc(44 + n * 2); b.write("RIFF", 0); b.writeUInt32LE(36 + n * 2, 4); b.write("WAVEfmt ", 8); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22); b.writeUInt32LE(8000, 24); b.writeUInt32LE(16000, 28); b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34); b.write("data", 36); b.writeUInt32LE(n * 2, 40); return b; })();

const json = (res, data, code = 200) => { res.writeHead(code, { "content-type": "application/json" }); res.end(JSON.stringify(data)); };
http.createServer((req, res) => {
  const u = new URL(req.url, "http://x"); const p = u.pathname.replace("/api/v1", ""); const m = req.method;
  console.log(m, p);
  if (p === "/auth/me") return json(res, { username: "demo", roles: { marketing: ["member"] } });
  if (p === "/auth/csrf") { res.setHeader("set-cookie", "csrftoken=abc; Path=/"); return json(res, {}); }
  if (p === "/auth/logout" || p === "/auth/login") return json(res, {});
  if (p === "/marketing/projects" && m === "GET") return json(res, { projects: Object.values(projects).map(summary) });
  if (p === "/marketing/projects" && m === "POST") return json(res, { project: { id: "p-planning" } });
  let r;
  if ((r = p.match(/^\/marketing\/projects\/([^/]+)$/))) { if (m === "DELETE") return json(res, {}); const pr = projects[r[1]]; return pr ? json(res, { project: pr }) : json(res, { error: "x" }, 404); }
  if (p.match(/^\/marketing\/projects\/[^/]+\/research$/)) return json(res, { record: { decision: { needsSearch: true, reason: "Chủ đề cần dữ liệu mới" }, bundle: { createdAt: ago(40), summary: "World model là mô hình nội bộ giúp tác tử dự đoán trạng thái tiếp theo của môi trường.", facts: [{ claim: "Nhiều phòng lab đang đầu tư mạnh vào world model.", sourceIds: ["S1"] }], numbers: [{ value: "10", unit: "tỷ USD", context: "vốn đầu tư", asOf: "2025", sourceIds: ["S1"] }], timeline: [{ date: "2024", event: "Ra mắt mô hình đầu tiên", sourceIds: ["S2"] }], caveats: ["Một số số liệu chưa được xác minh."], sources: [{ id: "S1", title: "Bài viết về world model", url: "https://example.com/a", publisher: "Wired", publishedAt: "2025-01-02" }, { id: "S2", title: "Báo cáo", url: "https://example.com/b", publisher: "MIT", publishedAt: "2024-05-02" }] } } });
  if (p.startsWith("/marketing/projects/") && m === "POST") return json(res, { project: projects["p-prod"], replanned: false });
  if (p === "/marketing/voices") return json(res, { catalog, settings: { tts } });
  if (p === "/marketing/voices/select") { let b = ""; req.on("data", (c) => (b += c)); req.on("end", () => { tts = JSON.parse(b); json(res, { settings: { tts } }); }); return; }
  if (p === "/marketing/voices/preview") { setTimeout(() => { res.writeHead(200, { "content-type": "audio/wav" }); res.end(wav); }, 600); return; }
  if (p === "/marketing/formats") return json(res, formats);
  json(res, {});
}).listen(8765, () => console.log("mock on 8765"));
