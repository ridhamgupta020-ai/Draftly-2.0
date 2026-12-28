import { CONFIG } from "../js/config.js";
import { store, toggleTheme } from "../js/state.js";
import { escapeHtml, formatDate } from "../js/utils.js";

export function showToast(message, type = "info") {
  const region = document.getElementById("toast-region");
  if (!region) return;
  const el = document.createElement("div");
  el.className = `toast toast-${type}`;
  el.setAttribute("role", "status");
  el.textContent = message;
  region.appendChild(el);
  setTimeout(() => el.remove(), 4200);
}

export function openModal({ title, bodyHtml, onConfirm = null, confirmLabel = "Confirm" }) {
  const root = document.getElementById("modal-root");
  if (!root) return;
  const previousFocus = document.activeElement;

  root.innerHTML = `
    <div class="modal-backdrop" role="presentation">
      <div class="modal-panel" role="dialog" aria-modal="true" aria-labelledby="modal-title">
        <div class="row-between" style="margin-bottom: 1rem;">
          <h2 id="modal-title" style="margin:0;">${escapeHtml(title)}</h2>
          <button class="btn btn-ghost btn-sm" id="modal-close-btn" aria-label="Close dialog">✕</button>
        </div>
        <div id="modal-body">${bodyHtml}</div>
        <div class="row" style="justify-content:flex-end;margin-top:1.25rem;">
          <button class="btn btn-outline btn-sm" id="modal-cancel-btn">Cancel</button>
          ${onConfirm ? `<button class="btn btn-primary btn-sm" id="modal-confirm-btn">${escapeHtml(confirmLabel)}</button>` : ""}
        </div>
      </div>
    </div>
  `;

  const close = () => {
    root.innerHTML = "";
    document.removeEventListener("keydown", onEsc);
    if (previousFocus && typeof previousFocus.focus === "function") previousFocus.focus();
  };
  const onEsc = (e) => {
    if (e.key === "Escape") close();
  };
  document.addEventListener("keydown", onEsc);

  root.querySelector("#modal-close-btn")?.addEventListener("click", close);
  root.querySelector("#modal-cancel-btn")?.addEventListener("click", close);
  root.querySelector("#modal-confirm-btn")?.addEventListener("click", async () => {
    if (onConfirm) await onConfirm(close);
  });
  root.querySelector("#modal-close-btn")?.focus();
}

export function renderHeader(currentPath, onNavigate, onLogout) {
  const header = document.getElementById("site-header");
  if (!header) return;
  const isAuth = Boolean(store.user);
  const isAdmin = store.roles.includes("admin") || store.roles.includes("moderator");
  const username = store.profile?.username;

  const navItem = (href, label) =>
    `<a class="nav-link" href="${href}" data-link ${currentPath === href ? 'aria-current="page"' : ""}>${label}</a>`;

  header.className = "site-header";
  header.innerHTML = `
    <div class="container header-inner">
      <a class="brand-lockup" href="/" data-link aria-label="Draftly Home">
        <img src="/favicon.svg" alt="" width="28" height="28" />
        <span>${CONFIG.APP_NAME}</span>
        <span class="brand-pill">2.0</span>
      </a>

      <nav class="nav-links" aria-label="Primary navigation">
        ${navItem("/explore", "Explore")}
        ${navItem("/trending", "Trending")}
        ${navItem("/publications", "Publications")}
        ${navItem("/search", "Search")}
        ${isAuth ? navItem("/feed", "My Feed") : ""}
        ${isAuth ? navItem("/editor", "Write") : ""}
        ${isAuth ? navItem("/studio", "Studio") : ""}
        ${isAuth ? navItem("/dashboard", "Dashboard") : ""}
        ${isAdmin ? navItem("/admin", "Admin") : ""}
      </nav>

      <div class="header-actions">
        <button class="btn btn-ghost btn-sm" id="theme-toggle-btn" type="button" aria-label="Toggle color theme">
          ${store.theme === "dark" ? "☀ Light" : "☾ Dark"}
        </button>
        ${
          isAuth
            ? `
          <a class="btn btn-ghost btn-sm" href="/notifications" data-link aria-label="Notifications">
            🔔 ${store.unreadNotifications > 0 ? `<span class="badge badge-lemon">${store.unreadNotifications}</span>` : ""}
          </a>
          <a class="btn btn-outline btn-sm" href="${username ? `/u/${escapeHtml(username)}` : "/profile"}" data-link>
            @${escapeHtml(username || "profile")}
          </a>
          <button class="btn btn-ghost btn-sm" id="header-logout-btn" type="button">Log out</button>
        `
            : `
          <a class="btn btn-ghost btn-sm" href="/login" data-link>Sign in</a>
          <a class="btn btn-primary btn-sm" href="/register" data-link>Start writing</a>
        `
        }
        <button class="btn btn-outline btn-sm mobile-menu-btn" id="mobile-menu-toggle" type="button" aria-expanded="false" aria-controls="mobile-drawer">
          Menu
        </button>
      </div>
    </div>
    <nav id="mobile-drawer" class="mobile-drawer" aria-label="Mobile navigation">
      <a class="nav-link" href="/explore" data-link>Explore</a>
      <a class="nav-link" href="/trending" data-link>Trending</a>
      <a class="nav-link" href="/publications" data-link>Publications</a>
      <a class="nav-link" href="/search" data-link>Search</a>
      <a class="nav-link" href="/plans" data-link>Plans</a>
      ${isAuth ? `<a class="nav-link" href="/feed" data-link>My Feed</a><a class="nav-link" href="/editor" data-link>Write Story</a><a class="nav-link" href="/drafts" data-link>My Drafts</a><a class="nav-link" href="/studio" data-link>Video Studio</a><a class="nav-link" href="/dashboard" data-link>Creator Dashboard</a>` : ""}
      ${isAdmin ? `<a class="nav-link" href="/admin" data-link>Admin Dashboard</a>` : ""}
    </nav>
  `;

  header.querySelector("#theme-toggle-btn")?.addEventListener("click", toggleTheme);
  header.querySelector("#header-logout-btn")?.addEventListener("click", onLogout);

  const menuBtn = header.querySelector("#mobile-menu-toggle");
  const drawer = header.querySelector("#mobile-drawer");
  menuBtn?.addEventListener("click", () => {
    const open = drawer.classList.toggle("open");
    menuBtn.setAttribute("aria-expanded", String(open));
  });

  header.querySelectorAll("a[data-link]").forEach((a) => {
    a.addEventListener("click", (e) => {
      e.preventDefault();
      drawer?.classList.remove("open");
      onNavigate(a.getAttribute("href"));
    });
  });
}

export function renderFooter(onNavigate) {
  const footer = document.getElementById("site-footer");
  if (!footer) return;
  footer.className = "site-footer";
  footer.innerHTML = `
    <div class="container footer-grid">
      <div>
        <div class="brand-lockup" style="margin-bottom:0.5rem;">
          <img src="/favicon.svg" alt="" width="24" height="24" />
          <span>${CONFIG.APP_NAME}</span>
        </div>
        <p class="muted" style="margin:0 0 0.35rem;">${CONFIG.TAGLINE}</p>
        <p class="muted" style="margin:0;font-size:0.85rem;">${CONFIG.SECONDARY_TAGLINE}</p>
      </div>
      <div class="stack" style="gap:0.4rem;">
        <strong>Platform</strong>
        <a href="/explore" data-link class="muted">Explore</a>
        <a href="/trending" data-link class="muted">Trending</a>
        <a href="/publications" data-link class="muted">Publications</a>
        <a href="/plans" data-link class="muted">Subscription Plans</a>
      </div>
      <div class="stack" style="gap:0.4rem;">
        <strong>Creators</strong>
        <a href="/editor" data-link class="muted">Article Editor</a>
        <a href="/studio" data-link class="muted">Video Creator Studio</a>
        <a href="/ai-assistant" data-link class="muted">AI Writing Assistant</a>
        <a href="/analytics" data-link class="muted">Creator Analytics</a>
      </div>
      <div class="stack" style="gap:0.4rem;">
        <strong>Company &amp; Legal</strong>
        <a href="/about" data-link class="muted">About Draftly</a>
        <a href="/help" data-link class="muted">Help Center</a>
        <a href="/contact" data-link class="muted">Contact</a>
        <a href="/privacy" data-link class="muted">Privacy Policy</a>
        <a href="/terms" data-link class="muted">Terms of Service</a>
      </div>
    </div>
  `;
  footer.querySelectorAll("a[data-link]").forEach((a) => {
    a.addEventListener("click", (e) => {
      e.preventDefault();
      onNavigate(a.getAttribute("href"));
    });
  });
}

export function renderArticleCard(article) {
  const author = article.author || {};
  const category = article.category;
  return `
    <article class="card article-card">
      ${
        article.cover_image_url
          ? `<img class="article-cover" src="${escapeHtml(article.cover_image_url)}" alt="${escapeHtml(article.title)}" loading="lazy" />`
          : ""
      }
      <div class="row-between">
        <div class="row" style="gap:0.5rem;">
          ${category ? `<span class="badge badge-lavender">${escapeHtml(category.name)}</span>` : ""}
          ${article.is_premium ? `<span class="badge badge-lemon">Member Only</span>` : ""}
        </div>
        <span class="muted" style="font-size:0.82rem;">${article.reading_time_minutes || 1} min read</span>
      </div>
      <h3 class="serif-display" style="margin:0;font-size:1.35rem;">
        <a href="/articles/${escapeHtml(article.slug)}" data-link>${escapeHtml(article.title)}</a>
      </h3>
      ${article.subtitle || article.excerpt ? `<p class="muted" style="margin:0;font-size:0.95rem;">${escapeHtml(article.subtitle || article.excerpt)}</p>` : ""}
      <div class="row-between" style="margin-top:0.25rem;font-size:0.85rem;">
        <a href="/u/${escapeHtml(author.username || "author")}" data-link class="muted">
          By <strong>${escapeHtml(author.display_name || author.username || "Draftly Writer")}</strong>
        </a>
        <span class="muted">${formatDate(article.published_at || article.updated_at)} · ♥ ${article.likes_count ?? 0} · 💬 ${article.comments_count ?? 0}</span>
      </div>
    </article>
  `;
}

export function renderSkeletonCards(count = 6) {
  return `<div class="grid-3">${Array.from({ length: count })
    .map(
      () => `
    <div class="card stack" aria-hidden="true">
      <div class="skeleton" style="height:10rem;"></div>
      <div class="skeleton" style="height:1.4rem;width:75%;"></div>
      <div class="skeleton" style="height:0.9rem;width:95%;"></div>
      <div class="skeleton" style="height:0.9rem;width:55%;"></div>
    </div>`
    )
    .join("")}</div>`;
}

export function renderEmptyState({ title, description, ctaLabel = "", ctaHref = "" }) {
  return `
    <div class="empty-state">
      <h2 style="margin-top:0;">${escapeHtml(title)}</h2>
      <p class="muted" style="max-width:44ch;margin:0 auto 1.25rem;">${escapeHtml(description)}</p>
      ${ctaLabel && ctaHref ? `<a class="btn btn-primary" href="${escapeHtml(ctaHref)}" data-link>${escapeHtml(ctaLabel)}</a>` : ""}
    </div>
  `;
}

export function renderErrorState({ title = "Something went wrong", message, retryId = "retry-action-btn" }) {
  return `
    <div class="error-state" role="alert">
      <h2 style="margin-top:0;">${escapeHtml(title)}</h2>
      <p class="muted">${escapeHtml(message)}</p>
      <button class="btn btn-outline" id="${escapeHtml(retryId)}" type="button">Try again</button>
    </div>
  `;
}
