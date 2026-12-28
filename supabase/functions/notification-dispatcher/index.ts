import { getAdminClient, logEvent, requireEdgeAuth } from "../_shared/supabase.ts";

Deno.serve(async (req: Request) => {
  if (req.method !== "POST") {
    return new Response(JSON.stringify({ error: "Method not allowed" }), { status: 405 });
  }
  const auth = requireEdgeAuth(req);
  if (!auth.authorized) {
    return new Response(JSON.stringify({ error: "Unauthorized" }), { status: 401 });
  }

  try {
    const body = await req.json();
    const { user_id, actor_id, type, title, message, action_url, idempotency_key } = body ?? {};
    if (!user_id || !type || !title) {
      return new Response(JSON.stringify({ error: "Missing required notification fields" }), { status: 400 });
    }

    const supabase = getAdminClient();
    if (idempotency_key) {
      const { data: existing } = await supabase
        .from("notifications")
        .select("id")
        .eq("user_id", user_id)
        .contains("metadata", { idempotency_key })
        .maybeSingle();
      if (existing) {
        return new Response(JSON.stringify({ ok: true, deduplicated: true, id: existing.id }), {
          headers: { "Content-Type": "application/json" },
        });
      }
    }

    const { data, error } = await supabase
      .from("notifications")
      .insert({
        user_id,
        actor_id: actor_id ?? null,
        type,
        title,
        message: message ?? "",
        action_url: action_url ?? null,
        metadata: idempotency_key ? { idempotency_key } : {},
      })
      .select("id")
      .single();
    if (error) throw error;

    logEvent("info", "notification_dispatcher.sent", { id: data.id, type });
    return new Response(JSON.stringify({ ok: true, id: data.id }), {
      headers: { "Content-Type": "application/json" },
    });
  } catch (err) {
    logEvent("error", "notification_dispatcher.failed", { message: String(err) });
    return new Response(JSON.stringify({ error: "Dispatch failed" }), { status: 500 });
  }
});
