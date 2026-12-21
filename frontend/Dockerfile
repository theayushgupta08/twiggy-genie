FROM node:24-alpine
WORKDIR /web
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build
USER node
CMD ["./node_modules/.bin/vite","preview","--host","0.0.0.0","--port","5173","--strictPort"]
