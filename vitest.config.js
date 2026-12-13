// Vitest só para funções puras (ADR 0016): ambiente node, sem jsdom.
import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    include: ["tests/js/**/*.test.js"],
    environment: "node",
  },
});
