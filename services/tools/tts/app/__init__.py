"""Local TTS sidecar for stensor studio.

Exposes an ElevenLabs-compatible ``/tts-with-timestamps`` endpoint backed by
open-source Vietnamese TTS engines (VieNeu, ZeroTTS, OmniVoice) plus a
forced-alignment pass that produces character-level timings for the caption
highlight and SRT pipeline.
"""

__version__ = "1.1.0"
