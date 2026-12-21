FROM node:24-alpine
WORKDIR /web
COPY package*.json ./
RUN npm ci
COPY --chown=node:node . .
RUN npm run build && mkdir -p node_modules/.vite-temp && chown node:node node_modules/.vite-temp
USER node
CMD ["./node_modules/.bin/vite","preview","--host","0.0.0.0","--port","5173","--strictPort"]
