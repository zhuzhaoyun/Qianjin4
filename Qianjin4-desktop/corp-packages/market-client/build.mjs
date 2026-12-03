// SPDX-License-Identifier: Apache-2.0
/**
 * Build both the Node ESM entry (`host/index.js`) and the DSH `__ModuleLoader__`
 * browser factory bundle (`client/client.js`) for `@qianjin4/market-client`.
 */

import { mkdirSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { build } from 'tsdown'

const pkgDir = dirname(fileURLToPath(import.meta.url))
const pkgId = '@qianjin4/market-client'
const clientExternals = ['react', 'react/jsx-runtime', 'react-dom']
const watch = process.argv.includes('--watch')

mkdirSync(resolve(pkgDir, 'host'), { recursive: true })
mkdirSync(resolve(pkgDir, 'client'), { recursive: true })

await build({
  cwd: pkgDir,
  config: false,
  tsconfig: 'tsconfig.host.json',
  entry: { index: 'src/index.ts' },
  outDir: 'host',
  format: 'esm',
  platform: 'node',
  target: 'es2022',
  fixedExtension: false,
  dts: false,
  sourcemap: false,
  clean: !watch,
  watch,
})

await build({
  cwd: pkgDir,
  config: false,
  tsconfig: 'tsconfig.client.json',
  entry: { client: 'src/client/index.tsx' },
  outDir: 'client',
  format: 'cjs',
  platform: 'browser',
  target: 'es2022',
  fixedExtension: false,
  dts: false,
  sourcemap: false,
  clean: !watch,
  watch,
  deps: {
    neverBundle: [...clientExternals],
    alwaysBundle: source => !clientExternals.includes(source),
  },
  define: {
    'process.env.NODE_ENV': JSON.stringify('production'),
  },
  outputOptions: {
    entryFileNames: 'client.js',
    banner: `window.__ModuleLoader__.load({ id: ${JSON.stringify(pkgId)}, factory: (require) => {`,
    footer: 'return module.exports; } });',
    intro: 'var module = { exports: {} }; var exports = module.exports;',
  },
})

console.log(watch ? 'Watching @qianjin4/market-client' : 'Built @qianjin4/market-client -> host/index.js & client/client.js')
