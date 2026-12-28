import { createClient } from "https://esm.sh/@supabase/supabase-js@2.49.1";

export function logEvent(level: "info" | "warn" | "error", event: string, data: Record<string, unknown> = {}) {
  console.log(JSON.stringify({
    timestamp: new Date().toISOString(),
    level,
    event,
    ...data,
  }));
}

export function requireEdgeAuth(req: Request): { authorized: boolean; mode: "cron" | "service" | "none" } {
  const cronSecret = Deno.env.get("EDGE_CRON_SECRET") || "";
  const serviceKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") || "";
  const authHeader = req.headers.get("Authorization") || "";
  const token = authHeader.replace(/^Bearer\s+/i, "").trim();

  if (cronSecret && req.headers.get("x-cron-secret") === cronSecret) {
    return { authorized: true, mode: "cron" };
  }
  if (serviceKey && token === serviceKey) {
    return { authorized: true, mode: "service" };
  }
  return { authorized: false, mode: "none" };
}

export function getAdminClient() {
  const url = Deno.env.get("SUPABASE_URL");
  const key = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
  if (!url || !key) {
    throw new Error("Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY");
  }
  return createClient(url, key, { auth: { persistSession: false } });
}
