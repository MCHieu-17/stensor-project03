export type TtsProvider = "local" | "elevenlabs";

/** Voice snapshot stored on a post so retries/quick-fixes keep the same voice. */
export interface VoiceSnapshot {
  provider: TtsProvider;
  engine: string;
  voice: string;
  speed: number;
}
