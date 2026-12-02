//#region src/index.ts
const name = "qianjin4-market-client";
const ROUTE_PREFIX = "/api/qianjin4-market";
function normalizeBaseUrl(raw) {
	const fallback = process.env.QIANJIN4_CONTROL_PLANE_URL || "http://127.0.0.1:4310";
	const chosen = (raw && raw.trim() !== "" ? raw.trim() : fallback).replace(/\/+$/u, "");
	return new URL(chosen).href.replace(/\/+$/u, "");
}
async function forwardControlPlaneRequest(baseUrl, credential, upstreamPathAndQuery, init, fetchImpl = fetch) {
	const headers = new Headers({ accept: "application/json" });
	if (init.contentType) headers.set("content-type", init.contentType);
	if (credential?.trim()) headers.set("authorization", `Bearer ${credential.trim()}`);
	try {
		const upstream = await fetchImpl(`${baseUrl}${upstreamPathAndQuery}`, {
			method: init.method,
			headers,
			...init.body !== void 0 && init.body !== null ? { body: init.body } : {},
			...init.signal !== void 0 ? { signal: init.signal } : {}
		});
		const payload = await upstream.arrayBuffer();
		return new Response(upstream.status === 204 || upstream.status === 304 ? null : payload, {
			status: upstream.status,
			headers: {
				"content-type": upstream.headers.get("content-type") ?? "application/json; charset=utf-8",
				"cache-control": "no-store"
			}
		});
	} catch (error) {
		const message = error instanceof Error ? error.message : String(error);
		return new Response(JSON.stringify({ detail: `Control plane unreachable (${baseUrl}): ${message}` }), {
			status: 502,
			headers: {
				"content-type": "application/json; charset=utf-8",
				"cache-control": "no-store"
			}
		});
	}
}
function apply(ctx, config = {}) {
	const lifetime = new AbortController();
	const baseUrl = normalizeBaseUrl(config.controlPlaneUrl);
	const adminToken = config.adminToken?.trim() || void 0;
	const profileToken = adminToken ?? config.submitToken?.trim();
	ctx.effect(() => () => {
		lifetime.abort();
	});
	ctx.inject(["connection"], (scope) => {
		const registerRoute = (subpath, methods, handler) => {
			const fullPath = `${ROUTE_PREFIX}${subpath}`;
			scope.effect(() => scope.connection.fetch.register({
				path: fullPath,
				methods,
				requestBody: "buffered",
				fetch: (request) => handler(request, new URL(request.url))
			}), `qianjin4-market-client: ${fullPath}`);
		};
		const reviewRequired = () => Response.json({ detail: "This action requires a reviewer profile." }, { status: 403 });
		registerRoute("/access", ["GET"], async () => {
			const response = await forwardControlPlaneRequest(baseUrl, profileToken, "/api/v1/market/access", {
				method: "GET",
				signal: lifetime.signal
			});
			if (!response.ok) return response;
			const access = await response.json();
			return Response.json({
				can_submit: access.can_submit === true,
				can_review: adminToken !== void 0 && access.can_review === true
			}, { headers: { "cache-control": "no-store" } });
		});
		registerRoute("/summary", ["GET"], async () => await forwardControlPlaneRequest(baseUrl, adminToken, "/api/v1/market/summary", {
			method: "GET",
			signal: lifetime.signal
		}));
		registerRoute("/packages", ["GET"], async (_req, url) => await forwardControlPlaneRequest(baseUrl, adminToken, `/api/v1/market/packages${url.search}`, {
			method: "GET",
			signal: lifetime.signal
		}));
		registerRoute("/packages/declarative", ["POST"], async (req) => await forwardControlPlaneRequest(baseUrl, profileToken, "/api/v1/market/packages/declarative", {
			method: "POST",
			body: await req.text(),
			contentType: "application/json",
			signal: lifetime.signal
		}));
		registerRoute("/packages/upload", ["POST"], async (req) => await forwardControlPlaneRequest(baseUrl, profileToken, "/api/v1/market/packages/upload", {
			method: "POST",
			body: await req.arrayBuffer(),
			contentType: req.headers.get("content-type"),
			signal: lifetime.signal
		}));
		registerRoute("/package", [
			"GET",
			"PATCH",
			"DELETE"
		], async (req, url) => {
			if (req.method !== "GET" && !adminToken) return reviewRequired();
			const pkgName = url.searchParams.get("name")?.trim() ?? "";
			if (pkgName === "") return new Response(JSON.stringify({ detail: "Missing package name parameter" }), {
				status: 400,
				headers: { "content-type": "application/json; charset=utf-8" }
			});
			const version = url.searchParams.get("version")?.trim();
			const query = version ? `?version=${encodeURIComponent(version)}` : "";
			const target = `/api/v1/market/package/${encodeURIComponent(pkgName)}${query}`;
			const hasBody = req.method === "PATCH";
			return await forwardControlPlaneRequest(baseUrl, adminToken, target, {
				method: req.method,
				...hasBody ? {
					body: await req.text(),
					contentType: "application/json"
				} : {},
				signal: lifetime.signal
			});
		});
		registerRoute("/public/search", ["GET"], async (_req, url) => await forwardControlPlaneRequest(baseUrl, void 0, `/api/v1/market/public/search${url.search}`, {
			method: "GET",
			signal: lifetime.signal
		}));
		registerRoute("/public/sync", ["POST"], async () => {
			if (!adminToken) return reviewRequired();
			return await forwardControlPlaneRequest(baseUrl, adminToken, "/api/v1/market/public/sync", {
				method: "POST",
				signal: lifetime.signal
			});
		});
		registerRoute("/public/mirror", ["POST"], async (req) => {
			if (!adminToken) return reviewRequired();
			return await forwardControlPlaneRequest(baseUrl, adminToken, "/api/v1/market/public/mirror", {
				method: "POST",
				body: await req.text(),
				contentType: "application/json",
				signal: lifetime.signal
			});
		});
	});
}
//#endregion
export { apply, forwardControlPlaneRequest, name, normalizeBaseUrl };
