import { getAdminClient, logEvent, requireEdgeAuth } from "../_shared/supabase.ts";

Deno.serve(async (req: Request) => {
  if (req.method !== "POST") {
    return new Response(JSON.stringify({ error: "Method not allowed" }), { status: 405 });
  }
  const auth = requireEdgeAuth(req);
  if (!auth.authorized) {
    logEvent("warn", "scheduled_publisher.unauthorized");
    return new Response(JSON.stringify({ error: "Unauthorized" }), { status: 401 });
  }

  try {
    const supabase = getAdminClient();
    const { data, error } = await supabase.rpc("publish_due_scheduled_articles");
    if (error) throw error;
    logEvent("info", "scheduled_publisher.completed", { published_count: data ?? 0 });
    return new Response(JSON.stringify({ ok: true, published_count: data ?? 0 }), {
      headers: { "Content-Type": "application/json" },
    });
  } catch (err) {
    logEvent("error", "scheduled_publisher.failed", { message: String(err) });
    return new Response(JSON.stringify({ error: "Internal execution error" }), { status: 500 });
  }
});
