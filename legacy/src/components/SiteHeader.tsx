import Link from "next/link";
import { readSettings } from "@/core/settings";
import { displayVoice } from "@/tts/display";

export async function SiteHeader() {
  const mockAgents = process.env.MOCK_AGENTS === "1";
  const mockTts = process.env.MOCK_TTS === "1";
  const missingLlm = !process.env.OPENAI_API_KEY?.trim();
  const { tts } = await readSettings();
  const voiceLabel = tts.provider === "elevenlabs" ? "Giọng đọc" : displayVoice(tts.voice);

  return (
    <>
      <header className="topbar">
        <Link href="/" className="brand">
          <strong>stensor</strong>
          <span>studio</span>
        </Link>
        <nav>
          <Link href="/">Dự án</Link>
          <Link href="/formats">Mẫu & luật</Link>
          <Link href="/voices">Giọng đọc</Link>
          <Link href="/voices" className="badge blue" title="Đổi giọng đọc">
            {voiceLabel}
          </Link>
        </nav>
      </header>

      {mockAgents || mockTts ? (
        <div className="alert info" style={{ marginBottom: 18 }}>
          <div>
            <strong>Đang dùng dữ liệu thử nghiệm</strong>
            Một số bước đang chạy bằng dữ liệu mẫu. Tắt chế độ này trong cấu hình khi bạn sẵn sàng.
          </div>
        </div>
      ) : missingLlm ? (
        <div className="alert" style={{ marginBottom: 18 }}>
          <div>
            <strong>Chưa cấu hình dịch vụ AI</strong>
            Ứng dụng cần khoá API để tạo kế hoạch. Kiểm tra tệp cấu hình rồi khởi động lại.
          </div>
        </div>
      ) : null}
    </>
  );
}
