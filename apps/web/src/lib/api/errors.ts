import type { components } from "./schema";

type ValidationError = components["schemas"]["ValidationError"];

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly body: unknown,
  ) {
    super(describe(status, body));
    this.name = "ApiError";
  }

  get isValidation(): boolean {
    return this.status === 422;
  }

  // Body field name → message, from FastAPI's 422 detail list.
  get fieldErrors(): Record<string, string> {
    const errors: Record<string, string> = {};
    for (const item of validationItems(this.body)) {
      const [where, field] = item.loc;
      if (where === "body" && typeof field === "string" && !errors[field]) {
        errors[field] = item.msg;
      }
    }
    return errors;
  }
}

function validationItems(body: unknown): ValidationError[] {
  if (typeof body !== "object" || body === null || !("detail" in body)) {
    return [];
  }
  return Array.isArray(body.detail) ? (body.detail as ValidationError[]) : [];
}

function describe(status: number, body: unknown): string {
  if (typeof body === "object" && body !== null && "detail" in body) {
    if (typeof body.detail === "string") return body.detail;
    const first = validationItems(body)[0];
    if (first) return first.msg;
  }
  return `Request failed (${status})`;
}

type FetchResult<T> = { data?: T; error?: unknown; response: Response };

// openapi-fetch resolves on HTTP errors; TanStack Query needs a rejection.
export async function unwrap<T>(request: Promise<FetchResult<T>>): Promise<T> {
  const { data, error, response } = await request;
  if (!response.ok) throw new ApiError(response.status, error);
  return data as T;
}
