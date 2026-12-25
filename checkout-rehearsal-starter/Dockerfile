# The box: one build, tested once, and the same bytes go live.
# [guide:dockerfile]
# The long number is a fingerprint. The same number always gives the same files.
FROM node:24.24.0-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202 AS build
WORKDIR /shop
COPY package.json package-lock.json ./
# "ci" installs exactly the versions in package-lock.json, or stops.
RUN npm ci --omit=dev --ignore-scripts --no-audit --no-fund
COPY src ./src
# [/guide:dockerfile]
# Only for this practice shop: puts one real mistake into the copy. Remove these three lines in your own shop.
COPY breaks ./breaks
ARG BREAK=none
RUN node breaks/apply.mjs "$BREAK" && rm -r breaks

FROM node:24.24.0-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202
ENV NODE_ENV=production
WORKDIR /shop
COPY --from=build /shop ./
# Not root: if someone gets into the shop, they cannot change its files.
USER node
EXPOSE 3000
HEALTHCHECK --interval=2s --timeout=3s --start-period=20s --retries=5 CMD ["node", "-e", "fetch('http://127.0.0.1:3000/health').then(r => process.exit(r.ok ? 0 : 1), () => process.exit(1))"]
CMD ["node", "src/server.mjs"]
