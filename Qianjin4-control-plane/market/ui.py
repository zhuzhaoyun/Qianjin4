# SPDX-License-Identifier: Apache-2.0
"""Self-contained Enterprise Capability Market Web Console (`/market/console`)."""

from __future__ import annotations

MARKET_CONSOLE_HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Qianjin4 能力市场控制台 · 私有包管理与公共包检索</title>
<style>
  :root {
    --ink: #0f1729; --ink-2: #3a4459; --ink-3: #6b7489;
    --line: #e3e7ef; --bg: #f6f7fb; --card: #ffffff;
    --brand: #3b5bfd; --brand-hover: #2c47d8; --brand-soft: #eef1ff;
    --ok: #12805c; --ok-soft: #e7f6ef;
    --warn: #a15c00; --warn-soft: #fff4e0;
    --danger: #b42318; --danger-soft: #fdecea;
    --purple: #6e35c9; --purple-soft: #f3ecfd;
    --radius: 10px;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; background: var(--bg); color: var(--ink);
    font: 14px/1.6 -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
  }
  header {
    background: var(--card); border-bottom: 1px solid var(--line);
    padding: 16px 28px; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px;
  }
  .brand-title { font-size: 18px; font-weight: 700; display: flex; align-items: center; gap: 10px; }
  .badge {
    display: inline-block; padding: 2px 8px; border-radius: 99px; font-size: 12px; font-weight: 600;
    background: var(--brand-soft); color: var(--brand);
  }
  .badge.ok { background: var(--ok-soft); color: var(--ok); }
  .badge.warn { background: var(--warn-soft); color: var(--warn); }
  .badge.danger { background: var(--danger-soft); color: var(--danger); }
  .badge.purple { background: var(--purple-soft); color: var(--purple); }
  .container { max-width: 1240px; margin: 0 auto; padding: 20px 28px 60px; }
  .tabs { display: flex; gap: 8px; border-bottom: 1px solid var(--line); margin-bottom: 20px; }
  .tab-btn {
    padding: 10px 18px; border: 0; background: transparent; cursor: pointer;
    font-size: 14px; font-weight: 600; color: var(--ink-3); border-bottom: 2px solid transparent;
  }
  .tab-btn.active { color: var(--brand); border-bottom-color: var(--brand); }
  .toolbar { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 16px; align-items: center; }
  input[type="text"], input[type="password"], select, textarea {
    padding: 8px 12px; border: 1px solid var(--line); border-radius: 8px;
    font: inherit; color: var(--ink); background: #fff;
  }
  input[type="text"]:focus, select:focus, textarea:focus { outline: 2px solid var(--brand-soft); border-color: var(--brand); }
  .btn {
    padding: 8px 14px; border-radius: 8px; border: 1px solid var(--line);
    background: #fff; color: var(--ink); font-weight: 600; cursor: pointer; font-size: 13px;
  }
  .btn:hover { background: #f2f4f9; }
  .btn.primary { background: var(--brand); color: #fff; border-color: var(--brand); }
  .btn.primary:hover { background: var(--brand-hover); }
  .btn.danger { color: var(--danger); border-color: #f4c7c3; }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(360px, 1fr)); gap: 14px; }
  .card {
    background: var(--card); border: 1px solid var(--line); border-radius: var(--radius);
    padding: 16px 18px; display: flex; flex-direction: column; gap: 10px;
  }
  .card-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; }
  .card-title { font-weight: 700; font-size: 15px; margin: 0; word-break: break-all; }
  .card-sub { font-size: 12px; color: var(--ink-3); font-family: Consolas, monospace; }
  .card-desc { color: var(--ink-2); font-size: 13.5px; margin: 0; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
  .tags { display: flex; flex-wrap: wrap; gap: 6px; }
  .card-actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: auto; padding-top: 8px; border-top: 1px solid #f0f2f7; }
  .release { display: grid; gap: 5px; padding-top: 10px; border-top: 1px solid var(--line); }
  .release-head { display: flex; align-items: center; gap: 8px; }
  .release .card-actions { margin: 0; padding: 0; border: 0; }
  .deps { font-size: 12.5px; color: var(--ink-2); overflow-wrap: anywhere; }
  .deps button { border: 0; padding: 2px 4px; color: var(--brand); background: var(--brand-soft); cursor: pointer; }
  .readme { white-space: pre-wrap; overflow-wrap: anywhere; overflow: auto; max-height: 20rem; font: inherit; }
  .panel { background: var(--card); border: 1px solid var(--line); border-radius: var(--radius); padding: 20px; margin-bottom: 18px; }
  .form-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
  .form-row { display: flex; flex-direction: column; gap: 5px; }
  .form-row.full { grid-column: 1 / -1; }
  label { font-size: 12.5px; font-weight: 600; color: var(--ink-2); }
  .toast {
    position: fixed; right: 24px; bottom: 24px; background: #0f1729; color: #fff;
    padding: 10px 16px; border-radius: 8px; font-size: 13px; display: none; z-index: 50;
  }
  .kpis { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-bottom: 18px; }
  .kpi { background: var(--card); border: 1px solid var(--line); border-radius: var(--radius); padding: 12px 16px; }
  .kpi b { display: block; font-size: 22px; color: var(--brand); }
  .kpi span { font-size: 12px; color: var(--ink-3); }
  code { background: #f0f2f7; padding: 2px 6px; border-radius: 4px; font-family: Consolas, monospace; font-size: 12px; }
  .hidden, [hidden] { display: none !important; }
  .btn:disabled { opacity: .6; cursor: wait; }
  @media (max-width: 820px) { .form-grid, .kpis, .grid { grid-template-columns: 1fr; } .tabs { flex-wrap: wrap; } }
</style>
</head>
<body>
<header>
  <div class="brand-title">
    <span>Qianjin4 能力市场控制台</span>
    <span class="badge">Enterprise Control Plane</span>
  </div>
  <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
    <a class="btn" href="/market/index.json" target="_blank">综合索引 JSON</a>
    <a class="btn" href="/market/private/index.json" target="_blank">私有索引 JSON</a>
    <a class="btn" href="/market/plugins.json" target="_blank">dsh-market 目录</a>
    <input id="marketToken" type="password" aria-label="市场访问令牌" placeholder="投稿或审核令牌" autocomplete="off" style="width:160px">
    <span id="accessLabel" class="badge" aria-live="polite">正在读取权限</span>
  </div>
</header>

<div class="container">
  <div class="kpis">
    <div class="kpi"><b id="kpiPrivate">-</b><span>企业私有包总数</span></div>
    <div class="kpi"><b id="kpiPublished">-</b><span>已上架私有包</span></div>
    <div class="kpi" data-review hidden><b id="kpiPending">-</b><span>有待审版本的包</span></div>
    <div class="kpi"><b id="kpiPublic">-</b><span>已同步公共目录包</span></div>
  </div>

  <div class="tabs">
    <button class="tab-btn active" data-tab="private">企业私有包</button>
    <button class="tab-btn" data-tab="publish" data-submit hidden>提交能力</button>
    <button class="tab-btn" data-tab="public">公共包检索</button>
  </div>

  <!-- TAB 1: PRIVATE -->
  <section id="tab-private">
    <div class="toolbar">
      <input id="privQuery" type="text" placeholder="搜索私有包（支持中英同义词，如：报销、飞书、通知）" style="min-width:300px;flex:1">
      <select id="privStatus" aria-label="版本状态" data-review hidden onchange="loadPrivate()">
        <option value="">全部状态</option>
        <option value="published">已上架 (published)</option>
        <option value="pending">待审核 (pending)</option>
        <option value="disabled">已下架 (disabled)</option>
      </select>
      <select id="privCategory">
        <option value="">全部分类</option>
        <option value="assistant">专家助手</option>
        <option value="skill">技能包</option>
        <option value="connector">插件与连接器</option>
        <option value="tools">工具与能力</option>
      </select>
      <button class="btn primary" onclick="loadPrivate()">刷新列表</button>
    </div>
    <div id="privList" class="grid"></div>
  </section>

  <!-- TAB 2: PUBLISH -->
  <section id="tab-publish" class="hidden">
    <div class="panel">
      <h3 style="margin-top:0">零代码能力包</h3>
      <p>提交版本后等待审核，审核通过后同事即可安装。</p>
      <div class="form-grid">
        <div class="form-row">
          <label for="declKind">能力形态</label>
          <select id="declKind" onchange="syncDeclForm()">
            <option value="assistant">专家助手 (Agent Preset)</option>
            <option value="skill">技能包 (Skill Markdown)</option>
            <option value="connector">MCP 连接器 (Connector)</option>
          </select>
        </div>
        <div class="form-row">
          <label for="declName">包名 (npm 规范)</label>
          <input id="declName" type="text" placeholder="@qianjin4/travel-assistant">
        </div>
        <div class="form-row">
          <label for="declTitleZh">中文名称</label>
          <input id="declTitleZh" type="text" placeholder="差旅报销核对助手">
        </div>
        <div class="form-row">
          <label for="declVersion">版本号 (SemVer)</label>
          <input id="declVersion" type="text" value="1.0.0">
        </div>
        <div class="form-row full">
          <label for="declDesc">简介说明</label>
          <input id="declDesc" type="text" placeholder="按公司差旅标准自动核对发票金额、城市标准与缺件清单">
        </div>
        <div id="declPromptRow" class="form-row full">
          <label id="declBodyLabel" for="declBody">专家系统提示词 (System Prompt)</label>
          <textarea id="declBody" rows="6" placeholder="你是企业差旅报销审核专家助手，请按以下步骤核对员工提交的票据并输出缺件清单..."></textarea>
        </div>
        <div id="declConnectorRow" class="form-row full hidden">
          <label for="declMcpUrl">MCP Server 地址 (Streamable HTTP URL)</label>
          <input id="declMcpUrl" type="text" placeholder="https://mcp.corp.internal/knowledge/mcp">
        </div>
        <div class="form-row" data-assistant>
          <label for="declDeps">依赖能力包（每行一个 npm 包名@版本范围）</label>
          <textarea id="declDeps" rows="3" placeholder="@qianjin4/travel-policy@^1.0.0"></textarea>
        </div>
        <div class="form-row" data-assistant>
          <label for="declConnectors">所需 MCP 连接器（每行一个 npm 包名）</label>
          <textarea id="declConnectors" rows="3" placeholder="@qianjin4/travel-mcp"></textarea>
        </div>
        <div class="form-row full" data-assistant>
          <label for="declSkill">内嵌技能说明（可选）</label>
          <textarea id="declSkill" rows="3" placeholder="随助手一起安装的 SKILL.md 正文"></textarea>
        </div>
        <div class="toolbar" style="margin:0">
          <button id="declSubmit" class="btn primary" onclick="submitDeclarative()">提交版本</button>
          <label data-review hidden><input id="declAutoPublish" type="checkbox">审核并直接上架</label>
        </div>
      </div>
    </div>

    <div class="panel">
      <h3 style="margin-top:0">上传预构建能力包</h3>
      <div class="toolbar">
        <input id="tgzFile" aria-label="Bundle 压缩包" type="file" accept=".tgz,.tar.gz,application/gzip">
        <select id="tgzCategory" aria-label="压缩包分类">
          <option value="">自动识别分类</option>
          <option value="assistant">专家助手</option>
          <option value="skill">技能包</option>
          <option value="connector">插件与连接器</option>
          <option value="tools">工具与能力</option>
        </select>
        <button id="uploadSubmit" class="btn primary" onclick="uploadTarball()">提交压缩包</button>
        <label data-review hidden><input id="uploadAutoPublish" type="checkbox">审核并直接上架</label>
      </div>
      <div style="font-size:12.5px;color:var(--ink-3)">
        也可通过 npm 提交版本并等待审核 <code>npm publish --registry <span id="regUrlHint"></span></code>
      </div>
    </div>
  </section>

  <!-- TAB 3: PUBLIC -->
  <section id="tab-public" class="hidden">
    <div class="toolbar">
      <input id="pubQuery" type="text" placeholder="检索 7,400+ 社区公共包与 npm 实时包（例如：飞书、通知、记忆、主题、mcp）" style="min-width:320px;flex:1" onkeydown="if(event.key==='Enter')searchPublic()">
      <select id="pubSource">
        <option value="all">合并检索 (目录 + npm 实时)</option>
        <option value="catalog">仅已同步目录 (dsh-plugin-catalog)</option>
        <option value="npm">仅 npm 实时搜索</option>
      </select>
      <select id="pubSort">
        <option value="relevance">相关度优先</option>
        <option value="published">最新发布</option>
        <option value="downloads">下载量优先</option>
      </select>
      <button class="btn primary" onclick="searchPublic()">搜索公共包</button>
      <button class="btn" data-review hidden onclick="syncPublicCatalog()">同步最新目录</button>
    </div>
    <div id="pubMeta" style="font-size:12.5px;color:var(--ink-3);margin-bottom:12px"></div>
    <div id="pubList" class="grid"></div>
  </section>
</div>

<div id="toast" class="toast" role="status" aria-live="polite"></div>

<script>
const el = id => document.getElementById(id);
const tokenInput = el('marketToken');
const readOnly = { can_submit: false, can_review: false };
const statusText = { published: '已上架', pending: '待审核', disabled: '已下架' };
let access = readOnly;
let token = sessionStorage.getItem('q4_token') || '';
let session = new AbortController();
let privateQuery = 0;
let publicQuery = 0;
tokenInput.value = token;
el('regUrlHint').textContent = location.origin + '/registry/';

function showToast(message) {
  const toast = el('toast');
  toast.textContent = message;
  toast.style.display = 'block';
  clearTimeout(window.__toastTimer);
  window.__toastTimer = setTimeout(() => { toast.style.display = 'none'; }, 6500);
}

function report(error) {
  if (error.name !== 'AbortError') showToast(error.message || String(error));
}

async function api(path, options = {}) {
  const { signal } = session;
  const headers = new Headers(options.headers);
  if (token) headers.set('authorization', 'Bearer ' + token);
  const response = await fetch('/api/v1/market/' + path, { ...options, headers, signal, cache: 'no-store' });
  const text = await response.text();
  signal.throwIfAborted();
  if (!response.ok) {
    let detail;
    try { detail = JSON.parse(text).detail; }
    catch { detail = text; }
    if (Array.isArray(detail)) detail = detail.map(e => [...(e.loc || []), e.msg].join(' · ')).join('\n');
    throw new Error(detail || 'HTTP ' + response.status);
  }
  return text ? JSON.parse(text) : {};
}

const postJson = (path, body, method = 'POST') => api(path, {
  method, headers: { 'content-type': 'application/json' }, body: JSON.stringify(body),
});

function esc(value) {
  return String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}

function textZh(value) {
  if (!value || typeof value === 'string') return value || '';
  return value.zh || value.en || Object.values(value)[0] || '';
}

function selectTab(tab) {
  document.querySelectorAll('.tab-btn').forEach(btn => btn.classList.toggle('active', btn.dataset.tab === tab));
  ['private', 'publish', 'public'].forEach(id => el('tab-' + id).classList.toggle('hidden', id !== tab));
  if (tab === 'public') searchPublic();
}
document.querySelectorAll('.tab-btn').forEach(btn => btn.addEventListener('click', () => selectTab(btn.dataset.tab)));

function setAccess(value) {
  access = { can_submit: value.can_submit === true, can_review: value.can_review === true };
  document.querySelectorAll('[data-review]').forEach(node => { node.hidden = !access.can_review; });
  document.querySelectorAll('[data-submit]').forEach(node => { node.hidden = !access.can_submit; });
  el('accessLabel').textContent = access.can_review ? '可审核' : access.can_submit ? '可投稿' : '只读';
}

async function refreshAccess() {
  session.abort();
  session = new AbortController();
  const current = session;
  token = tokenInput.value.trim();
  sessionStorage.setItem('q4_token', token);
  setAccess(readOnly);
  el('privList').replaceChildren();
  el('pubList').replaceChildren();
  el('toast').style.display = 'none';
  el('privStatus').value = '';
  el('declAutoPublish').checked = el('uploadAutoPublish').checked = false;
  selectTab('private');
  try { setAccess(await api('access')); } catch (error) { report(error); }
  if (current === session) await loadPrivate();
}
tokenInput.addEventListener('change', refreshAccess);
tokenInput.addEventListener('keydown', e => { if (e.key === 'Enter') tokenInput.blur(); });

function syncDeclForm() {
  const kind = el('declKind').value;
  el('declPromptRow').hidden = kind === 'connector';
  el('declConnectorRow').classList.toggle('hidden', kind !== 'connector');
  document.querySelectorAll('[data-assistant]').forEach(row => { row.hidden = kind !== 'assistant'; });
  el('declBodyLabel').textContent = kind === 'skill' ? '技能指令内容 (SKILL.md 正文)' : '专家系统提示词 (System Prompt)';
}

async function loadSummary() {
  try {
    const data = await api('summary');
    el('kpiPrivate').textContent = data.private.total;
    el('kpiPublished').textContent = data.private.published;
    el('kpiPending').textContent = data.private.pending;
    el('kpiPublic').textContent = data.public.plugin_count;
  } catch (error) { report(error); }
}

function releaseHtml(pkg, release) {
  const name = esc(pkg.name);
  const ver = esc(release.version);
  const status = release.status;
  const attrs = `data-name="${name}" data-version="${ver}"`;
  const approved = status === 'published';
  const pinned = pkg.pinned_version;
  const title = textZh(release.title);
  const desc = textZh(release.description);
  const deps = new Map(Object.entries(release.bundle_dependencies || {}));
  for (const connector of release.required_connectors || []) {
    if (!deps.has(connector)) deps.set(connector, '*');
  }
  const warnings = access.can_review ? (release.scan?.warnings || []) : [];
  const capabilities = access.can_review ? (release.scan?.capabilities || []) : [];
  return `<div class="release" role="group" aria-label="版本 ${ver}">
    <div class="release-head"><strong>${ver}</strong><span class="badge ${approved ? 'ok' : status === 'pending' ? 'warn' : 'danger'}">${esc(statusText[status])}</span></div>
    ${title && title !== textZh(pkg.title) ? `<b>${esc(title)}</b>` : ''}
    ${desc && desc !== textZh(pkg.description) ? `<p class="card-desc">${esc(desc)}</p>` : ''}
    ${capabilities.length ? `<div class="tags">${capabilities.map(cap => `<span class="badge purple">${esc(cap)}</span>`).join('')}</div>` : ''}
    ${warnings.length ? `<div class="deps">扫描提示 · ${warnings.map(esc).join('；')}</div>` : ''}
    ${deps.size ? `<div class="deps">使用助手前，请在插件页安装并启用所需能力。 ${Array.from(deps, ([dep, range]) => `<button data-action="dependency" data-name="${esc(dep)}">${esc(dep)}@${esc(range)}</button>`).join(' ')}</div>` : ''}
    ${access.can_review ? `<div><button class="btn" data-action="notes" ${attrs} aria-expanded="false">查看版本说明</button><pre class="readme" hidden></pre></div>` : ''}
    <div class="card-actions">
      ${approved && (!pinned || pinned === release.version) ? `<button class="btn" data-action="install" ${attrs} data-registry="${esc(pkg.install?.registry || location.origin + '/registry/')}">复制安装命令</button>` : ''}
      ${access.can_review && !approved ? `<button class="btn primary" data-action="publish" ${attrs}>${status === 'disabled' ? '重新上架' : '审核上架'}</button>` : ''}
      ${access.can_review && status !== 'disabled' ? `<button class="btn" data-action="disable" ${attrs}>${approved ? '下架' : '拒绝版本'}</button>` : ''}
    </div></div>`;
}

async function loadPrivate() {
  const sequence = ++privateQuery;
  void loadSummary();
  const params = new URLSearchParams();
  const q = el('privQuery').value.trim();
  const status = access.can_review && el('privStatus').value;
  const category = el('privCategory').value;
  if (q) params.set('q', q);
  if (status) params.set('status', status);
  if (category) params.set('category', category);
  try {
    const data = await api('packages?' + params);
    if (sequence !== privateQuery) return;
    const cards = data.entries.map(pkg => {
      const versions = pkg.versions.map(v => ({ ...v, status: v.status || pkg.status }))
        .filter(v => (access.can_review || v.status === 'published') && (!status || v.status === status));
      if (!versions.length) return '';
      return `<div class="card">
        <div><h4 class="card-title">${esc(textZh(pkg.title))}</h4><div class="card-sub">${esc(pkg.name)} · ${esc(pkg.license)}</div></div>
        <p class="card-desc">${esc(textZh(pkg.description))}</p>
        <div class="tags"><span class="badge">${esc(pkg.category)}</span><span class="badge">${esc(pkg.origin)}</span>
          ${(pkg.capabilities || []).map(cap => `<span class="badge purple">${esc(cap)}</span>`).join('')}</div>
        ${versions.map(v => releaseHtml(pkg, v)).join('')}
        ${access.can_review ? `<div class="card-actions"><button class="btn danger" data-action="delete" data-name="${esc(pkg.name)}">删除整个包</button></div>` : ''}
      </div>`;
    }).join('');
    el('privList').innerHTML = cards || '<div class="panel">暂无匹配的私有包</div>';
  } catch (error) { report(error); }
}

async function copyInstall(name, ver, registry) {
  const cmd = `dsh plugin --profile web add ${name}${ver ? '@' + ver : ''}${registry ? ' --registry ' + registry : ''}`;
  if (!navigator.clipboard) { showToast(cmd); return; }
  await navigator.clipboard.writeText(cmd);
  showToast('已复制 ' + cmd);
}

async function handleListClick(event) {
  const button = event.target.closest('button[data-action]');
  if (!button || button.disabled) return;
  const { action, name, version, registry, category } = button.dataset;
  button.disabled = true;
  try {
    if (action === 'install') { await copyInstall(name, version, registry); return; }
    if (action === 'dependency') {
      el('privQuery').value = name;
      el('privStatus').value = el('privCategory').value = '';
      await loadPrivate();
      return;
    }
    if (!access.can_review) return;
    if (action === 'mirror') {
      const result = await postJson('public/mirror', { name, version: version || null, category: category || null });
      showToast('已镜像 ' + result.package.name + '@' + result.version.version);
      await loadSummary();
      return;
    }
    const path = 'package/' + encodeURIComponent(name);
    if (action === 'notes') {
      const notes = button.nextElementSibling;
      if (notes.hidden) {
        const detail = await api(path + '?version=' + encodeURIComponent(version));
        if (detail.detail_version !== version) throw new Error('服务端未返回所选版本的说明');
        notes.textContent = detail.readme_markdown || '此版本未提供说明';
      }
      notes.hidden = !notes.hidden;
      button.textContent = notes.hidden ? '查看版本说明' : '收起版本说明';
      button.setAttribute('aria-expanded', String(!notes.hidden));
      return;
    }
    if (action === 'delete') {
      if (!confirm('永久删除 ' + name + ' 的所有版本？')) return;
      await api(path, { method: 'DELETE' });
      showToast('已删除 ' + name);
    } else {
      const status = action === 'publish' ? 'published' : 'disabled';
      await postJson(path + '?version=' + encodeURIComponent(version), { status }, 'PATCH');
      showToast(`${name}@${version} · ${statusText[status]}`);
    }
    await loadPrivate();
  } catch (error) { report(error); }
  finally { button.disabled = false; }
}
el('privList').addEventListener('click', handleListClick);
el('pubList').addEventListener('click', handleListClick);

function dependencyMap(text) {
  const specs = text.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
  return Object.fromEntries(specs.map(spec => {
    const at = spec.lastIndexOf('@');
    return at > 0 ? [spec.slice(0, at).trim(), spec.slice(at + 1).trim()] : [spec, '*'];
  }));
}

async function submitBundle(button, path, options) {
  if (!access.can_submit || button.disabled) return false;
  button.disabled = true;
  try {
    const { package: pkg, version } = await api(path, options);
    const id = pkg.name + '@' + version.version;
    showToast(version.status === 'published' ? '已上架 ' + id : '已提交 ' + id + '，等待审核');
    selectTab('private');
    await loadPrivate();
    return true;
  } catch (error) { report(error); return false; }
  finally { button.disabled = false; }
}

async function submitDeclarative() {
  const kind = el('declKind').value;
  const title = el('declTitleZh').value.trim();
  const body = {
    kind, name: el('declName').value.trim(), version: el('declVersion').value.trim(),
    title: { zh: title, en: title }, description: el('declDesc').value.trim(),
    auto_publish: access.can_review && el('declAutoPublish').checked,
  };
  if (kind === 'assistant') {
    body.system_prompt = el('declBody').value;
    body.skill_markdown = el('declSkill').value;
    body.bundle_dependencies = dependencyMap(el('declDeps').value);
    body.required_connectors = [...new Set(el('declConnectors').value.split(/[\s,，]+/).filter(Boolean))];
  } else if (kind === 'skill') body.skill_markdown = el('declBody').value;
  else body.url = el('declMcpUrl').value.trim();
  if (await submitBundle(el('declSubmit'), 'packages/declarative', {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body),
  })) el('declAutoPublish').checked = false;
}

async function uploadTarball() {
  const input = el('tgzFile');
  if (!input.files.length) { showToast('请选择 .tgz 文件'); return; }
  const body = new FormData();
  body.set('file', input.files[0]);
  body.set('auto_publish', String(access.can_review && el('uploadAutoPublish').checked));
  if (el('tgzCategory').value) body.set('category', el('tgzCategory').value);
  if (await submitBundle(el('uploadSubmit'), 'packages/upload', { method: 'POST', body })) {
    input.value = '';
    el('uploadAutoPublish').checked = false;
  }
}

function homepageLink(raw) {
  if (!raw) return '';
  try {
    const url = new URL(raw);
    return ['https:', 'http:'].includes(url.protocol) ? `<a class="btn" href="${esc(url.href)}" target="_blank" rel="noreferrer">主页</a>` : '';
  } catch { return ''; }
}

async function searchPublic() {
  const sequence = ++publicQuery;
  const params = new URLSearchParams({
    q: el('pubQuery').value.trim(), source: el('pubSource').value, sort: el('pubSort').value, limit: '24',
  });
  el('pubMeta').textContent = '正在检索公共包…';
  try {
    const data = await api('public/search?' + params);
    if (sequence !== publicQuery) return;
    const extra = (data.expanded_synonyms || []).slice(0, 6).join('、');
    el('pubMeta').textContent = `共匹配 ${data.total} 个公共包${extra ? ' · 同义词 ' + extra : ''}`;
    el('pubList').innerHTML = data.entries.map(p => {
      const attrs = `data-name="${esc(p.name)}" data-version="${esc(p.latest_version)}"`;
      return `<div class="card"><div class="card-head"><div>
        <h4 class="card-title">${esc(textZh(p.title))}</h4><div class="card-sub">${esc(p.name)} ${esc(p.latest_version)}</div>
        </div><span class="badge">${esc(p.source)}</span></div>
        <p class="card-desc">${esc(textZh(p.description))}</p>
        <div class="tags">${p.category ? `<span class="badge">${esc(p.category)}</span>` : ''}
          ${p.author ? `<span class="badge ok">${esc(p.author)}</span>` : ''}</div>
        <div class="card-actions"><button class="btn" data-action="install" ${attrs}>复制安装命令</button>
          ${access.can_review ? `<button class="btn primary" data-action="mirror" ${attrs} data-category="${esc(p.category)}">镜像入私有库</button>` : ''}
          ${homepageLink(p.homepage)}</div></div>`;
    }).join('') || '<div class="panel">未找到匹配的公共包</div>';
  } catch (error) {
    if (sequence === publicQuery && error.name !== 'AbortError') el('pubMeta').textContent = error.message;
  }
}

async function syncPublicCatalog() {
  if (!access.can_review) return;
  try {
    const d = await api('public/sync', { method: 'POST' });
    if (d.last_error) throw new Error(d.last_error);
    showToast('已同步 ' + d.plugin_count + ' 个公共包');
    await searchPublic();
    await loadSummary();
  } catch (error) { report(error); }
}

refreshAccess();
</script>
</body>
</html>
"""
