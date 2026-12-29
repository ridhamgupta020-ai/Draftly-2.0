import { createClient } from "@supabase/supabase-js";
import { CONFIG } from "./config.js";
import { fetchWithTimeout } from "./fetch.js";

export const supabase = createClient(CONFIG.SUPABASE_URL, CONFIG.SUPABASE_PUBLISHABLE_KEY, {
  auth: {
    flowType: "pkce",
    autoRefreshToken: true,
    persistSession: true,
    detectSessionInUrl: true,
  },
  global: {
    fetch: fetchWithTimeout,
  },
});

let notificationsChannel = null;

export function subscribeToNotifications(userId, onInsert) {
  unsubscribeNotifications();
  if (!userId) return;
  notificationsChannel = supabase
    .channel(`notifications:${userId}`)
    .on(
      "postgres_changes",
      {
        event: "INSERT",
        schema: "public",
        table: "notifications",
        filter: `user_id=eq.${userId}`,
      },
      (payload) => {
        if (typeof onInsert === "function") onInsert(payload.new);
      }
    )
    .subscribe();
}

export function unsubscribeNotifications() {
  if (notificationsChannel) {
    supabase.removeChannel(notificationsChannel);
    notificationsChannel = null;
  }
}

export async function uploadToBucket({ bucket, userId, file, folder = "" }) {
  if (!userId) throw new Error("Sign in required to upload files.");
  const ext = (file.name.split(".").pop() || "bin").toLowerCase().replace(/[^a-z0-9]/g, "");
  const cleanFolder = folder ? `${folder}/` : "";
  const path = `${userId}/${cleanFolder}${crypto.randomUUID()}.${ext}`;

  const { error } = await supabase.storage.from(bucket).upload(path, file, {
    cacheControl: "3600",
    upsert: false,
    contentType: file.type,
  });
  if (error) throw error;

  const { data } = supabase.storage.from(bucket).getPublicUrl(path);
  return { path, publicUrl: data?.publicUrl || null };
}
