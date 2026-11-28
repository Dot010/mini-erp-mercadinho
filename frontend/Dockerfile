# A tela (React) em duas etapas: o Node constrói, o nginx serve.

# 1. Construir
FROM node:24-alpine AS construir
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# 2. Servir: só a pasta dist vai para a imagem final (sem Node, sem node_modules).
FROM nginx:alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=construir /app/dist /usr/share/nginx/html
EXPOSE 80
