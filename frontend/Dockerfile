# syntax=docker/dockerfile:1.7
# ── Stage 1: build static assets ──
FROM node:22.16-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

# ── Stage 2: serve with unprivileged nginx (runs as uid 101, listens on 8080) ──
FROM nginxinc/nginx-unprivileged:1.27.5-alpine AS runtime
LABEL org.opencontainers.image.title="autoops-frontend"
# Docker's embedded DNS by default; Kubernetes sets NGINX_RESOLVER to kube-dns (see Helm chart).
ENV NGINX_RESOLVER=127.0.0.11     BACKEND_UPSTREAM=http://backend:8000
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY security-headers.conf /etc/nginx/snippets/security-headers.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=3s --retries=3 CMD wget -qO- http://127.0.0.1:8080/healthz || exit 1
