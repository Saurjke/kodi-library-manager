import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";
export default defineConfig({
  plugins: [vue()],
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.endsWith('/releaseHistory.ts') || id.endsWith('/locales/history.en.json')) {
            return 'release-history';
          }
        },
      },
    },
  },
});
