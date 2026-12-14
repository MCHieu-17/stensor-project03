"""Local TTS tool for stensor studio.

Open-source Vietnamese TTS engines (VieNeu, ZeroTTS, OmniVoice) plus a forced-alignment pass that
produces character-level timings (ElevenLabs-shaped) for the caption highlight and SRT pipeline.
Exposed through the Agent Contract as ``tools.tts.synthesize`` and ``tools.tts.transcribe``.
"""

__version__ = "2.0.0"
