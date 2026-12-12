# syntax=docker/dockerfile:1
FROM node:24-alpine AS build
WORKDIR /app
COPY src/web_app/package.json src/web_app/package-lock.json ./
RUN npm ci
COPY src/web_app/ ./
RUN npm run build

FROM nginx:stable-alpine
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist/ /usr/share/nginx/html/
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD wget -q -O /dev/null http://127.0.0.1:8080/healthz || exit 1
