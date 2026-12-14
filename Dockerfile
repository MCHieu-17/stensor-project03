FROM node:22-bookworm-slim AS base
ENV NEXT_TELEMETRY_DISABLED=1

# Shared libraries required by Remotion's Chrome Headless Shell + fonts for text rendering.
RUN apt-get update && apt-get install -y --no-install-recommends \
    libnss3 \
    libdbus-1-3 \
    libatk1.0-0 \
    libgbm-dev \
    libasound2 \
    libxrandr2 \
    libxkbcommon-dev \
    libxfixes3 \
    libxcomposite1 \
    libxdamage1 \
    libatk-bridge2.0-0 \
    libpango-1.0-0 \
    libcairo2 \
    libcups2 \
    libgl1 \
    fontconfig \
    fonts-dejavu-core \
    ca-certificates \
  && rm -rf /var/lib/apt/lists/*

# ---------- dependencies + headless browser ----------
FROM base AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
RUN npx remotion browser ensure

# ---------- Next.js build ----------
FROM base AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY package.json package-lock.json tsconfig.json next.config.ts ./
COPY app ./app
COPY components ./components
COPY lib ./lib
COPY remotion ./remotion
COPY public ./public
COPY docs ./docs
RUN npm run build

# ---------- runtime ----------
FROM base AS runner
WORKDIR /app
ENV NODE_ENV=production
ENV NEXT_TELEMETRY_DISABLED=1

COPY --from=deps /app/node_modules ./node_modules
COPY --from=builder /app/.next ./.next
COPY package.json package-lock.json tsconfig.json next.config.ts ./
COPY app ./app
COPY components ./components
COPY lib ./lib
COPY remotion ./remotion
COPY public ./public
COPY docs ./docs
COPY worker ./worker

# These are normally bind-mounted by docker-compose, but must exist for `docker run`.
RUN mkdir -p data accepted_post assets

EXPOSE 3000
CMD ["npm", "run", "start:web"]
