/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  test: {
    // jsdom: um "navegador de mentira" para os testes rodarem sem abrir o Chrome.
    environment: 'jsdom',
  },
})
