# Web image: Next.js standalone server. Build context is platform/ (it needs packages/contracts).
FROM node:24-alpine AS deps
WORKDIR /w/apps/web
COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci --no-audit --no-fund

FROM node:24-alpine AS build
WORKDIR /w
COPY packages ./packages
COPY apps/web ./apps/web
COPY --from=deps /w/apps/web/node_modules ./apps/web/node_modules
WORKDIR /w/apps/web
ENV NEXT_TELEMETRY_DISABLED=1 NEXT_OUTPUT=standalone
RUN npm run build

FROM node:24-alpine AS run
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
RUN adduser -D -u 10001 app
COPY --from=build /w/apps/web/.next/standalone ./
COPY --from=build /w/apps/web/.next/static ./.next/static
COPY --from=build /w/apps/web/public ./public
USER app
EXPOSE 3000
CMD ["node", "server.js"]
