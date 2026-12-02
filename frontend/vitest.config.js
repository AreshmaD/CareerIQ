import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],

  test: {
    environment: "node",

    include: [
      "src/tests/**/*.test.js",
      "src/tests/**/*.test.jsx",
    ],

    globals: false,
    clearMocks: true,
    restoreMocks: true,
  },
});