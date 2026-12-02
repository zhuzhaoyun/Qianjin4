// SPDX-License-Identifier: Apache-2.0
import { dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vitest/config'
import { standardDecoratorPlugin, vitestExecArgv } from '../../vitest.shared.ts'

const pkgDir = dirname(fileURLToPath(import.meta.url))

export default defineConfig({
  plugins: [standardDecoratorPlugin()],
  resolve: {
    tsconfigPaths: true,
  },
  test: {
    root: pkgDir,
    include: ['tests/**/*.spec.{ts,tsx}'],
    execArgv: vitestExecArgv,
  },
})
