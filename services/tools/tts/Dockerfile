# Local TTS tool: VieNeu + ZeroTTS + OmniVoice + faster-whisper aligner.
# Build context: repository root (the shared contracts + agent-kit are installed from packages/).
# Stays on Python 3.11 for the engine wheels; the shared packages support >= 3.11.
#
# Build args let a CPU-only host skip the heavy GPU engine:
#   docker build -f services/tools/tts/Dockerfile --build-arg INSTALL_OMNIVOICE=0 .
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/models/hf \
    MODELS_DIR=/models \
    TTS_ENGINES=vieneu,zerotts,omnivoice

RUN apt-get update \
  && apt-get install -y --no-install-recommends libsndfile1 \
  && rm -rf /var/lib/apt/lists/*

WORKDIR /srv

COPY services/tools/tts/requirements-core.txt ./
RUN pip install -r requirements-core.txt

ARG INSTALL_VIENEU=1
ARG INSTALL_ZEROTTS=1
ARG INSTALL_OMNIVOICE=1
# cu126 wheels work with a broad range of recent NVIDIA drivers.
ARG TORCH_INDEX=https://download.pytorch.org/whl/cu126

COPY services/tools/tts/requirements-vieneu.txt services/tools/tts/requirements-zerotts.txt services/tools/tts/requirements-omnivoice.txt ./

RUN if [ "$INSTALL_VIENEU" = "1" ]; then pip install -r requirements-vieneu.txt; fi
RUN if [ "$INSTALL_ZEROTTS" = "1" ]; then pip install -r requirements-zerotts.txt; fi
RUN if [ "$INSTALL_OMNIVOICE" = "1" ]; then \
      pip install torch==2.8.0 torchaudio==2.8.0 --index-url "${TORCH_INDEX}" \
      && pip install -r requirements-omnivoice.txt; \
    fi

# faster-whisper (CTranslate2) looks for cuBLAS/cuDNN on the library path; torch ships them as pip wheels.
ENV LD_LIBRARY_PATH=/usr/local/lib/python3.11/site-packages/nvidia/cublas/lib:/usr/local/lib/python3.11/site-packages/nvidia/cudnn/lib

# Kept in its own layer so adding audio decoding does not invalidate the huge
# torch layer above.
RUN pip install "soundfile>=0.12"

# Triton JIT-compiles its kernels at runtime, so the CUDA image needs a C compiler.
RUN apt-get update \
  && apt-get install -y --no-install-recommends gcc g++ \
  && rm -rf /var/lib/apt/lists/*

# Shared Agent Contract SDK (small, changes more often than the engines: keep it late).
COPY packages/contracts /tmp/pkgs/contracts
COPY packages/agent-kit /tmp/pkgs/agent-kit
RUN pip install /tmp/pkgs/contracts /tmp/pkgs/agent-kit && rm -rf /tmp/pkgs

COPY services/tools/tts/app ./app
COPY services/tools/tts/assets ./assets

EXPOSE 8000

HEALTHCHECK --interval=20s --timeout=5s --start-period=25s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4).status == 200 else 1)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
