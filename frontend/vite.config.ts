import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Em desenvolvimento, /api é repassado ao back-end Spring (localhost:8080).
// O navegador fala SÓ com o back-end; nunca com o model-service nem com o banco.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { "/api": "http://localhost:8080" },
  },
});
