import { CONFIG } from "./config.js";
import { DEFAULT_REQUEST_TIMEOUT_MS } from "./fetch.js";
import { supabase } from "./supabase.js";

export class ApiError extends Error {
  constructor(status, code, message, details = null) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export async function apiRequest(
  path,
  {
    method = "GET",
    body = null,
    auth = true,
    accessToken,
    timeoutMs = DEFAULT_REQUEST_TIMEOUT_MS,
  } = {}
) {
  const headers = { "Content-Type": "application/json" };

  if (auth) {
    let token = accessToken;
    if (token === undefined) {
      const { data, error } = await supabase.auth.getSession();
      if (error) throw new ApiError(401, "session_unavailable", "Your session could not be verified. Please sign in again.");
      token = data?.session?.access_token;
    }
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }
  }

  const controller = new AbortController();
  let timedOut = false;
  const timeout = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  try {
    const res = await fetch(`${CONFIG.API_URL}${path}`, {
      method,
      headers,
      body: body !== null ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });

    let payload = null;
    const text = await res.text();
    if (text) {
      try {
        payload = JSON.parse(text);
      } catch {
        payload = { raw: text };
      }
    }

    if (!res.ok) {
      const err = payload?.error || {};
      throw new ApiError(
        res.status,
        err.code || "request_failed",
        err.message || payload?.detail || `Request failed with status ${res.status}`,
        err.details || null
      );
    }
    return payload;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (timedOut) {
      throw new ApiError(
        0,
        "request_timeout",
        "Draftly is taking longer than expected to respond. Check your connection and try again."
      );
    }
    throw new ApiError(
      0,
      "backend_unavailable",
      "Draftly's service is temporarily unavailable. Your sign-in is safe; please try again."
    );
  } finally {
    clearTimeout(timeout);
  }
}
