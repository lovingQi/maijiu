# 销售 AI 陪练 · 前端镜像（多阶段：Vite 构建 → Nginx 托管）
FROM node:20-alpine AS build
WORKDIR /app
# 先装依赖以利用层缓存（用 lockfile 确定性安装）
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
