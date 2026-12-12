import { vi } from "vitest";

export type Call = { method: string; path: string; body: unknown };
type Handler = (body: unknown, url: URL) => Response | Promise<Response>;

// Routes fetch by "METHOD /path" and records each call.
export function mockApi(routes: Record<string, Handler>) {
  const calls: Call[] = [];
  const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
    const request = input instanceof Request ? input : new Request(input);
    const url = new URL(request.url);
    const text = await request.text();
    const body: unknown = text ? JSON.parse(text) : undefined;
    const key = `${request.method} ${url.pathname}`;
    calls.push({ method: request.method, path: url.pathname, body });
    const handler = routes[key];
    if (!handler)
      return Response.json({ detail: `No mock: ${key}` }, { status: 500 });
    return handler(body, url);
  });
  vi.stubGlobal("fetch", fetchMock);
  return { calls, fetchMock };
}

export function validationError(field: string, msg: string) {
  return Response.json(
    {
      detail: [{ type: "value_error", loc: ["body", field], msg, input: null }],
    },
    { status: 422 },
  );
}
