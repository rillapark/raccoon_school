import { defineConfig } from "vite";

// The browser talks to /api and /ws on the Vite server; Vite forwards them
// to the FastAPI backend, so no CORS setup is needed.
const backend = process.env.RACCOON_BACKEND ?? "http://127.0.0.1:8000";

const proxy = {
  "/api": { target: backend, changeOrigin: true, rewrite: (p: string) => p.replace(/^\/api/, "") },
  "/ws": { target: backend.replace(/^http/, "ws"), ws: true },
};

export default defineConfig({
  server: { proxy },
  preview: { proxy },
  build: { chunkSizeWarningLimit: 1600 }, // Phaser alone is ~1.2 MB
});
