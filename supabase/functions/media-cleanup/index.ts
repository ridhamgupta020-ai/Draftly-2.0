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
    const { data: trackedAssets, error: assetErr } = await supabase
      .from("video_assets")
      .select("storage_path");
    if (assetErr) throw assetErr;

    const trackedSet = new Set((trackedAssets ?? []).map((a: { storage_path: string }) => a.storage_path));
    const { data: topFolders, error: listErr } = await supabase.storage.from("videos").list("", { limit: 100 });
    if (listErr) throw listErr;

    logEvent("info", "media_cleanup.audit_completed", {
      tracked_video_assets: trackedSet.size,
      top_level_prefixes: (topFolders ?? []).length,
    });
    return new Response(
      JSON.stringify({
        ok: true,
        tracked_video_assets: trackedSet.size,
        top_level_prefixes: (topFolders ?? []).length,
      }),
      { headers: { "Content-Type": "application/json" } }
    );
  } catch (err) {
    logEvent("error", "media_cleanup.failed", { message: String(err) });
    return new Response(JSON.stringify({ error: "Audit failed" }), { status: 500 });
  }
});
