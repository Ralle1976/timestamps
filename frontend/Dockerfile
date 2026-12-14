# Frontend Dockerfile (Multi-stage)
FROM node:20-alpine as builder

WORKDIR /app

# Dependencies
COPY package*.json ./
RUN npm install

# Vite embeds env at BUILD time — pass as build args (see docker-compose.server.yml)
ARG VITE_API_BASE_URL
ARG VITE_DEMO_MODE=false
ARG VITE_BUILD_SHA=dev
ARG VITE_BUILD_DATE=unknown
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
ENV VITE_DEMO_MODE=$VITE_DEMO_MODE
ENV VITE_BUILD_SHA=$VITE_BUILD_SHA
ENV VITE_BUILD_DATE=$VITE_BUILD_DATE

# Build
COPY . .
RUN npm run build

# Nginx to serve
FROM nginx:alpine
COPY --from=builder /app/dist /usr/share/nginx/html
COPY --from=builder /app/nginx.conf /etc/nginx/nginx.conf

EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
