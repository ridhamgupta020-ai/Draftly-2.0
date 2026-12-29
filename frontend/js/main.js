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

let authReady = false;
let bootstrapped = false;
let authRefreshPromise = null;
let lastAuthSignature = null;
let lastAuthResult = null;
let renderGeneration = 0;

function loadingMarkup(message = "Loading Draftly securely…") {
  return `
    <section class="auth-status container page-section" role="status" aria-live="polite">
      <div class="card auth-status-card stack">
        <span class="auth-spinner" aria-hidden="true"></span>
        <p class="auth-brand">Draftly</p>
        <h1>One moment</h1>
        <p class="muted">${message}</p>
      </div>
    </section>
  `;
}

function renderUnavailableState(main, retry) {
  main.innerHTML = `
    <div class="container page-section">
      ${renderErrorState({
        title: "Draftly is taking a little longer",
        message: "The service did not respond. Your session and writing are safe. Check your connection and try again.",
      })}
      <div class="auth-retry-row">
        <button class="btn btn-primary" id="retry-route" type="button">Try again</button>
      </div>
    </div>
  `;
  main.querySelector("#retry-route")?.addEventListener("click", retry, { once: true });
}

function authSignature(session) {
  if (!session?.user?.id) return null;
  return `${session.user.id}:${session.expires_at || ""}`;
}

export function refreshAuth({ session: suppliedSession, hasSession = false, force = true } = {}) {
  if (authRefreshPromise) return authRefreshPromise;

  const operation = (async () => {
    try {
      let session = suppliedSession;
      if (!hasSession) {
        const sessionResult = await supabase.auth.getSession();
        if (sessionResult.error) throw sessionResult.error;
        session = sessionResult.data?.session || null;
      }

      const sessionUser = session?.user || null;
      const signature = authSignature(session);
      if (!force && signature && signature === lastAuthSignature && lastAuthResult) {
        return lastAuthResult;
      }

      if (!sessionUser) {
        lastAuthSignature = null;
        lastAuthResult = { user: null, profile: null, backendUnavailable: false };
        unsubscribeNotifications();
        clearUserState();
        return lastAuthResult;
      }

      const previousStateBelongsToUser = store.user?.id === sessionUser.id;
      setAuthState({
        user: sessionUser,
        profile: previousStateBelongsToUser ? store.profile : null,
        settings: previousStateBelongsToUser ? store.settings : null,
        roles: previousStateBelongsToUser ? store.roles : ["reader"],
      });

      try {
        const me = await apiRequest("/api/v1/auth/me", {
          accessToken: session.access_token,
          timeoutMs: 10000,
        });
        setAuthState({
          user: sessionUser,
          profile: me?.profile || null,
          settings: me?.settings || null,
          roles: me?.roles || ["reader"],
        });
        if (me?.settings?.theme_preference && me.settings.theme_preference !== "system") {
          setTheme(me.settings.theme_preference);
        }
        subscribeToNotifications(sessionUser.id, (notif) => {
          setUnreadCount(store.unreadNotifications + 1);
          showToast(notif.title || "New notification", "info");
        });
        void apiRequest("/api/v1/notifications?unread_only=true&limit=20", {
          accessToken: session.access_token,
          timeoutMs: 10000,
        })
          .then((notifications) => setUnreadCount(notifications?.unread_count || 0))
          .catch(() => {});

        lastAuthSignature = signature;
        lastAuthResult = {
          user: sessionUser,
          profile: me?.profile || null,
          settings: me?.settings || null,
          backendUnavailable: false,
        };
        return lastAuthResult;
      } catch (error) {
        lastAuthSignature = signature;
        lastAuthResult = {
          user: sessionUser,
          profile: previousStateBelongsToUser ? store.profile : null,
          settings: previousStateBelongsToUser ? store.settings : null,
          backendUnavailable: true,
          error,
        };
        setAuthState({
          user: sessionUser,
          profile: lastAuthResult.profile,
          settings: lastAuthResult.settings,
          roles: previousStateBelongsToUser ? store.roles : ["reader"],
        });
        return lastAuthResult;
      }
    } catch (error) {
      clearUserState();
      lastAuthSignature = null;
      lastAuthResult = { user: null, profile: null, backendUnavailable: false, error };
      return lastAuthResult;
    }
  })();

  authRefreshPromise = operation;
  operation.finally(() => {
    if (authRefreshPromise === operation) authRefreshPromise = null;
  });
  return operation;
}

function destinationForProfile(profile) {
  return profile?.is_onboarded ? "/feed" : "/onboarding";
}

async function handleLogout() {
  unsubscribeNotifications();
  const { error } = await supabase.auth.signOut();
  if (error) {
    showToast(error.message || "Sign out failed. Please try again.", "error");
    return;
  }
  lastAuthSignature = null;
  lastAuthResult = null;
  clearUserState();
  showToast("Signed out cleanly", "info");
  await navigate("/");
}

export async function renderCurrentRoute() {
  const generation = ++renderGeneration;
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

  if (route.auth && !authReady) {
    main.innerHTML = loadingMarkup("Restoring your secure session…");
    return;
  }

  if (route.auth && !store.user) {
    const next = `${url.pathname}${url.search}`;
    await navigate(`/login?next=${encodeURIComponent(next)}`);
    return;
  }

  if ((path === "/login" || path === "/register") && authReady && store.user) {
    await navigate(destinationForProfile(store.profile));
    return;
  }

  if (route.admin && !store.roles.includes("admin") && !store.roles.includes("moderator")) {
    main.innerHTML = `<div class="container page-section">${renderErrorState({
      title: "403 — Forbidden",
      message: "You do not have administrator or moderator permissions.",
    })}</div>`;
    return;
  }

  try {
    await route.handler(main, {
      navigate,
      params,
      query: url.searchParams,
      refreshAuth,
    });
    if (generation === renderGeneration) {
      main.focus();
      window.scrollTo(0, 0);
    }
  } catch {
    if (generation === renderGeneration) {
      renderUnavailableState(main, () => void renderCurrentRoute());
    }
  }
}

export function navigate(to) {
  if (!to) return Promise.resolve();
  const current = window.location.pathname + window.location.search;
  if (to !== current) window.history.pushState({}, "", to);
  return renderCurrentRoute();
}

function scheduleAuthEvent(event, session) {
  if (event === "SIGNED_OUT") {
    lastAuthSignature = null;
    lastAuthResult = null;
    unsubscribeNotifications();
    clearUserState();
    if (authReady) window.setTimeout(() => void renderCurrentRoute(), 0);
    return;
  }

  if (!["INITIAL_SESSION", "SIGNED_IN", "TOKEN_REFRESHED", "USER_UPDATED"].includes(event)) return;

  // Supabase holds its auth lock while invoking listeners. Start dependent work in a later task.
  window.setTimeout(() => {
    void refreshAuth({ session, hasSession: true, force: false }).then(() => {
      authReady = true;
      if (bootstrapped && event !== "INITIAL_SESSION") void renderCurrentRoute();
    });
  }, 0);
}

function bootstrap() {
  if (bootstrapped) return;
  bootstrapped = true;
  initTheme();

  const main = document.getElementById("main-content");
  if (main) main.innerHTML = loadingMarkup("Restoring your secure session…");
  renderHeader(window.location.pathname, navigate, handleLogout);
  renderFooter(navigate);

  subscribe(() => renderHeader(window.location.pathname, navigate, handleLogout));
  window.addEventListener("popstate", () => void renderCurrentRoute());
  supabase.auth.onAuthStateChange((event, session) => scheduleAuthEvent(event, session));

  const initialAuth = refreshAuth();
  void renderCurrentRoute();
  void initialAuth.then(() => {
    authReady = true;
    if (window.location.pathname !== "/auth/callback") void renderCurrentRoute();
  });
}

if (typeof window !== "undefined" && typeof document !== "undefined") bootstrap();
