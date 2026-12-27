import { defineConfig } from 'astro/config';

export default defineConfig({
  output: 'static',
  site: 'https://example.invalid',
  trailingSlash: 'always',
  build: {
    format: 'directory',
  },
});
