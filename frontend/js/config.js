const env = (typeof import.meta !== "undefined" && import.meta.env) || {};

export const CONFIG = {
  APP_NAME: "Draftly",
  TAGLINE: "Where ideas become stories.",
  SECONDARY_TAGLINE: "Draft it. Publish it. Grow it.",
  SUPABASE_URL: env.VITE_SUPABASE_URL || "https://jzkrcbgihfisoscucjqz.supabase.co",
  SUPABASE_PUBLISHABLE_KEY:
    env.VITE_SUPABASE_PUBLISHABLE_KEY || "sb_publishable_gGQphbaUfF-kN_-fwR4pnw_uo831yog",
  API_URL: (env.VITE_API_URL || "https://draftly-2-0.onrender.com").replace(/\/+$/, ""),
  MAX_VIDEO_BYTES: 262_144_000,
  MAX_IMAGE_BYTES: 15_728_640,
};
