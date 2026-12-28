import { renderErrorState, renderFooter, renderHeader, showToast } from "../components/ui.js";
import { apiRequest } from "./api.js";
import { matchRoute } from "./router.js";
import {
  clearUserState,
  initTheme,
  setAuthState,
  setTheme,
  setUnreadCount,
  store,
  subscribe,
} from "./state.js";
import {
  subscribeToNotifications,
  supabase,
  unsubscribeNotifications,
} from "./supabase.js";
import { renderNotFoundPage } from "../pages/static_pages.js";

async function refreshAuth() {
  const { data } = await supabase.auth.getSession();
  const sessionUser = data?.session?.user || null;
  if (!sessionUser) {
    unsubscribeNotifications();
    clearUserState();
    return;
  }

  // Clear previous user state before loading new user to prevent cross-account cache bleed
  if (store.user && store.user.id !== sessionUser.id) {
    clearUserState();
  }

  try {
    const me = await apiRequest("/api/v1/auth/me");
    setAuthState({
      user: sessionUser,
      profile: me.profile || null,
      settings: me.settings || null,
      roles: me.roles || ["reader"],
    });
    if (me.settings?.theme_preference && me.settings.theme_preference !== "system") {
      setTheme(me.settings.theme_preference);
    }
    subscribeToNotifications(sessionUser.id, (notif) => {
      setUnreadCount(store.unreadNotifications + 1);
      showToast(notif.title || "New notification", "info");
    });
    const notifRes = await apiRequest("/api/v1/notifications?unread_only=true&limit=20").catch(() => null);
    if (notifRes) setUnreadCount(notifRes.unread_count || 0);
  } catch {
    setAuthState({ user: sessionUser, profile: null, settings: null, roles: ["reader"] });
  }
}

async function handleLogout() {
  unsubscribeNotifications();
  await supabase.auth.signOut();
  clearUserState();
  showToast("Signed out cleanly", "info");
  navigate("/");
}

async function renderCurrentRoute() {
  const main = document.getElementById("main-content");
  if (!main) return;
  const url = new URL(window.location.href);
  const { route, params, path } = matchRoute(url.pathname);

  renderHeader(path, navigate, handleLogout);
  renderFooter(navigate);

  if (!route) {
    renderNotFoundPage(main, { navigate, query: url.searchParams, params, refreshAuth }, path);
    return;
  }

  if (route.auth && !store.user) {
    navigate(`/login?next=${encodeURIComponent(path)}`);
    return;
  }

  if (route.admin && !store.roles.includes("admin") && !store.roles.includes("moderator")) {
    main.innerHTML = `<div class="container page-section">${renderErrorState({
      title: "403 — Forbidden",
      message: "You do not have administrator or moderator permissions.",
    })}</div>`;
    return;
  }

  await route.handler(main, {
    navigate,
    params,
    query: url.searchParams,
    refreshAuth,
  });

  main.focus();
  window.scrollTo(0, 0);
}

export function navigate(to) {
  if (!to) return;
  const current = window.location.pathname + window.location.search;
  if (to !== current) {
    window.history.pushState({}, "", to);
  }
  renderCurrentRoute();
}

async function bootstrap() {
  initTheme();
  await refreshAuth();

  supabase.auth.onAuthStateChange(async (event) => {
    if (event === "SIGNED_OUT") {
      unsubscribeNotifications();
      clearUserState();
      renderHeader(window.location.pathname, navigate, handleLogout);
    } else if (event === "SIGNED_IN" || event === "TOKEN_REFRESHED") {
      await refreshAuth();
    }
  });

  subscribe(() => {
    renderHeader(window.location.pathname, navigate, handleLogout);
  });

  window.addEventListener("popstate", () => renderCurrentRoute());
  await renderCurrentRoute();
}

if (typeof window !== "undefined" && typeof document !== "undefined") {
  bootstrap();
}
