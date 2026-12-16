import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  server: {
    // 127.0.0.1 e porta 3000 evitam faixas reservadas pelo Hyper-V/WinNAT no Windows (ex.: 5173 → EACCES).
    host: "127.0.0.1",
    port: 3000,
    strictPort: true,
    proxy: {
      // 127.0.0.1 (e não localhost) evita cair em outro servidor que escute em IPv6 (::1).
      "/api": { target: "http://127.0.0.1:8010", changeOrigin: false },
    },
  },
  test: {
    environment: "node",
    include: ["src/**/*.test.ts"],
  },
});
