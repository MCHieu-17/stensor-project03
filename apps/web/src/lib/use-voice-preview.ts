"use client";

import { useCallback, useEffect, useRef, useState } from "react";

export type PreviewState = { key: string; status: "loading" | "playing" } | null;

/**
 * Nghe thử giọng: dùng chung một thẻ Audio nên chỉ một giọng phát tại một thời điểm.
 * Bấm lại giọng đang phát thì dừng.
 */
export function useVoicePreview(onError?: (message: string) => void) {
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const errorRef = useRef(onError);
  errorRef.current = onError;
  const [state, setState] = useState<PreviewState>(null);

  const stop = useCallback(() => {
    const audio = audioRef.current;
    if (audio) {
      audio.pause();
      audio.removeAttribute("src");
      audio.load();
    }
    setState(null);
  }, []);

  const toggle = useCallback(
    (key: string, url: string) => {
      const audio = (audioRef.current ??= new Audio());
      if (state?.key === key) {
        stop();
        return;
      }
      audio.pause();
      audio.onplaying = () => setState({ key, status: "playing" });
      audio.onwaiting = () => setState({ key, status: "loading" });
      audio.onended = () => setState(null);
      audio.onerror = () => {
        setState(null);
        errorRef.current?.("Không nghe thử được giọng này. Hãy thử lại sau ít phút.");
      };
      audio.src = url;
      setState({ key, status: "loading" });
      audio.play().catch((error: unknown) => {
        // Bị ngắt vì bấm giọng khác: bỏ qua.
        if (error instanceof DOMException && error.name === "AbortError") return;
        setState(null);
        errorRef.current?.("Không nghe thử được giọng này. Hãy thử lại sau ít phút.");
      });
    },
    [state, stop],
  );

  useEffect(() => () => audioRef.current?.pause(), []);

  return { state, toggle, stop };
}
