window.__ModuleLoader__.load({
	id: "@qianjin4/market-client",
	factory: (require) => {
		var module = { exports: {} };
		var exports = module.exports;
		Object.defineProperty(exports, Symbol.toStringTag, { value: "Module" });
		let react = require("react");
		let react_jsx_runtime = require("react/jsx-runtime");
		//#region src/client/index.tsx
		/**
		* Browser client half of `@qianjin4/market-client`: contributes the "企业市场管理"
		* (`Enterprise Market`) tab to `plugins.tab` on the DSH Plugins page.
		*/
		const zh = {
			tabTitle: "企业能力市场",
			subPrivate: "企业私有包",
			subPublish: "提交能力",
			subPublic: "公共包检索",
			searchPrivatePlaceholder: "搜索企业私有包",
			searchPublicPlaceholder: "检索社区公共包与 npm 实时包",
			refresh: "刷新",
			searchBtn: "搜索",
			syncCatalog: "同步公共目录",
			installBtn: "一键安装",
			approveBtn: "审核上架",
			restoreBtn: "重新上架",
			disableBtn: "下架",
			rejectBtn: "拒绝版本",
			deleteBtn: "删除整个包",
			confirmDelete: "永久删除 {name} 的所有版本？",
			deleted: "已删除 {name}",
			mirrorBtn: "镜像入私有库",
			mirrored: "已镜像 {id}",
			synced: "已同步 {count} 个公共包",
			publishBtn: "提交版本",
			uploadBtn: "提交压缩包",
			pendingReceipt: "已提交 {id}，等待审核",
			publishedReceipt: "已上架 {id}",
			emptyPrivate: "暂无匹配的私有包",
			emptyPublic: "未找到匹配的公共包",
			loading: "正在加载…",
			kindAssistant: "专家助手",
			kindSkill: "技能包",
			kindConnector: "MCP 连接器",
			statusAll: "全部版本状态",
			statusPublished: "已上架",
			statusPending: "待审核",
			statusDisabled: "已下架",
			versionLabel: "版本 {version}",
			statusChanged: "{id} · {status}",
			compactCount: "共匹配 {count} 个公共包",
			synonyms: "同义词",
			kind: "能力类型",
			name: "包名 (npm 规范)",
			title: "显示名称",
			version: "版本号 (SemVer)",
			desc: "功能简介",
			prompt: "专家系统提示词",
			skillBody: "SKILL.md 指令内容",
			url: "MCP 服务器地址 (Streamable HTTP URL)",
			dependencies: "依赖能力包（每行一个 npm 包名@版本范围）",
			connectors: "所需 MCP 连接器（每行一个 npm 包名）",
			embeddedSkill: "内嵌技能说明（可选）",
			dependencyHint: "使用助手前，请在插件页安装并启用所需能力",
			submitHint: "提交版本后等待审核，审核通过后同事即可安装。",
			directPublish: "审核并直接上架",
			bundleFile: "Bundle 压缩包 (.tgz)",
			chooseFile: "请选择 .tgz 文件",
			scanWarning: "扫描提示",
			showNotes: "查看版本说明",
			hideNotes: "收起版本说明",
			emptyNotes: "此版本未提供说明",
			wrongNotes: "服务端未返回所选版本的说明"
		};
		const en = {
			tabTitle: "Enterprise market",
			subPrivate: "Private packages",
			subPublish: "Submit a capability",
			subPublic: "Public packages",
			searchPrivatePlaceholder: "Search private packages",
			searchPublicPlaceholder: "Search community and npm packages",
			refresh: "Refresh",
			searchBtn: "Search",
			syncCatalog: "Sync public catalog",
			installBtn: "Install",
			approveBtn: "Approve version",
			restoreBtn: "Publish again",
			disableBtn: "Unpublish",
			rejectBtn: "Decline version",
			deleteBtn: "Delete package",
			confirmDelete: "Permanently delete all versions of {name}?",
			deleted: "Deleted {name}",
			mirrorBtn: "Mirror to private registry",
			mirrored: "Mirrored {id}",
			synced: "Synced {count} public packages",
			publishBtn: "Submit version",
			uploadBtn: "Submit archive",
			pendingReceipt: "Submitted {id} for review",
			publishedReceipt: "Published {id}",
			emptyPrivate: "No matching private packages",
			emptyPublic: "No matching public packages",
			loading: "Loading…",
			kindAssistant: "Expert assistant",
			kindSkill: "Skill bundle",
			kindConnector: "MCP connector",
			statusAll: "All version statuses",
			statusPublished: "Published",
			statusPending: "Pending review",
			statusDisabled: "Unpublished",
			versionLabel: "Version {version}",
			statusChanged: "{id} · {status}",
			compactCount: "{count} public packages",
			synonyms: "Related terms",
			kind: "Capability type",
			name: "npm package name",
			title: "Display name",
			version: "Version (SemVer)",
			desc: "Description",
			prompt: "System prompt",
			skillBody: "SKILL.md instructions",
			url: "MCP server URL (Streamable HTTP)",
			dependencies: "Required bundles (one npm name@version range per line)",
			connectors: "Required MCP connectors (one npm name per line)",
			embeddedSkill: "Bundled skill instructions (optional)",
			dependencyHint: "Install and enable these dependencies in Plugins before using the assistant",
			submitHint: "Teammates can install a submitted version after a reviewer approves it.",
			directPublish: "Approve and publish now",
			bundleFile: "Bundle archive (.tgz)",
			chooseFile: "Choose a .tgz file",
			scanWarning: "Scan warning",
			showNotes: "View release notes",
			hideNotes: "Hide release notes",
			emptyNotes: "No release notes provided",
			wrongNotes: "The server returned notes for a different version"
		};
		const NS = "qianjin4Market";
		const statusKey = {
			published: "statusPublished",
			pending: "statusPending",
			disabled: "statusDisabled"
		};
		const readOnly = {
			can_submit: false,
			can_review: false
		};
		function localizedText(value, fallback) {
			if (!value) return fallback;
			if (typeof value === "string") return value;
			return value[document.documentElement.lang.split("-")[0] || "zh"] ?? value.en ?? value.zh ?? Object.values(value)[0] ?? fallback;
		}
		async function marketRequest(path, options = {}) {
			const url = new URL("api/qianjin4-market/" + path, document.baseURI);
			const response = await fetch(url.href, {
				credentials: "same-origin",
				cache: "no-store",
				...options
			});
			if (response.ok) return await response.json();
			const text = await response.text();
			let detail;
			try {
				detail = JSON.parse(text).detail;
			} catch {
				detail = text;
			}
			if (Array.isArray(detail)) detail = detail.map((item) => [...item.loc ?? [], item.msg].join(" · ")).join("\n");
			throw new Error(typeof detail === "string" && detail ? detail : text || "HTTP " + String(response.status));
		}
		function jsonBody(body, method = "POST") {
			return {
				method,
				headers: { "content-type": "application/json" },
				body: JSON.stringify(body)
			};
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
`;
		function ensureStyles() {
			if (typeof document === "undefined") return;
			if (document.querySelector("style[data-plugin-css=\"@qianjin4/market-client\"]") !== null) return;
			const style = document.createElement("style");
			style.dataset.plugin = "@qianjin4/market-client";
			style.dataset.pluginCss = "@qianjin4/market-client";
			style.textContent = STYLES;
			document.head.appendChild(style);
		}
		function dependencyMap(raw) {
			const specs = raw.split(/\r?\n/u).map((line) => line.trim()).filter(Boolean);
			return Object.fromEntries(specs.map((spec) => {
				const at = spec.lastIndexOf("@");
				return at > 0 ? [spec.slice(0, at).trim(), spec.slice(at + 1).trim()] : [spec, "*"];
			}));
		}
		function SubmissionForm({ t, canReview, busy, run, submitted }) {
			const [kind, setKind] = (0, react.useState)("assistant");
			async function submit(form, upload) {
				await run(async () => {
					const fields = new FormData(form);
					const field = (key) => String(fields.get(key) ?? "").trim();
					const direct = canReview && fields.has("direct");
					let receipt;
					if (upload) {
						const input = form.elements.namedItem("file");
						const file = input.files?.[0];
						if (!file) throw new Error(t("chooseFile"));
						const body = new FormData();
						body.set("file", file);
						body.set("auto_publish", String(direct));
						receipt = await marketRequest("packages/upload", {
							method: "POST",
							body
						});
						input.value = "";
					} else {
						const name = field("name");
						const title = field("title") || name;
						const payload = {
							kind,
							name,
							version: field("version"),
							title: {
								zh: title,
								en: title
							},
							description: field("description") || title,
							auto_publish: direct
						};
						if (kind === "assistant") {
							payload.system_prompt = field("body");
							payload.skill_markdown = field("embedded");
							payload.bundle_dependencies = dependencyMap(field("dependencies"));
							payload.required_connectors = [...new Set(field("connectors").split(/[\s,，]+/u).filter(Boolean))];
						} else if (kind === "skill") payload.skill_markdown = field("body");
						else payload.url = field("url");
						receipt = await marketRequest("packages/declarative", jsonBody(payload));
					}
					const check = form.elements.namedItem("direct");
					if (check) check.checked = false;
					submitted(receipt);
				});
			}
			const directChoice = canReview && /* @__PURE__ */ (0, react_jsx_runtime.jsxs)("label", { children: [
				/* @__PURE__ */ (0, react_jsx_runtime.jsx)("input", {
					type: "checkbox",
					name: "direct"
				}),
				" ",
				t("directPublish")
			] });
			return /* @__PURE__ */ (0, react_jsx_runtime.jsxs)(react_jsx_runtime.Fragment, { children: [
				/* @__PURE__ */ (0, react_jsx_runtime.jsx)("p", {
					className: "q4m-desc",
					children: t("submitHint")
				}),
				/* @__PURE__ */ (0, react_jsx_runtime.jsxs)("form", {
					className: "q4m-form",
					onSubmit: (event) => {
						event.preventDefault();
						submit(event.currentTarget, false);
					},
					children: [
						/* @__PURE__ */ (0, react_jsx_runtime.jsxs)("label", {
							className: "q4m-row",
							children: [t("kind"), /* @__PURE__ */ (0, react_jsx_runtime.jsxs)("select", {
								className: "q4m-select",
								value: kind,
								onChange: (event) => {
									setKind(event.target.value);
								},
								children: [
									/* @__PURE__ */ (0, react_jsx_runtime.jsx)("option", {
										value: "assistant",
										children: t("kindAssistant")
									}),
									/* @__PURE__ */ (0, react_jsx_runtime.jsx)("option", {
										value: "skill",
										children: t("kindSkill")
									}),
									/* @__PURE__ */ (0, react_jsx_runtime.jsx)("option", {
										value: "connector",
										children: t("kindConnector")
									})
								]
							})]
						}),
						/* @__PURE__ */ (0, react_jsx_runtime.jsxs)("label", {
							className: "q4m-row",
							children: [t("name"), /* @__PURE__ */ (0, react_jsx_runtime.jsx)("input", {
								name: "name",
								className: "q4m-input",
								required: true,
								placeholder: "@qianjin4/travel-assistant"
							})]
						}),
						/* @__PURE__ */ (0, react_jsx_runtime.jsxs)("label", {
							className: "q4m-row",
							children: [t("title"), /* @__PURE__ */ (0, react_jsx_runtime.jsx)("input", {
								name: "title",
								className: "q4m-input"
							})]
						}),
						/* @__PURE__ */ (0, react_jsx_runtime.jsxs)("label", {
							className: "q4m-row",
							children: [t("version"), /* @__PURE__ */ (0, react_jsx_runtime.jsx)("input", {
								name: "version",
								className: "q4m-input",
								required: true,
								defaultValue: "1.0.0"
							})]
						}),
						/* @__PURE__ */ (0, react_jsx_runtime.jsxs)("label", {
							className: "q4m-row q4m-row-full",
							children: [t("desc"), /* @__PURE__ */ (0, react_jsx_runtime.jsx)("input", {
								name: "description",
								className: "q4m-input"
							})]
						}),
						/* @__PURE__ */ (0, react_jsx_runtime.jsxs)("label", {
							className: "q4m-row q4m-row-full",
							hidden: kind === "connector",
							children: [t(kind === "skill" ? "skillBody" : "prompt"), /* @__PURE__ */ (0, react_jsx_runtime.jsx)("textarea", {
								name: "body",
								className: "q4m-textarea",
								rows: 5,
								required: kind !== "connector"
							})]
						}),
						/* @__PURE__ */ (0, react_jsx_runtime.jsxs)("label", {
							className: "q4m-row q4m-row-full",
							hidden: kind !== "connector",
							children: [t("url"), /* @__PURE__ */ (0, react_jsx_runtime.jsx)("input", {
								name: "url",
								className: "q4m-input",
								required: kind === "connector",
								placeholder: "https://mcp.example.com/mcp"
							})]
						}),
						/* @__PURE__ */ (0, react_jsx_runtime.jsxs)("label", {
							className: "q4m-row",
							hidden: kind !== "assistant",
							children: [t("dependencies"), /* @__PURE__ */ (0, react_jsx_runtime.jsx)("textarea", {
								name: "dependencies",
								className: "q4m-textarea",
								rows: 2,
								placeholder: "@qianjin4/travel-policy@^1.0.0"
							})]
						}),
						/* @__PURE__ */ (0, react_jsx_runtime.jsxs)("label", {
							className: "q4m-row",
							hidden: kind !== "assistant",
							children: [t("connectors"), /* @__PURE__ */ (0, react_jsx_runtime.jsx)("textarea", {
								name: "connectors",
								className: "q4m-textarea",
								rows: 2,
								placeholder: "@qianjin4/travel-mcp"
							})]
						}),
						/* @__PURE__ */ (0, react_jsx_runtime.jsxs)("label", {
							className: "q4m-row q4m-row-full",
							hidden: kind !== "assistant",
							children: [t("embeddedSkill"), /* @__PURE__ */ (0, react_jsx_runtime.jsx)("textarea", {
								name: "embedded",
								className: "q4m-textarea",
								rows: 2
							})]
						}),
						/* @__PURE__ */ (0, react_jsx_runtime.jsxs)("div", {
							className: "q4m-bar q4m-row-full",
							children: [/* @__PURE__ */ (0, react_jsx_runtime.jsx)("button", {
								type: "submit",
								className: "q4m-btn",
								"data-primary": "true",
								disabled: busy,
								children: t("publishBtn")
							}), directChoice]
						})
					]
				}),
				/* @__PURE__ */ (0, react_jsx_runtime.jsxs)("form", {
					className: "q4m-form",
					onSubmit: (event) => {
						event.preventDefault();
						submit(event.currentTarget, true);
					},
					children: [/* @__PURE__ */ (0, react_jsx_runtime.jsxs)("label", {
						className: "q4m-row q4m-row-full",
						children: [t("bundleFile"), /* @__PURE__ */ (0, react_jsx_runtime.jsx)("input", {
							type: "file",
							name: "file",
							accept: ".tgz,.tar.gz,application/gzip"
						})]
					}), /* @__PURE__ */ (0, react_jsx_runtime.jsxs)("div", {
						className: "q4m-bar q4m-row-full",
						children: [/* @__PURE__ */ (0, react_jsx_runtime.jsx)("button", {
							type: "submit",
							className: "q4m-btn",
							disabled: busy,
							children: t("uploadBtn")
						}), directChoice]
					})]
				})
			] });
		}
		function ReleaseNotes({ name, version, t }) {
			const [open, setOpen] = (0, react.useState)(false);
			const [notes, setNotes] = (0, react.useState)("");
			(0, react.useEffect)(() => {
				if (!open) return;
				const controller = new AbortController();
				const read = async () => {
					const data = await marketRequest("package?" + new URLSearchParams({
						name,
						version
					}), { signal: controller.signal });
					if (data.detail_version !== version) throw new Error(t("wrongNotes"));
					if (!controller.signal.aborted) setNotes(data.readme_markdown || t("emptyNotes"));
				};
				read().catch((error) => {
					if (!controller.signal.aborted) setNotes(error.message);
				});
				return () => {
					controller.abort();
				};
			}, [
				open,
				name,
				version,
				t
			]);
			return /* @__PURE__ */ (0, react_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, react_jsx_runtime.jsx)("button", {
				type: "button",
				className: "q4m-btn",
				"aria-expanded": open,
				onClick: () => {
					setNotes("");
					setOpen((value) => !value);
				},
				children: t(open ? "hideNotes" : "showNotes")
			}), open && /* @__PURE__ */ (0, react_jsx_runtime.jsx)("pre", {
				className: "q4m-readme",
				"aria-live": "polite",
				children: notes || t("loading")
			})] });
		}
		function PackageCard({ pkg, statusFilter, canReview, busy, t, install, review, remove, findDependency }) {
			const title = localizedText(pkg.title, pkg.name);
			const description = localizedText(pkg.description, "");
			const releases = pkg.versions.map((v) => ({
				...v,
				status: v.status ?? pkg.status
			})).filter((v) => (canReview || v.status === "published") && (!statusFilter || statusFilter === v.status));
			if (!releases.length) return null;
			return /* @__PURE__ */ (0, react_jsx_runtime.jsxs)("div", {
				className: "q4m-card",
				children: [
					/* @__PURE__ */ (0, react_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, react_jsx_runtime.jsx)("h4", {
						className: "q4m-title",
						children: title
					}), /* @__PURE__ */ (0, react_jsx_runtime.jsx)("div", {
						className: "q4m-sub",
						children: pkg.name
					})] }),
					/* @__PURE__ */ (0, react_jsx_runtime.jsx)("p", {
						className: "q4m-desc",
						children: description
					}),
					/* @__PURE__ */ (0, react_jsx_runtime.jsxs)("div", {
						className: "q4m-tags",
						children: [/* @__PURE__ */ (0, react_jsx_runtime.jsx)("span", {
							className: "q4m-tag",
							children: pkg.category
						}), pkg.capabilities.map((cap) => /* @__PURE__ */ (0, react_jsx_runtime.jsx)("span", {
							className: "q4m-tag",
							children: cap
						}, cap))]
					}),
					releases.map((v) => {
						const approved = v.status === "published";
						const versionTitle = localizedText(v.title, title);
						const versionDesc = localizedText(v.description, description);
						const deps = new Map(Object.entries(v.bundle_dependencies ?? {}));
						for (const name of v.required_connectors ?? []) if (!deps.has(name)) deps.set(name, "*");
						return /* @__PURE__ */ (0, react_jsx_runtime.jsxs)("div", {
							className: "q4m-release",
							role: "group",
							"aria-label": t("versionLabel", { version: v.version }),
							children: [
								/* @__PURE__ */ (0, react_jsx_runtime.jsxs)("div", {
									className: "q4m-bar",
									children: [/* @__PURE__ */ (0, react_jsx_runtime.jsx)("strong", { children: v.version }), /* @__PURE__ */ (0, react_jsx_runtime.jsx)("span", {
										className: "q4m-tag",
										children: t(statusKey[v.status])
									})]
								}),
								versionTitle !== title && /* @__PURE__ */ (0, react_jsx_runtime.jsx)("strong", { children: versionTitle }),
								versionDesc !== description && /* @__PURE__ */ (0, react_jsx_runtime.jsx)("p", {
									className: "q4m-desc",
									children: versionDesc
								}),
								canReview && /* @__PURE__ */ (0, react_jsx_runtime.jsxs)("div", {
									className: "q4m-tags",
									children: [v.scan?.capabilities?.map((cap) => /* @__PURE__ */ (0, react_jsx_runtime.jsx)("span", {
										className: "q4m-tag",
										children: cap
									}, cap)), v.scan?.warnings?.map((warning) => /* @__PURE__ */ (0, react_jsx_runtime.jsxs)("span", {
										className: "q4m-tag",
										children: [
											t("scanWarning"),
											" · ",
											warning
										]
									}, warning))]
								}),
								deps.size > 0 && /* @__PURE__ */ (0, react_jsx_runtime.jsxs)("div", {
									className: "q4m-deps",
									children: [t("dependencyHint"), /* @__PURE__ */ (0, react_jsx_runtime.jsx)("div", {
										className: "q4m-tags",
										children: [...deps].map(([name, range]) => /* @__PURE__ */ (0, react_jsx_runtime.jsxs)("button", {
											type: "button",
											className: "q4m-btn",
											onClick: () => {
												findDependency(name);
											},
											children: [
												name,
												"@",
												range
											]
										}, name))
									})]
								}),
								canReview && /* @__PURE__ */ (0, react_jsx_runtime.jsx)(ReleaseNotes, {
									name: pkg.name,
									version: v.version,
									t
								}),
								/* @__PURE__ */ (0, react_jsx_runtime.jsxs)("div", {
									className: "q4m-actions",
									children: [
										approved && install && pkg.install && (!pkg.pinned_version || pkg.pinned_version === v.version) && /* @__PURE__ */ (0, react_jsx_runtime.jsx)("button", {
											type: "button",
											className: "q4m-btn",
											"data-primary": "true",
											onClick: () => {
												install({
													title: versionTitle,
													version: v.version,
													spec: pkg.name + "@" + v.version,
													registry: pkg.install.registry
												});
											},
											children: t("installBtn")
										}),
										canReview && !approved && /* @__PURE__ */ (0, react_jsx_runtime.jsx)("button", {
											type: "button",
											className: "q4m-btn",
											"data-primary": "true",
											disabled: busy,
											onClick: () => {
												review(pkg.name, v.version, "published");
											},
											children: t(v.status === "disabled" ? "restoreBtn" : "approveBtn")
										}),
										canReview && v.status !== "disabled" && /* @__PURE__ */ (0, react_jsx_runtime.jsx)("button", {
											type: "button",
											className: "q4m-btn",
											disabled: busy,
											onClick: () => {
												review(pkg.name, v.version, "disabled");
											},
											children: t(approved ? "disableBtn" : "rejectBtn")
										})
									]
								})
							]
						}, v.version);
					}),
					canReview && /* @__PURE__ */ (0, react_jsx_runtime.jsx)("div", {
						className: "q4m-actions",
						children: /* @__PURE__ */ (0, react_jsx_runtime.jsx)("button", {
							type: "button",
							className: "q4m-btn",
							disabled: busy,
							onClick: () => {
								remove(pkg.name);
							},
							children: t("deleteBtn")
						})
					})
				]
			});
		}
		/** Render the enterprise market in the Plugins tab with the active Host profile's permissions. */
		function EnterpriseMarketTab({ install, t }) {
			const [subTab, setSubTab] = (0, react.useState)("private");
			const [access, setAccess] = (0, react.useState)(null);
			const [notice, setNotice] = (0, react.useState)("");
			const [busy, setBusy] = (0, react.useState)(false);
			const [revision, setRevision] = (0, react.useState)(0);
			const [privQuery, setPrivQuery] = (0, react.useState)("");
			const [privStatus, setPrivStatus] = (0, react.useState)("");
			const [privList, setPrivList] = (0, react.useState)([]);
			const [pubQuery, setPubQuery] = (0, react.useState)("");
			const [publicResults, setPublicResults] = (0, react.useState)({
				entries: [],
				total: 0
			});
			const [loading, setLoading] = (0, react.useState)(true);
			const canReview = access?.can_review === true;
			const canSubmit = access?.can_submit === true;
			const accessReady = access !== null;
			(0, react.useEffect)(() => {
				ensureStyles();
			}, []);
			(0, react.useEffect)(() => {
				const controller = new AbortController();
				marketRequest("access", { signal: controller.signal }).then((value) => {
					if (!controller.signal.aborted) setAccess({
						can_submit: value.can_submit === true,
						can_review: value.can_review === true
					});
				}, (error) => {
					if (!controller.signal.aborted) {
						setAccess(readOnly);
						setNotice(error.message);
					}
				});
				return () => {
					controller.abort();
				};
			}, [revision]);
			(0, react.useEffect)(() => {
				if (subTab === "publish" && access && !canSubmit) setSubTab("private");
			}, [
				subTab,
				access,
				canSubmit
			]);
			(0, react.useEffect)(() => {
				if (!accessReady || subTab === "publish") return;
				const controller = new AbortController();
				const { signal } = controller;
				const load = async () => {
					setLoading(true);
					if (subTab === "private") {
						const params = new URLSearchParams();
						if (privQuery.trim()) params.set("q", privQuery.trim());
						if (canReview && privStatus) params.set("status", privStatus);
						const data = await marketRequest("packages?" + params, { signal });
						if (!signal.aborted) setPrivList(data.entries);
					} else {
						const data = await marketRequest("public/search?" + new URLSearchParams({
							q: pubQuery.trim(),
							limit: "24"
						}), { signal });
						if (!signal.aborted) setPublicResults(data);
					}
				};
				load().catch((error) => {
					if (!signal.aborted) setNotice(error.message);
				}).finally(() => {
					if (!signal.aborted) setLoading(false);
				});
				return () => {
					controller.abort();
				};
			}, [
				accessReady,
				canReview,
				subTab,
				privQuery,
				privStatus,
				pubQuery,
				revision
			]);
			const refresh = () => setRevision((value) => value + 1);
			const run = async (action) => {
				setBusy(true);
				setNotice("");
				try {
					await action();
					return true;
				} catch (error) {
					setNotice(error instanceof Error ? error.message : String(error));
					return false;
				} finally {
					setBusy(false);
				}
			};
			function submitted(receipt) {
				const id = receipt.package.name + "@" + receipt.version.version;
				setNotice(t(receipt.version.status === "published" ? "publishedReceipt" : "pendingReceipt", { id }));
				setSubTab("private");
				refresh();
			}
			function review(name, version, status) {
				run(async () => {
					await marketRequest("package?" + new URLSearchParams({
						name,
						version
					}), jsonBody({ status }, "PATCH"));
					setNotice(t("statusChanged", {
						id: name + "@" + version,
						status: t(statusKey[status])
					}));
					refresh();
				});
			}
			function remove(name) {
				if (!window.confirm(t("confirmDelete", { name }))) return;
				run(async () => {
					await marketRequest("package?" + new URLSearchParams({ name }), { method: "DELETE" });
					setNotice(t("deleted", { name }));
					refresh();
				});
			}
			function mirror(pkg) {
				run(async () => {
					const result = await marketRequest("public/mirror", jsonBody({
						name: pkg.name,
						version: pkg.latest_version,
						category: pkg.category
					}));
					setNotice(t("mirrored", { id: result.package.name + "@" + result.version.version }));
				});
			}
			function syncPublic() {
				run(async () => {
					const data = await marketRequest("public/sync", { method: "POST" });
					if (data.last_error) throw new Error(data.last_error);
					setNotice(t("synced", { count: data.plugin_count }));
					refresh();
				});
			}
			return /* @__PURE__ */ (0, react_jsx_runtime.jsxs)("div", {
				className: "q4m-root",
				"data-testid": "qianjin4-enterprise-market",
				children: [
					/* @__PURE__ */ (0, react_jsx_runtime.jsx)("div", {
						className: "q4m-nav",
						children: /* @__PURE__ */ (0, react_jsx_runtime.jsxs)("div", {
							className: "q4m-pills",
							children: [
								/* @__PURE__ */ (0, react_jsx_runtime.jsx)("button", {
									type: "button",
									className: "q4m-pill",
									"data-active": subTab === "private",
									onClick: () => {
										setSubTab("private");
									},
									children: t("subPrivate")
								}),
								canSubmit && /* @__PURE__ */ (0, react_jsx_runtime.jsx)("button", {
									type: "button",
									className: "q4m-pill",
									"data-active": subTab === "publish",
									onClick: () => {
										setSubTab("publish");
									},
									children: t("subPublish")
								}),
								/* @__PURE__ */ (0, react_jsx_runtime.jsx)("button", {
									type: "button",
									className: "q4m-pill",
									"data-active": subTab === "public",
									onClick: () => {
										setSubTab("public");
									},
									children: t("subPublic")
								})
							]
						})
					}),
					notice && /* @__PURE__ */ (0, react_jsx_runtime.jsx)("div", {
						className: "q4m-notice",
						role: "status",
						children: notice
					}),
					subTab === "private" && /* @__PURE__ */ (0, react_jsx_runtime.jsxs)(react_jsx_runtime.Fragment, { children: [/* @__PURE__ */ (0, react_jsx_runtime.jsxs)("div", {
						className: "q4m-bar",
						children: [
							/* @__PURE__ */ (0, react_jsx_runtime.jsx)("input", {
								className: "q4m-input q4m-search",
								value: privQuery,
								placeholder: t("searchPrivatePlaceholder"),
								"aria-label": t("searchPrivatePlaceholder"),
								onChange: (event) => {
									setPrivQuery(event.target.value);
								}
							}),
							canReview && /* @__PURE__ */ (0, react_jsx_runtime.jsxs)("select", {
								className: "q4m-select",
								"aria-label": t("statusAll"),
								value: privStatus,
								onChange: (event) => {
									setPrivStatus(event.target.value);
								},
								children: [
									/* @__PURE__ */ (0, react_jsx_runtime.jsx)("option", {
										value: "",
										children: t("statusAll")
									}),
									/* @__PURE__ */ (0, react_jsx_runtime.jsx)("option", {
										value: "published",
										children: t("statusPublished")
									}),
									/* @__PURE__ */ (0, react_jsx_runtime.jsx)("option", {
										value: "pending",
										children: t("statusPending")
									}),
									/* @__PURE__ */ (0, react_jsx_runtime.jsx)("option", {
										value: "disabled",
										children: t("statusDisabled")
									})
								]
							}),
							/* @__PURE__ */ (0, react_jsx_runtime.jsx)("button", {
								type: "button",
								className: "q4m-btn",
								onClick: refresh,
								children: t("refresh")
							})
						]
					}), loading ? /* @__PURE__ */ (0, react_jsx_runtime.jsx)("div", { children: t("loading") }) : privList.length === 0 ? /* @__PURE__ */ (0, react_jsx_runtime.jsx)("div", { children: t("emptyPrivate") }) : /* @__PURE__ */ (0, react_jsx_runtime.jsx)("div", {
						className: "q4m-grid",
						children: privList.map((pkg) => /* @__PURE__ */ (0, react_jsx_runtime.jsx)(PackageCard, {
							pkg,
							t,
							busy,
							canReview,
							install,
							review,
							remove,
							statusFilter: canReview ? privStatus : "",
							findDependency: (name) => {
								setPrivStatus("");
								setPrivQuery(name);
								setPubQuery(name);
							}
						}, pkg.name))
					})] }),
					canSubmit && /* @__PURE__ */ (0, react_jsx_runtime.jsx)("section", {
						className: "q4m-submission",
						hidden: subTab !== "publish",
						children: /* @__PURE__ */ (0, react_jsx_runtime.jsx)(SubmissionForm, {
							t,
							canReview,
							busy,
							run,
							submitted
						})
					}),
					subTab === "public" && /* @__PURE__ */ (0, react_jsx_runtime.jsxs)(react_jsx_runtime.Fragment, { children: [
						/* @__PURE__ */ (0, react_jsx_runtime.jsxs)("div", {
							className: "q4m-bar",
							children: [
								/* @__PURE__ */ (0, react_jsx_runtime.jsx)("input", {
									className: "q4m-input q4m-search",
									value: pubQuery,
									placeholder: t("searchPublicPlaceholder"),
									"aria-label": t("searchPublicPlaceholder"),
									onChange: (event) => {
										setPubQuery(event.target.value);
									}
								}),
								/* @__PURE__ */ (0, react_jsx_runtime.jsx)("button", {
									type: "button",
									className: "q4m-btn",
									"data-primary": "true",
									onClick: refresh,
									children: t("searchBtn")
								}),
								canReview && /* @__PURE__ */ (0, react_jsx_runtime.jsx)("button", {
									type: "button",
									className: "q4m-btn",
									disabled: busy,
									onClick: syncPublic,
									children: t("syncCatalog")
								})
							]
						}),
						/* @__PURE__ */ (0, react_jsx_runtime.jsxs)("div", {
							className: "q4m-sub",
							children: [t("compactCount", { count: publicResults.total }), !!publicResults.expanded_synonyms?.length && " · " + t("synonyms") + " " + publicResults.expanded_synonyms.slice(0, 5).join(", ")]
						}),
						loading ? /* @__PURE__ */ (0, react_jsx_runtime.jsx)("div", { children: t("loading") }) : publicResults.entries.length === 0 ? /* @__PURE__ */ (0, react_jsx_runtime.jsx)("div", { children: t("emptyPublic") }) : /* @__PURE__ */ (0, react_jsx_runtime.jsx)("div", {
							className: "q4m-grid",
							children: publicResults.entries.map((pkg) => {
								const title = localizedText(pkg.title, pkg.name);
								return /* @__PURE__ */ (0, react_jsx_runtime.jsxs)("div", {
									className: "q4m-card",
									children: [
										/* @__PURE__ */ (0, react_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, react_jsx_runtime.jsx)("h4", {
											className: "q4m-title",
											children: title
										}), /* @__PURE__ */ (0, react_jsx_runtime.jsxs)("div", {
											className: "q4m-sub",
											children: [
												pkg.name,
												" ",
												pkg.latest_version
											]
										})] }),
										/* @__PURE__ */ (0, react_jsx_runtime.jsx)("p", {
											className: "q4m-desc",
											children: localizedText(pkg.description, "")
										}),
										/* @__PURE__ */ (0, react_jsx_runtime.jsxs)("div", {
											className: "q4m-tags",
											children: [/* @__PURE__ */ (0, react_jsx_runtime.jsx)("span", {
												className: "q4m-tag",
												children: pkg.source
											}), pkg.category && /* @__PURE__ */ (0, react_jsx_runtime.jsx)("span", {
												className: "q4m-tag",
												children: pkg.category
											})]
										}),
										/* @__PURE__ */ (0, react_jsx_runtime.jsxs)("div", {
											className: "q4m-actions",
											children: [install && /* @__PURE__ */ (0, react_jsx_runtime.jsx)("button", {
												type: "button",
												className: "q4m-btn",
												"data-primary": "true",
												onClick: () => {
													install({
														spec: pkg.latest_version ? pkg.name + "@" + pkg.latest_version : pkg.name,
														title,
														version: pkg.latest_version ?? "latest"
													});
												},
												children: t("installBtn")
											}), canReview && /* @__PURE__ */ (0, react_jsx_runtime.jsx)("button", {
												type: "button",
												className: "q4m-btn",
												disabled: busy,
												onClick: () => {
													mirror(pkg);
												},
												children: t("mirrorBtn")
											})]
										})
									]
								}, pkg.name);
							})
						})
					] })
				]
			});
		}
		const inject = ["slots", "locale"];
		function apply(ctx) {
			ctx.effect(() => ctx.locale.register(NS, {
				zh,
				en
			}), "qianjin4-market-client: dictionaries");
			const t = ctx.locale.bind(NS);
			ctx.slots.inject("plugins.tab", () => ctx.slots.register({
				name: "plugins.tab",
				id: "qianjin4-enterprise-market",
				label: () => t("tabTitle"),
				locale: NS
			}, EnterpriseMarketTab));
		}
		//#endregion
		exports.EnterpriseMarketTab = EnterpriseMarketTab;
		exports.apply = apply;
		exports.inject = inject;
		return module.exports;
	}
});
