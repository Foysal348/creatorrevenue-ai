import { NextRequest, NextResponse } from "next/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 60;

const HOP_BY_HOP_HEADERS = new Set([
  "connection",
  "keep-alive",
  "proxy-authenticate",
  "proxy-authorization",
  "te",
  "trailer",
  "transfer-encoding",
  "upgrade",
  "host",
  "content-length",
  "accept-encoding",
  "content-encoding",
]);

const ALLOWED_PATH_PREFIXES = [
  "health",
  "v1/demo/state",
  "v1/demo/reset",
  "v1/demo/failure-case",
  "v1/cycles/run",
  "v1/jobs/",
  "v1/proposals/",
  "v1/actions/",
  "v1/benchmarks",
];

function isAllowedPath(joinedPath: string): boolean {
  if (!joinedPath || joinedPath.includes("..")) {
    return false;
  }
  return ALLOWED_PATH_PREFIXES.some(
    (prefix) => joinedPath === prefix || joinedPath.startsWith(prefix)
  );
}

function getBackendBaseUrl(): string {
  const url = process.env.BACKEND_URL || "http://127.0.0.1:8000";
  return url.replace(/\/+$/, "");
}

function checkSameOriginForMutation(request: NextRequest): boolean {
  const method = request.method.toUpperCase();
  if (method === "GET" || method === "HEAD") {
    return true;
  }
  const origin = request.headers.get("origin");
  if (!origin) {
    // Non-browser API clients (curl, server-side probes) omit Origin
    return true;
  }
  try {
    const originHost = new URL(origin).host.toLowerCase();
    const requestHost = (
      request.headers.get("x-forwarded-host") ||
      request.headers.get("host") ||
      request.nextUrl.host
    ).toLowerCase();
    return originHost === requestHost;
  } catch {
    return false;
  }
}

async function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function forwardRequest(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
): Promise<NextResponse> {
  const { path } = await context.params;
  const joinedPath = path.join("/");

  if (!isAllowedPath(joinedPath)) {
    return NextResponse.json(
      { detail: "Unknown API route.", retryable: false },
      { status: 404, headers: { "Cache-Control": "no-store" } }
    );
  }

  if (!checkSameOriginForMutation(request)) {
    return NextResponse.json(
      { detail: "Cross-origin mutating request rejected.", retryable: false },
      { status: 403, headers: { "Cache-Control": "no-store" } }
    );
  }

  const targetPath = joinedPath === "health" ? "health" : `api/${joinedPath}`;
  const search = request.nextUrl.search || "";
  const targetUrl = `${getBackendBaseUrl()}/${targetPath}${search}`;

  const forwardHeaders = new Headers();
  request.headers.forEach((value, key) => {
    if (!HOP_BY_HOP_HEADERS.has(key.toLowerCase())) {
      forwardHeaders.set(key, value);
    }
  });

  // Server-side gateway secret injection (never exposed to browser)
  const gatewaySecret = process.env.GATEWAY_SECRET;
  if (gatewaySecret) {
    forwardHeaders.set("x-gateway-secret", gatewaySecret);
  }
  // Request uncompressed upstream payload so Node fetch() arrayBuffer never mismatches Content-Encoding
  forwardHeaders.set("accept-encoding", "identity");

  const method = request.method.toUpperCase();
  const hasBody = method !== "GET" && method !== "HEAD";
  const bodyBuffer = hasBody ? await request.arrayBuffer() : undefined;

  // Retry idempotent GET requests to handle Hugging Face Spaces / Neon cold wake-up
  const maxAttempts = method === "GET" ? 3 : 1;
  let lastError: unknown = null;

  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 30_000);

    try {
      const upstream = await fetch(targetUrl, {
        method,
        headers: forwardHeaders,
        body: bodyBuffer && bodyBuffer.byteLength > 0 ? bodyBuffer : undefined,
        signal: controller.signal,
        cache: "no-store",
      });
      clearTimeout(timeoutId);

      const isTransientStatus =
        upstream.status === 502 || upstream.status === 503 || upstream.status === 504;
      if (isTransientStatus && attempt < maxAttempts) {
        await sleep(750 * attempt);
        continue;
      }

      const responseHeaders = new Headers();
      upstream.headers.forEach((value, key) => {
        if (!HOP_BY_HOP_HEADERS.has(key.toLowerCase())) {
          responseHeaders.set(key, value);
        }
      });
      responseHeaders.set("Cache-Control", "no-store");

      const payload = await upstream.arrayBuffer();
      return new NextResponse(payload, {
        status: upstream.status,
        headers: responseHeaders,
      });
    } catch (err) {
      clearTimeout(timeoutId);
      lastError = err;
      if (attempt < maxAttempts) {
        await sleep(750 * attempt);
        continue;
      }
    }
  }

  const detail =
    lastError instanceof Error ? lastError.message : "Upstream backend unreachable";
  return NextResponse.json(
    {
      retryable: true,
      message: "Backend is waking up from cold start or temporarily unreachable. Please retry.",
      detail,
    },
    { status: 503, headers: { "Cache-Control": "no-store" } }
  );
}

export async function GET(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  return forwardRequest(request, context);
}

export async function POST(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  return forwardRequest(request, context);
}

export async function PUT(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  return forwardRequest(request, context);
}

export async function PATCH(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  return forwardRequest(request, context);
}

export async function DELETE(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  return forwardRequest(request, context);
}
