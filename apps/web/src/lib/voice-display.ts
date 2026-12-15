/**
 * Human-readable names for preset voice ids.
 *
 * Ids stay stable for the API/cache; only the UI needs the display label.
 * Unknown ids fall through unchanged so newly added voices still work.
 */
const VOICE_LABELS: Record<string, string> = {
  // ZeroTTS
  maichi: "Mai Chi",
  baotrang: "Bảo Trang",
  kimoanh: "Kim Oanh",
  hamy: "Hà My",
  giahuy: "Gia Huy",
  huuduc: "Hữu Đức",
  quangminh: "Quang Minh",
  tiendat: "Tiến Đạt",
  // OmniVoice
  "nu-bac-tin-tuc": "Nữ Bắc · Tin tức",
  "nam-bac-ke-chuyen": "Nam Bắc · Kể chuyện",
  "nu-nam-quang-cao": "Nữ Nam · Quảng cáo",
  "nam-nam-nang-luong": "Nam Nam · Năng lượng",
  "nu-trung-tinh-tech": "Nữ trung tính · Tech",
  "nam-tre-tiktok": "Nam trẻ",
};

export function displayVoice(voice?: string | null): string {
  if (!voice) return "—";
  return VOICE_LABELS[voice] ?? voice;
}

/** Tên giọng hiện tại để hiển thị (giọng cục bộ dùng tên thân thiện, còn lại là dịch vụ ngoài). */
export function voiceName(voice: { provider?: string; voice?: string | null }): string {
  return voice.provider === "local" ? displayVoice(voice.voice) : "ElevenLabs";
}
