FROM node:22-alpine AS build

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

# Vite bakes env vars in at build time, not runtime — needed when the frontend
# and backend are separate public deployments (e.g. Railway) rather than
# same-origin behind one nginx (docker-compose), where this stays unset and
# lib/api.ts falls back to a relative /api/v1 path.
ARG VITE_API_BASE_URL
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL

RUN npm run build

FROM nginx:1.27-alpine

COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80
