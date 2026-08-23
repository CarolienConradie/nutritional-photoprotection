import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5183,
    // The FastAPI service owns all data. The frontend holds no numbers of its own.
    proxy: { "/api": { target: "http://localhost:8137", changeOrigin: true } },
  },
});
