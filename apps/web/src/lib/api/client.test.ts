// @vitest-environment node
import { afterEach, describe, expect, it, vi } from "vitest";

import { apiBaseUrl, createApiClient } from "./client";

afterEach(() => {
  vi.unstubAllEnvs();
});

describe("apiBaseUrl", () => {
  it("prefers API_URL on the server", () => {
    vi.stubEnv("API_URL", "http://api:8000");
    vi.stubEnv("NEXT_PUBLIC_API_URL", "http://localhost:9000");
    expect(apiBaseUrl()).toBe("http://api:8000");
  });

  it("falls back to localhost", () => {
    vi.stubEnv("API_URL", undefined);
    vi.stubEnv("NEXT_PUBLIC_API_URL", undefined);
    expect(apiBaseUrl()).toBe("http://localhost:8000");
  });
});

describe("createApiClient", () => {
  it("calls the health route and returns typed data", async () => {
    const fetchMock = vi.fn<(request: Request) => Promise<Response>>(async () =>
      Response.json({ status: "ok", version: "0.1.0" }),
    );
    const client = createApiClient({
      baseUrl: "http://test",
      fetch: fetchMock,
    });

    const { data, error } = await client.GET("/health");

    expect(error).toBeUndefined();
    expect(data?.status).toBe("ok");
    expect(data?.version).toBe("0.1.0");
    expect(fetchMock.mock.calls[0]?.[0].url).toBe("http://test/health");
  });
});
