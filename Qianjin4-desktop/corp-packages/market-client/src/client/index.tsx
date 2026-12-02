// SPDX-License-Identifier: Apache-2.0
/**
 * Browser client half of `@qianjin4/market-client`: contributes the "企业市场管理"
 * (`Enterprise Market`) tab to `plugins.tab` on the DSH Plugins page.
 */

import { useEffect, useState, type ReactNode } from 'react'

interface InstallPayload {
  readonly spec: string
  readonly registry?: string
  readonly title: string
  readonly version: string
}

interface TabProps {
  readonly install?: (payload: InstallPayload) => void
  readonly openPackage?: (name: string) => void
  readonly t: Translate
}

const zh = {
  tabTitle: '企业能力市场', subPrivate: '企业私有包', subPublish: '提交能力', subPublic: '公共包检索',
  searchPrivatePlaceholder: '搜索企业私有包', searchPublicPlaceholder: '检索社区公共包与 npm 实时包',
  refresh: '刷新', searchBtn: '搜索', syncCatalog: '同步公共目录', installBtn: '一键安装',
  approveBtn: '审核上架', restoreBtn: '重新上架', disableBtn: '下架', rejectBtn: '拒绝版本',
  deleteBtn: '删除整个包', confirmDelete: '永久删除 {name} 的所有版本？', deleted: '已删除 {name}',
  mirrorBtn: '镜像入私有库', mirrored: '已镜像 {id}', synced: '已同步 {count} 个公共包',
  publishBtn: '提交版本', uploadBtn: '提交压缩包', pendingReceipt: '已提交 {id}，等待审核', publishedReceipt: '已上架 {id}',
  emptyPrivate: '暂无匹配的私有包', emptyPublic: '未找到匹配的公共包', loading: '正在加载…',
  kindAssistant: '专家助手', kindSkill: '技能包', kindConnector: 'MCP 连接器',
  statusAll: '全部版本状态', statusPublished: '已上架', statusPending: '待审核', statusDisabled: '已下架',
  versionLabel: '版本 {version}', statusChanged: '{id} · {status}', compactCount: '共匹配 {count} 个公共包',
  synonyms: '同义词', kind: '能力类型', name: '包名 (npm 规范)', title: '显示名称', version: '版本号 (SemVer)',
  desc: '功能简介', prompt: '专家系统提示词', skillBody: 'SKILL.md 指令内容', url: 'MCP 服务器地址 (Streamable HTTP URL)',
  dependencies: '依赖能力包（每行一个 npm 包名@版本范围）', connectors: '所需 MCP 连接器（每行一个 npm 包名）',
  embeddedSkill: '内嵌技能说明（可选）', dependencyHint: '使用助手前，请在插件页安装并启用所需能力',
  submitHint: '提交版本后等待审核，审核通过后同事即可安装。', directPublish: '审核并直接上架',
  bundleFile: 'Bundle 压缩包 (.tgz)', chooseFile: '请选择 .tgz 文件', scanWarning: '扫描提示',
  showNotes: '查看版本说明', hideNotes: '收起版本说明', emptyNotes: '此版本未提供说明', wrongNotes: '服务端未返回所选版本的说明',
} as const

type LocaleKey = keyof typeof zh
type Translate = (key: LocaleKey, values?: Record<string, string | number>) => string

const en: Record<LocaleKey, string> = {
  tabTitle: 'Enterprise market', subPrivate: 'Private packages', subPublish: 'Submit a capability', subPublic: 'Public packages',
  searchPrivatePlaceholder: 'Search private packages', searchPublicPlaceholder: 'Search community and npm packages',
  refresh: 'Refresh', searchBtn: 'Search', syncCatalog: 'Sync public catalog', installBtn: 'Install',
  approveBtn: 'Approve version', restoreBtn: 'Publish again', disableBtn: 'Unpublish', rejectBtn: 'Decline version',
  deleteBtn: 'Delete package', confirmDelete: 'Permanently delete all versions of {name}?', deleted: 'Deleted {name}',
  mirrorBtn: 'Mirror to private registry', mirrored: 'Mirrored {id}', synced: 'Synced {count} public packages',
  publishBtn: 'Submit version', uploadBtn: 'Submit archive', pendingReceipt: 'Submitted {id} for review', publishedReceipt: 'Published {id}',
  emptyPrivate: 'No matching private packages', emptyPublic: 'No matching public packages', loading: 'Loading…',
  kindAssistant: 'Expert assistant', kindSkill: 'Skill bundle', kindConnector: 'MCP connector',
  statusAll: 'All version statuses', statusPublished: 'Published', statusPending: 'Pending review', statusDisabled: 'Unpublished',
  versionLabel: 'Version {version}', statusChanged: '{id} · {status}', compactCount: '{count} public packages',
  synonyms: 'Related terms', kind: 'Capability type', name: 'npm package name', title: 'Display name', version: 'Version (SemVer)',
  desc: 'Description', prompt: 'System prompt', skillBody: 'SKILL.md instructions', url: 'MCP server URL (Streamable HTTP)',
  dependencies: 'Required bundles (one npm name@version range per line)', connectors: 'Required MCP connectors (one npm name per line)',
  embeddedSkill: 'Bundled skill instructions (optional)', dependencyHint: 'Install and enable these dependencies in Plugins before using the assistant',
  submitHint: 'Teammates can install a submitted version after a reviewer approves it.', directPublish: 'Approve and publish now',
  bundleFile: 'Bundle archive (.tgz)', chooseFile: 'Choose a .tgz file', scanWarning: 'Scan warning',
  showNotes: 'View release notes', hideNotes: 'Hide release notes', emptyNotes: 'No release notes provided', wrongNotes: 'The server returned notes for a different version',
}

const NS = 'qianjin4Market'
type Status = 'published' | 'pending' | 'disabled'
const statusKey = { published: 'statusPublished', pending: 'statusPending', disabled: 'statusDisabled' } as const
type LocalText = string | Record<string, string>

interface Release {
  readonly version: string
  readonly status: Status
  readonly title?: LocalText
  readonly description?: LocalText
  readonly required_connectors?: readonly string[]
  readonly bundle_dependencies?: Record<string, string>
  readonly scan?: { readonly capabilities?: string[]; readonly warnings?: string[] }
}

interface PrivatePkgEntry {
  readonly name: string
  readonly title: LocalText
  readonly description: LocalText
  readonly category: string
  readonly status: Status
  readonly versions: readonly Release[]
  readonly pinned_version?: string | null
  readonly capabilities: readonly string[]
  readonly install?: { readonly spec: string; readonly registry: string } | null
}

interface PublicPkgEntry {
  readonly name: string
  readonly title: LocalText
  readonly description: LocalText
  readonly category?: string
  readonly source: string
  readonly latest_version?: string
}

interface PublicResults {
  entries: PublicPkgEntry[]
  total: number
  expanded_synonyms?: string[]
}

interface Access { can_submit: boolean; can_review: boolean }
interface Receipt { package: { name: string }; version: { version: string; status: Status } }
const readOnly: Access = { can_submit: false, can_review: false }

function localizedText(value: LocalText | undefined, fallback: string): string {
  if (!value) return fallback
  if (typeof value === 'string') return value
  const language = document.documentElement.lang.split('-')[0] || 'zh'
  return value[language] ?? value.en ?? value.zh ?? Object.values(value)[0] ?? fallback
}

async function marketRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  const url = new URL('api/qianjin4-market/' + path, document.baseURI)
  const response = await fetch(url.href, { credentials: 'same-origin', cache: 'no-store', ...options })
  if (response.ok) return await response.json() as T
  const text = await response.text()
  let detail: unknown
  try { detail = JSON.parse(text).detail }
  catch { detail = text }
  if (Array.isArray(detail)) {
    detail = detail.map(item => [...(item.loc ?? []), item.msg].join(' · ')).join('\n')
  }
  throw new Error(typeof detail === 'string' && detail ? detail : text || 'HTTP ' + String(response.status))
}

function jsonBody(body: unknown, method = 'POST'): RequestInit {
  return { method, headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) }
}

const STYLES = `
.q4m-root { display: flex; flex-direction: column; gap: 14px; padding: 8px 0 32px; color: var(--dsw-alias-label-primary, #111827); }
.q4m-nav { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; justify-content: space-between; }
.q4m-pills { display: flex; gap: 6px; flex-wrap: wrap; }
.q4m-pill { padding: 6px 12px; border-radius: 999px; border: 1px solid var(--dsw-alias-border-l2, #d1d5db); background: transparent; color: inherit; cursor: pointer; font-size: 13px; font-weight: 500; }
.q4m-pill[data-active="true"] { background: var(--dsw-alias-brand-primary, #3b5bfd); border-color: var(--dsw-alias-brand-primary, #3b5bfd); color: #fff; }
.q4m-bar { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
.q4m-input, .q4m-select, .q4m-textarea { padding: 7px 11px; border-radius: 8px; border: 1px solid var(--dsw-alias-border-l2, #d1d5db); background: var(--dsw-alias-bg-surface, #fff); color: inherit; font-size: 13px; }
.q4m-btn { padding: 6px 12px; border-radius: 8px; border: 1px solid var(--dsw-alias-border-l2, #d1d5db); background: var(--dsw-alias-bg-surface, #fff); color: inherit; cursor: pointer; font-size: 12.5px; font-weight: 500; }
.q4m-btn[data-primary="true"] { background: var(--dsw-alias-brand-primary, #3b5bfd); border-color: var(--dsw-alias-brand-primary, #3b5bfd); color: #fff; }
.q4m-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 12px; }
.q4m-card { border: 1px solid var(--dsw-alias-border-l2, #e5e7eb); border-radius: 10px; padding: 14px; background: var(--dsw-alias-bg-layer-1, #fff); display: flex; flex-direction: column; gap: 8px; }
.q4m-title { font-size: 14px; font-weight: 600; margin: 0; }
.q4m-sub { font-size: 12px; opacity: 0.68; font-family: monospace; }
.q4m-desc { font-size: 13px; opacity: 0.85; margin: 0; }
.q4m-tags { display: flex; flex-wrap: wrap; gap: 5px; }
.q4m-tag { font-size: 11.5px; padding: 1px 7px; border-radius: 99px; background: rgba(59, 91, 253, 0.1); color: var(--dsw-alias-brand-primary, #3b5bfd); }
.q4m-actions { display: flex; flex-wrap: wrap; gap: 6px; margin-top: auto; padding-top: 8px; }
.q4m-form { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; border: 1px solid var(--dsw-alias-border-l2, #e5e7eb); border-radius: 10px; padding: 16px; }
.q4m-row { display: flex; flex-direction: column; gap: 4px; }
.q4m-row-full { grid-column: 1 / -1; }
.q4m-notice { font-size: 12.5px; padding: 8px 12px; border-radius: 8px; background: rgba(59, 91, 253, 0.08); }
.q4m-search { flex: 1; min-width: min(240px, 100%); }
.q4m-submission, .q4m-release { display: grid; gap: 8px; }
.q4m-release { border-top: 1px solid var(--dsw-alias-border-l2, #e5e7eb); padding-top: 8px; }
.q4m-release .q4m-actions { margin: 0; padding: 0; }
.q4m-release strong { font-weight: 500; }
.q4m-deps { font-size: 12.5px; overflow-wrap: anywhere; }
.q4m-readme { max-height: 20rem; overflow: auto; white-space: pre-wrap; overflow-wrap: anywhere; font: inherit; }
.q4m-root [hidden] { display: none !important; }
.q4m-btn:disabled { opacity: .6; cursor: wait; }
@media (max-width: 650px) { .q4m-form, .q4m-grid { grid-template-columns: minmax(0, 1fr); } }
`

function ensureStyles(): void {
  if (typeof document === 'undefined') return
  if (document.querySelector('style[data-plugin-css="@qianjin4/market-client"]') !== null) return
  const style = document.createElement('style')
  style.dataset.plugin = '@qianjin4/market-client'
  style.dataset.pluginCss = '@qianjin4/market-client'
  style.textContent = STYLES
  document.head.appendChild(style)
}

type RunAction = (action: () => Promise<void>) => Promise<boolean>

function dependencyMap(raw: string): Record<string, string> {
  const specs = raw.split(/\r?\n/u).map(line => line.trim()).filter(Boolean)
  return Object.fromEntries(specs.map(spec => {
    const at = spec.lastIndexOf('@')
    return at > 0 ? [spec.slice(0, at).trim(), spec.slice(at + 1).trim()] : [spec, '*']
  }))
}

function SubmissionForm({ t, canReview, busy, run, submitted }: {
  t: Translate; canReview: boolean; busy: boolean; run: RunAction; submitted: (receipt: Receipt) => void
}): ReactNode {
  const [kind, setKind] = useState('assistant')

  async function submit(form: HTMLFormElement, upload: boolean) {
    await run(async () => {
      const fields = new FormData(form)
      const field = (key: string) => String(fields.get(key) ?? '').trim()
      const direct = canReview && fields.has('direct')
      let receipt: Receipt
      if (upload) {
        const input = form.elements.namedItem('file') as HTMLInputElement
        const file = input.files?.[0]
        if (!file) throw new Error(t('chooseFile'))
        const body = new FormData()
        body.set('file', file)
        body.set('auto_publish', String(direct))
        receipt = await marketRequest<Receipt>('packages/upload', { method: 'POST', body })
        input.value = ''
      } else {
        const name = field('name')
        const title = field('title') || name
        const payload: Record<string, unknown> = {
          kind, name, version: field('version'), title: { zh: title, en: title },
          description: field('description') || title, auto_publish: direct,
        }
        if (kind === 'assistant') {
          payload.system_prompt = field('body')
          payload.skill_markdown = field('embedded')
          payload.bundle_dependencies = dependencyMap(field('dependencies'))
          payload.required_connectors = [...new Set(field('connectors').split(/[\s,，]+/u).filter(Boolean))]
        } else if (kind === 'skill') payload.skill_markdown = field('body')
        else payload.url = field('url')
        receipt = await marketRequest<Receipt>('packages/declarative', jsonBody(payload))
      }
      const check = form.elements.namedItem('direct') as HTMLInputElement | null
      if (check) check.checked = false
      submitted(receipt)
    })
  }

  const directChoice = canReview && <label><input type="checkbox" name="direct" /> {t('directPublish')}</label>
  return <>
    <p className="q4m-desc">{t('submitHint')}</p>
    <form className="q4m-form" onSubmit={event => { event.preventDefault(); void submit(event.currentTarget, false) }}>
      <label className="q4m-row">{t('kind')}
        <select className="q4m-select" value={kind} onChange={event => { setKind(event.target.value) }}>
          <option value="assistant">{t('kindAssistant')}</option>
          <option value="skill">{t('kindSkill')}</option>
          <option value="connector">{t('kindConnector')}</option>
        </select>
      </label>
      <label className="q4m-row">{t('name')}
        <input name="name" className="q4m-input" required placeholder="@qianjin4/travel-assistant" />
      </label>
      <label className="q4m-row">{t('title')}<input name="title" className="q4m-input" /></label>
      <label className="q4m-row">{t('version')}<input name="version" className="q4m-input" required defaultValue="1.0.0" /></label>
      <label className="q4m-row q4m-row-full">{t('desc')}<input name="description" className="q4m-input" /></label>
      <label className="q4m-row q4m-row-full" hidden={kind === 'connector'}>{t(kind === 'skill' ? 'skillBody' : 'prompt')}
        <textarea name="body" className="q4m-textarea" rows={5} required={kind !== 'connector'} />
      </label>
      <label className="q4m-row q4m-row-full" hidden={kind !== 'connector'}>{t('url')}
        <input name="url" className="q4m-input" required={kind === 'connector'} placeholder="https://mcp.example.com/mcp" />
      </label>
      <label className="q4m-row" hidden={kind !== 'assistant'}>{t('dependencies')}
        <textarea name="dependencies" className="q4m-textarea" rows={2} placeholder="@qianjin4/travel-policy@^1.0.0" />
      </label>
      <label className="q4m-row" hidden={kind !== 'assistant'}>{t('connectors')}
        <textarea name="connectors" className="q4m-textarea" rows={2} placeholder="@qianjin4/travel-mcp" />
      </label>
      <label className="q4m-row q4m-row-full" hidden={kind !== 'assistant'}>{t('embeddedSkill')}
        <textarea name="embedded" className="q4m-textarea" rows={2} />
      </label>
      <div className="q4m-bar q4m-row-full">
        <button type="submit" className="q4m-btn" data-primary="true" disabled={busy}>{t('publishBtn')}</button>
        {directChoice}
      </div>
    </form>
    <form className="q4m-form" onSubmit={event => { event.preventDefault(); void submit(event.currentTarget, true) }}>
      <label className="q4m-row q4m-row-full">{t('bundleFile')}
        <input type="file" name="file" accept=".tgz,.tar.gz,application/gzip" />
      </label>
      <div className="q4m-bar q4m-row-full">
        <button type="submit" className="q4m-btn" disabled={busy}>{t('uploadBtn')}</button>
        {directChoice}
      </div>
    </form>
  </>
}

function ReleaseNotes({ name, version, t }: { name: string; version: string; t: Translate }): ReactNode {
  const [open, setOpen] = useState(false)
  const [notes, setNotes] = useState('')
  useEffect(() => {
    if (!open) return
    const controller = new AbortController()
    const read = async () => {
      const data = await marketRequest<{ detail_version: string; readme_markdown: string }>(
        'package?' + new URLSearchParams({ name, version }), { signal: controller.signal },
      )
      if (data.detail_version !== version) throw new Error(t('wrongNotes'))
      if (!controller.signal.aborted) setNotes(data.readme_markdown || t('emptyNotes'))
    }
    void read().catch(error => { if (!controller.signal.aborted) setNotes(error.message) })
    return () => { controller.abort() }
  }, [open, name, version, t])
  return <div><button type="button" className="q4m-btn" aria-expanded={open}
    onClick={() => { setNotes(''); setOpen(value => !value) }}>{t(open ? 'hideNotes' : 'showNotes')}</button>
    {open && <pre className="q4m-readme" aria-live="polite">{notes || t('loading')}</pre>}
  </div>
}

function PackageCard({ pkg, statusFilter, canReview, busy, t, install, review, remove, findDependency }: {
  pkg: PrivatePkgEntry; statusFilter: string; canReview: boolean; busy: boolean; t: Translate
  install: TabProps['install']; review: (name: string, version: string, status: Status) => void
  remove: (name: string) => void; findDependency: (name: string) => void
}): ReactNode {
  const title = localizedText(pkg.title, pkg.name)
  const description = localizedText(pkg.description, '')
  const releases = pkg.versions.map(v => ({ ...v, status: v.status ?? pkg.status }))
    .filter(v => (canReview || v.status === 'published') && (!statusFilter || statusFilter === v.status))
  if (!releases.length) return null
  return <div className="q4m-card">
    <div><h4 className="q4m-title">{title}</h4><div className="q4m-sub">{pkg.name}</div></div>
    <p className="q4m-desc">{description}</p>
    <div className="q4m-tags"><span className="q4m-tag">{pkg.category}</span>
      {pkg.capabilities.map(cap => <span key={cap} className="q4m-tag">{cap}</span>)}
    </div>
    {releases.map(v => {
      const approved = v.status === 'published'
      const versionTitle = localizedText(v.title, title)
      const versionDesc = localizedText(v.description, description)
      const deps = new Map(Object.entries(v.bundle_dependencies ?? {}))
      for (const name of v.required_connectors ?? []) if (!deps.has(name)) deps.set(name, '*')
      return <div key={v.version} className="q4m-release" role="group" aria-label={t('versionLabel', { version: v.version })}>
        <div className="q4m-bar"><strong>{v.version}</strong><span className="q4m-tag">{t(statusKey[v.status])}</span></div>
        {versionTitle !== title && <strong>{versionTitle}</strong>}
        {versionDesc !== description && <p className="q4m-desc">{versionDesc}</p>}
        {canReview && <div className="q4m-tags">
          {v.scan?.capabilities?.map(cap => <span key={cap} className="q4m-tag">{cap}</span>)}
          {v.scan?.warnings?.map(warning => <span key={warning} className="q4m-tag">{t('scanWarning')} · {warning}</span>)}
        </div>}
        {deps.size > 0 && <div className="q4m-deps">{t('dependencyHint')}
          <div className="q4m-tags">{[...deps].map(([name, range]) =>
            <button type="button" key={name} className="q4m-btn" onClick={() => { findDependency(name) }}>{name}@{range}</button>)}</div>
        </div>}
        {canReview && <ReleaseNotes name={pkg.name} version={v.version} t={t} />}
        <div className="q4m-actions">
          {approved && install && pkg.install && (!pkg.pinned_version || pkg.pinned_version === v.version) &&
            <button type="button" className="q4m-btn" data-primary="true" onClick={() => {
              install({ title: versionTitle, version: v.version, spec: pkg.name + '@' + v.version, registry: pkg.install!.registry })
            }}>{t('installBtn')}</button>}
          {canReview && !approved && <button type="button" className="q4m-btn" data-primary="true" disabled={busy}
            onClick={() => { review(pkg.name, v.version, 'published') }}>{t(v.status === 'disabled' ? 'restoreBtn' : 'approveBtn')}</button>}
          {canReview && v.status !== 'disabled' && <button type="button" className="q4m-btn" disabled={busy}
            onClick={() => { review(pkg.name, v.version, 'disabled') }}>{t(approved ? 'disableBtn' : 'rejectBtn')}</button>}
        </div>
      </div>
    })}
    {canReview && <div className="q4m-actions"><button type="button" className="q4m-btn" disabled={busy}
      onClick={() => { remove(pkg.name) }}>{t('deleteBtn')}</button></div>}
  </div>
}

/** Render the enterprise market in the Plugins tab with the active Host profile's permissions. */
export function EnterpriseMarketTab({ install, t }: TabProps): ReactNode {
  const [subTab, setSubTab] = useState<'private' | 'publish' | 'public'>('private')
  const [access, setAccess] = useState<Access | null>(null)
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const [revision, setRevision] = useState(0)
  const [privQuery, setPrivQuery] = useState('')
  const [privStatus, setPrivStatus] = useState('')
  const [privList, setPrivList] = useState<readonly PrivatePkgEntry[]>([])
  const [pubQuery, setPubQuery] = useState('')
  const [publicResults, setPublicResults] = useState<PublicResults>({ entries: [], total: 0 })
  const [loading, setLoading] = useState(true)
  const canReview = access?.can_review === true
  const canSubmit = access?.can_submit === true
  const accessReady = access !== null

  useEffect(() => { ensureStyles() }, [])
  useEffect(() => {
    const controller = new AbortController()
    void marketRequest<Access>('access', { signal: controller.signal }).then(value => {
      if (!controller.signal.aborted) setAccess({ can_submit: value.can_submit === true, can_review: value.can_review === true })
    }, error => {
      if (!controller.signal.aborted) { setAccess(readOnly); setNotice(error.message) }
    })
    return () => { controller.abort() }
  }, [revision])
  useEffect(() => {
    if (subTab === 'publish' && access && !canSubmit) setSubTab('private')
  }, [subTab, access, canSubmit])

  useEffect(() => {
    if (!accessReady || subTab === 'publish') return
    const controller = new AbortController()
    const { signal } = controller
    const load = async () => {
      setLoading(true)
      if (subTab === 'private') {
        const params = new URLSearchParams()
        if (privQuery.trim()) params.set('q', privQuery.trim())
        if (canReview && privStatus) params.set('status', privStatus)
        const data = await marketRequest<{ entries: PrivatePkgEntry[] }>('packages?' + params, { signal })
        if (!signal.aborted) setPrivList(data.entries)
      } else {
        const params = new URLSearchParams({ q: pubQuery.trim(), limit: '24' })
        const data = await marketRequest<PublicResults>('public/search?' + params, { signal })
        if (!signal.aborted) setPublicResults(data)
      }
    }
    void load().catch(error => { if (!signal.aborted) setNotice(error.message) })
      .finally(() => { if (!signal.aborted) setLoading(false) })
    return () => { controller.abort() }
  }, [accessReady, canReview, subTab, privQuery, privStatus, pubQuery, revision])

  const refresh = () => setRevision(value => value + 1)

  const run: RunAction = async action => {
    setBusy(true)
    setNotice('')
    try { await action(); return true }
    catch (error) { setNotice(error instanceof Error ? error.message : String(error)); return false }
    finally { setBusy(false) }
  }

  function submitted(receipt: Receipt) {
    const id = receipt.package.name + '@' + receipt.version.version
    setNotice(t(receipt.version.status === 'published' ? 'publishedReceipt' : 'pendingReceipt', { id }))
    setSubTab('private')
    refresh()
  }

  function review(name: string, version: string, status: Status) {
    void run(async () => {
      const query = new URLSearchParams({ name, version })
      await marketRequest('package?' + query, jsonBody({ status }, 'PATCH'))
      setNotice(t('statusChanged', { id: name + '@' + version, status: t(statusKey[status]) }))
      refresh()
    })
  }

  function remove(name: string) {
    if (!window.confirm(t('confirmDelete', { name }))) return
    void run(async () => {
      await marketRequest('package?' + new URLSearchParams({ name }), { method: 'DELETE' })
      setNotice(t('deleted', { name }))
      refresh()
    })
  }

  function mirror(pkg: PublicPkgEntry) {
    void run(async () => {
      const result = await marketRequest<Receipt>('public/mirror', jsonBody({
        name: pkg.name, version: pkg.latest_version, category: pkg.category,
      }))
      setNotice(t('mirrored', { id: result.package.name + '@' + result.version.version }))
    })
  }

  function syncPublic() {
    void run(async () => {
      const data = await marketRequest<{ plugin_count: number; last_error?: string }>('public/sync', { method: 'POST' })
      if (data.last_error) throw new Error(data.last_error)
      setNotice(t('synced', { count: data.plugin_count }))
      refresh()
    })
  }

  return <div className="q4m-root" data-testid="qianjin4-enterprise-market">
    <div className="q4m-nav"><div className="q4m-pills">
      <button type="button" className="q4m-pill" data-active={subTab === 'private'} onClick={() => { setSubTab('private') }}>{t('subPrivate')}</button>
      {canSubmit && <button type="button" className="q4m-pill" data-active={subTab === 'publish'} onClick={() => { setSubTab('publish') }}>{t('subPublish')}</button>}
      <button type="button" className="q4m-pill" data-active={subTab === 'public'} onClick={() => { setSubTab('public') }}>{t('subPublic')}</button>
    </div></div>
    {notice && <div className="q4m-notice" role="status">{notice}</div>}
    {subTab === 'private' && <>
      <div className="q4m-bar">
        <input className="q4m-input q4m-search" value={privQuery} placeholder={t('searchPrivatePlaceholder')}
          aria-label={t('searchPrivatePlaceholder')} onChange={event => { setPrivQuery(event.target.value) }} />
        {canReview && <select className="q4m-select" aria-label={t('statusAll')} value={privStatus} onChange={event => { setPrivStatus(event.target.value) }}>
          <option value="">{t('statusAll')}</option><option value="published">{t('statusPublished')}</option>
          <option value="pending">{t('statusPending')}</option><option value="disabled">{t('statusDisabled')}</option>
        </select>}
        <button type="button" className="q4m-btn" onClick={refresh}>{t('refresh')}</button>
      </div>
      {loading ? <div>{t('loading')}</div> : privList.length === 0 ? <div>{t('emptyPrivate')}</div> :
        <div className="q4m-grid">{privList.map(pkg => <PackageCard key={pkg.name} pkg={pkg} t={t} busy={busy} canReview={canReview}
          install={install} review={review} remove={remove} statusFilter={canReview ? privStatus : ''}
          findDependency={name => { setPrivStatus(''); setPrivQuery(name); setPubQuery(name) }} />)}</div>}
    </>}
    {canSubmit && <section className="q4m-submission" hidden={subTab !== 'publish'}>
      <SubmissionForm t={t} canReview={canReview} busy={busy} run={run} submitted={submitted} />
    </section>}
    {subTab === 'public' && <>
      <div className="q4m-bar">
        <input className="q4m-input q4m-search" value={pubQuery} placeholder={t('searchPublicPlaceholder')}
          aria-label={t('searchPublicPlaceholder')} onChange={event => { setPubQuery(event.target.value) }} />
        <button type="button" className="q4m-btn" data-primary="true" onClick={refresh}>{t('searchBtn')}</button>
        {canReview && <button type="button" className="q4m-btn" disabled={busy} onClick={syncPublic}>{t('syncCatalog')}</button>}
      </div>
      <div className="q4m-sub">{t('compactCount', { count: publicResults.total })}
        {!!publicResults.expanded_synonyms?.length && ' · ' + t('synonyms') + ' ' + publicResults.expanded_synonyms.slice(0, 5).join(', ')}</div>
      {loading ? <div>{t('loading')}</div> : publicResults.entries.length === 0 ? <div>{t('emptyPublic')}</div> :
        <div className="q4m-grid">{publicResults.entries.map(pkg => {
          const title = localizedText(pkg.title, pkg.name)
          return <div key={pkg.name} className="q4m-card">
            <div><h4 className="q4m-title">{title}</h4><div className="q4m-sub">{pkg.name} {pkg.latest_version}</div></div>
            <p className="q4m-desc">{localizedText(pkg.description, '')}</p>
            <div className="q4m-tags"><span className="q4m-tag">{pkg.source}</span>{pkg.category && <span className="q4m-tag">{pkg.category}</span>}</div>
            <div className="q4m-actions">
              {install && <button type="button" className="q4m-btn" data-primary="true" onClick={() => {
                install({ spec: pkg.latest_version ? pkg.name + '@' + pkg.latest_version : pkg.name, title, version: pkg.latest_version ?? 'latest' })
              }}>{t('installBtn')}</button>}
              {canReview && <button type="button" className="q4m-btn" disabled={busy} onClick={() => { mirror(pkg) }}>{t('mirrorBtn')}</button>}
            </div>
          </div>
        })}</div>}
    </>}
  </div>
}

interface BrowserClientContext {
  effect(fn: () => () => void, label?: string): void
  locale: {
    register(namespace: string, dictionaries: Record<string, Record<string, string>>): () => void
    bind(namespace: string): (key: LocaleKey) => string
  }
  slots: {
    inject(slotName: string, register: () => () => void): void
    register(
      options: { name: string; id: string; label: () => string; locale: string },
      component: (props: TabProps) => ReactNode,
    ): () => void
  }
}

export const inject = ['slots', 'locale']

export function apply(ctx: BrowserClientContext): void {
  ctx.effect(() => ctx.locale.register(NS, { zh, en }), 'qianjin4-market-client: dictionaries')
  const t = ctx.locale.bind(NS)
  ctx.slots.inject('plugins.tab', () =>
    ctx.slots.register(
      {
        name: 'plugins.tab',
        id: 'qianjin4-enterprise-market',
        label: () => t('tabTitle'),
        locale: NS,
      },
      EnterpriseMarketTab,
    ),
  )
}
