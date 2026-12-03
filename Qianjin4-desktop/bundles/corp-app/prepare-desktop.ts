// SPDX-License-Identifier: Apache-2.0
/** Prepare the development desktop's own plugin profile before launching Electron. */
import { fileURLToPath } from 'node:url'
import { runPlugin } from '../../apps/cli/src/plugin.ts'
import { resolveDesktopPaths } from '../../apps/desktop/src/paths.ts'
import { createPluginProfile } from '../../apps/desktop/src/project-manager.ts'

createPluginProfile(resolveDesktopPaths().profile)
const pnpm = fileURLToPath(new URL('../../apps/desktop/node_modules/pnpm/bin/pnpm.mjs', import.meta.url))
process.exitCode = await runPlugin('desktop', ['add', 'link:./bundles/corp-app', 'link:./corp-packages/market-client'], {
  command: process.execPath,
  args: [pnpm],
  env: {},
})
