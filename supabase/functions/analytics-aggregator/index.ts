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
    const supabase = getAdminClient();
    const since = new Date(Date.now() - 24 * 60 * 60 * 1000).toISOString();
    const { count, error } = await supabase
      .from("article_views")
      .select("id", { count: "exact", head: true })
      .gte("viewed_at", since);
    if (error) throw error;

    logEvent("info", "analytics_aggregator.snapshot", { views_last_24h: count ?? 0 });
    return new Response(JSON.stringify({ ok: true, views_last_24h: count ?? 0 }), {
      headers: { "Content-Type": "application/json" },
    });
  } catch (err) {
    logEvent("error", "analytics_aggregator.failed", { message: String(err) });
    return new Response(JSON.stringify({ error: "Aggregation failed" }), { status: 500 });
  }
});
