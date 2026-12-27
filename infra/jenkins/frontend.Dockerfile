FROM node:24-bookworm-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202

ENV CI=true NEXT_TELEMETRY_DISABLED=1 PLAYWRIGHT_BROWSERS_PATH=/opt/playwright \
    NODE_PATH=/opt/olivesmart-ci/node_modules
WORKDIR /opt/olivesmart-ci
COPY package.json package-lock.json ./
RUN npm ci \
    && npx --no-install playwright install --with-deps chromium \
    && chmod -R a+rX /opt/playwright \
    && rm -rf /var/lib/apt/lists/*
ENV PATH="/opt/olivesmart-ci/node_modules/.bin:${PATH}"
USER node
WORKDIR /workspace
CMD ["node", "--version"]
