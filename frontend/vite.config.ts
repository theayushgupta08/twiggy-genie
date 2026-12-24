import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
const target = process.env.API_TARGET || "http://127.0.0.1:8000";
// Keep the browser's Host, so sign-in for assistants sees the public address.
const forward = { target, changeOrigin: false };
const proxy = { "/api": forward, "/mcp": forward, "/.well-known": forward };
export default defineConfig({
  plugins: [react()],
  // The security policy allows files from this site only, so never embed fonts.
  build: { assetsInlineLimit: 0 },
  server: { proxy },
  preview: { proxy },
});
