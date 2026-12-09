# RxLens AI frontend: build the React app, then serve it with nginx.
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
# Vite 8's bundler (rolldown) needs a Linux-specific native binding. npm sometimes
# skips optional platform packages silently (npm/cli#4828), especially when the
# lock file was made on Windows, so install the Alpine (musl) binding if missing.
RUN if [ ! -d node_modules/@rolldown/binding-linux-x64-musl ]; then \
      V=$(node -p "JSON.parse(require('fs').readFileSync('node_modules/rolldown/package.json')).version"); \
      echo "installing missing @rolldown/binding-linux-x64-musl@$V"; \
      npm install --no-save "@rolldown/binding-linux-x64-musl@$V"; \
    fi
COPY . .
RUN npm run build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD wget -qO- http://127.0.0.1/ >/dev/null || exit 1
