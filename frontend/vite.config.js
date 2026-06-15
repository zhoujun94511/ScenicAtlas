import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";

export default defineConfig(() => {
  const backendPort = process.env.VITE_BACKEND_PORT || process.env.BACKEND_PORT || "5001";

  return {
    plugins: [vue()],
    server: {
      port: 5173,
      proxy: {
        "/api": `http://127.0.0.1:${backendPort}`,
        "/resources": `http://127.0.0.1:${backendPort}`,
      },
    },
  };
});
