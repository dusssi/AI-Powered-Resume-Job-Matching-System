import process from "node:process"
import { defineConfig, loadEnv } from "vite"
import react from "@vitejs/plugin-react"
import tailwindcss from "@tailwindcss/vite"

// The proxy is server-side. Browser requests remain on the frontend origin,
// including when the dev server is accessed through a remote preview host.
export default defineConfig(({ mode }) => {
  // Config runs before Vite loads .env into process.env. loadEnv also permits
  // a local (uncommitted) API_PROXY_TARGET without exposing it to the client.
  const env = loadEnv(mode, process.cwd(), "")
  const proxyTarget = process.env.API_PROXY_TARGET || env.API_PROXY_TARGET || "http://127.0.0.1:8000"

  return {
    plugins: [react(), tailwindcss()],
    server: {
      host: "0.0.0.0",
      allowedHosts: [".e2b.app"],
      proxy: {
        "/api": {
          target: proxyTarget,
          changeOrigin: true,
          rewrite: (path) => path.replace(/^\/api(?=\/|$)/, ""),
        },
      },
    },
    preview: {
      host: "0.0.0.0",
      allowedHosts: [".e2b.app"],
    },
    test: {
      exclude: ["e2e/**", "node_modules/**"],
      // Bound jsdom memory/CPU contention on developer and CI machines.
      maxWorkers: 2,
      environment: "jsdom",
      setupFiles: ["./src/test/setup.js"],
    },
  }
})
