# A tela (React) em duas etapas: o Node constrói, o nginx serve.
# Fica em docker/ (e não Dockerfile na raiz ou em frontend/) porque a Vercel acharia
# que o projeto é um container e não saberia se usa o Vite ou o Docker.

# 1. Construir
FROM node:24-alpine AS construir
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ .
RUN npm run build

# 2. Servir: só a pasta dist vai para a imagem final (sem Node, sem node_modules).
FROM nginx:alpine
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=construir /app/dist /usr/share/nginx/html
EXPOSE 80
