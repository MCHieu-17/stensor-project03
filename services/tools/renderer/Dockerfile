# Build context: repository root. Chrome libs are required by Remotion's headless shell.
FROM node:22-bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
    libnss3 libdbus-1-3 libatk1.0-0 libgbm-dev libasound2 libxrandr2 libxkbcommon-dev \
    libxfixes3 libxcomposite1 libxdamage1 libatk-bridge2.0-0 libpango-1.0-0 libcairo2 \
    libcups2 libgl1 fontconfig fonts-dejavu-core ca-certificates \
  && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY package.json package-lock.json ./
COPY apps/web/package.json apps/web/
COPY services/tools/renderer/package.json services/tools/renderer/
RUN npm ci --no-audit --no-fund --workspace @stensor/renderer && \
    npx --workspace @stensor/renderer remotion browser ensure
COPY packages/contracts/generated packages/contracts/generated
COPY services/tools/renderer services/tools/renderer
WORKDIR /app/services/tools/renderer
ENV PORT=8000
EXPOSE 8000
CMD ["npm", "run", "start"]
