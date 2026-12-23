/** Calls the API from the browser. */

export type User = { id: string; email: string };

export type ApiError = {
  code: string;
  message: string;
  next_action: string;
  work_saved: boolean;
  job_id?: string;
  fields?: Record<string, string>;
};

export type ApiResult<T> = { ok: true; data: T } | { ok: false; error: ApiError };

const unreachable: ApiError = {
  code: "unreachable",
  message: "We could not reach Store Builder.",
  next_action: "Check your connection and try again.",
  work_saved: false,
};

export async function callApi<T>(method: string, path: string, body?: unknown): Promise<ApiResult<T>> {
  try {
    const response = await fetch(`/api/v1${path}`, {
      method,
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    if (response.status === 204) return { ok: true, data: undefined as T };
    const content = await response.json();
    return response.ok
      ? { ok: true, data: content as T }
      : { ok: false, error: (content.error as ApiError) ?? unreachable };
  } catch {
    return { ok: false, error: unreachable };
  }
}
