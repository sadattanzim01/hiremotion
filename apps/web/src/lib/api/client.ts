import createClient, { type ClientOptions } from "openapi-fetch";

import type { paths } from "./schema";

const DEFAULT_API_URL = "http://localhost:8000";

// The server reaches the API over the Docker network (API_URL, read at runtime).
// The browser uses NEXT_PUBLIC_API_URL, which Next.js inlines at build time.
export function apiBaseUrl(): string {
  if (typeof window === "undefined") {
    return (
      process.env.API_URL ?? process.env.NEXT_PUBLIC_API_URL ?? DEFAULT_API_URL
    );
  }
  return process.env.NEXT_PUBLIC_API_URL ?? DEFAULT_API_URL;
}

export function createApiClient(options: ClientOptions = {}) {
  return createClient<paths>({
    baseUrl: apiBaseUrl(),
    // Looked up per request, so tests can stub the global fetch.
    fetch: (request) => globalThis.fetch(request),
    ...options,
  });
}

export const api = createApiClient();

export type { components, operations, paths } from "./schema";
