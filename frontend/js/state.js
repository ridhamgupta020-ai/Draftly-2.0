const THEME_KEY = "draftly_theme";

export const store = {
  user: null,
  profile: null,
  settings: null,
  roles: ["reader"],
  unreadNotifications: 0,
  theme: "dark",
  listeners: new Set(),
};

export function initTheme() {
  const saved = typeof localStorage !== "undefined" ? localStorage.getItem(THEME_KEY) : null;
  const prefersLight =
    typeof window !== "undefined" &&
    window.matchMedia &&
    window.matchMedia("(prefers-color-scheme: light)").matches;
  const theme = saved === "light" || saved === "dark" ? saved : prefersLight ? "light" : "dark";
  setTheme(theme);
}

export function setTheme(theme) {
  store.theme = theme === "light" ? "light" : "dark";
  if (typeof document !== "undefined") {
    document.documentElement.setAttribute("data-theme", store.theme);
  }
  if (typeof localStorage !== "undefined") {
    localStorage.setItem(THEME_KEY, store.theme);
  }
  notify();
}

export function toggleTheme() {
  setTheme(store.theme === "dark" ? "light" : "dark");
}

export function setAuthState({ user, profile = null, settings = null, roles = ["reader"] }) {
  store.user = user;
  store.profile = profile;
  store.settings = settings;
  store.roles = roles;
  notify();
}

export function clearUserState() {
  store.user = null;
  store.profile = null;
  store.settings = null;
  store.roles = ["reader"];
  store.unreadNotifications = 0;
  notify();
}

export function setUnreadCount(count) {
  store.unreadNotifications = Math.max(0, Number(count) || 0);
  notify();
}

export function subscribe(fn) {
  store.listeners.add(fn);
  return () => store.listeners.delete(fn);
}

function notify() {
  for (const fn of store.listeners) {
    try {
      fn(store);
    } catch {
      // ignore subscriber errors
    }
  }
}
