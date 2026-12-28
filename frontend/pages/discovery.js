import {
  openModal,
  renderArticleCard,
  renderEmptyState,
  renderErrorState,
  renderSkeletonCards,
  showToast,
} from "../components/ui.js";
import { apiRequest } from "../js/api.js";
import { CONFIG } from "../js/config.js";
import { store } from "../js/state.js";
import { escapeHtml, formatDate, sanitizeClientHtml, updatePageMeta } from "../js/utils.js";

function wireLinks(root, navigate) {
  root.querySelectorAll("a[data-link]").forEach((a) => {
    a.addEventListener("click", (e) => {
      e.preventDefault();
      navigate(a.getAttribute("href"));
    });
  });
}

export async function renderLandingPage(root, ctx) {
  updatePageMeta({
    title: "Where ideas become stories",
    description: `${CONFIG.TAGLINE} ${CONFIG.SECONDARY_TAGLINE}`,
    canonicalPath: "/",
  });
  root.innerHTML = `
    <section class="hero-banner">
      <div class="container">
        <span class="badge badge-lemon">${CONFIG.SECONDARY_TAGLINE}</span>
        <h1 class="serif-display hero-title">Where ideas become stories.</h1>
        <p class="hero-sub">
          Draftly 2.0 is a clean, creator-first publishing house for deep essays, independent publications,
          and video dispatches — built with precision typography and zero algorithmic noise.
        </p>
        <div class="row">
          <a class="btn btn-primary" href="${store.user ? "/editor" : "/register"}" data-link>
            ${store.user ? "Write a story" : "Start writing free"}
          </a>
          <a class="btn btn-outline" href="/explore" data-link>Explore stories</a>
          <a class="btn btn-ghost" href="/publications" data-link>Browse publications</a>
        </div>
      </div>
    </section>
    <section class="page-section container">
      <div class="row-between" style="margin-bottom:1.25rem;">
        <h2 style="margin:0;">Trending on Draftly</h2>
        <a class="btn btn-ghost btn-sm" href="/trending" data-link>View all trending →</a>
      </div>
      <div id="landing-trending">${renderSkeletonCards(3)}</div>
    </section>
    <section class="page-section container">
      <div class="row-between" style="margin-bottom:1.25rem;">
        <h2 style="margin:0;">Latest Published</h2>
        <a class="btn btn-ghost btn-sm" href="/explore" data-link>Explore archive →</a>
      </div>
      <div id="landing-latest">${renderSkeletonCards(3)}</div>
    </section>
  `;
  wireLinks(root, ctx.navigate);

  try {
    const [trendingRes, latestRes] = await Promise.all([
      apiRequest("/api/v1/search/trending?limit=3", { auth: false }),
      apiRequest("/api/v1/articles?page=1&page_size=6", { auth: false }),
    ]);

    const tBox = root.querySelector("#landing-trending");
    const lBox = root.querySelector("#landing-latest");
    if (tBox) {
      tBox.innerHTML = trendingRes.items?.length
        ? `<div class="grid-3">${trendingRes.items.map(renderArticleCard).join("")}</div>`
        : renderEmptyState({
            title: "Be the first to set the pace",
            description: "No trending stories published yet. Publish your first essay in minutes.",
            ctaLabel: "Open Editor",
            ctaHref: "/editor",
          });
      wireLinks(tBox, ctx.navigate);
    }
    if (lBox) {
      lBox.innerHTML = latestRes.items?.length
        ? `<div class="grid-3">${latestRes.items.map(renderArticleCard).join("")}</div>`
        : renderEmptyState({
            title: "Fresh canvas",
            description: "Published stories from the community will appear here automatically.",
            ctaLabel: "Start Writing",
            ctaHref: store.user ? "/editor" : "/register",
          });
      wireLinks(lBox, ctx.navigate);
    }
  } catch (err) {
    const lBox = root.querySelector("#landing-latest");
    if (lBox) {
      lBox.innerHTML = renderErrorState({
        title: "Could not load stories",
        message: err.message,
      });
      lBox.querySelector("#retry-action-btn")?.addEventListener("click", () => renderLandingPage(root, ctx));
    }
  }
}

export async function renderExplorePage(root, ctx) {
  updatePageMeta({ title: "Explore", canonicalPath: "/explore" });
  root.innerHTML = `
    <div class="container page-section">
      <div class="page-header">
        <h1>Explore Stories</h1>
        <p class="muted">Browse independent writing by topic, tag, or recency.</p>
      </div>
      <div class="row" id="explore-categories" style="margin-bottom:1.5rem;"></div>
      <div id="explore-grid">${renderSkeletonCards(6)}</div>
    </div>
  `;

  let activeCategory = ctx.query.get("category") || "";
  const load = async () => {
    const grid = root.querySelector("#explore-grid");
    grid.innerHTML = renderSkeletonCards(6);
    try {
      const [cats, arts] = await Promise.all([
        apiRequest("/api/v1/search/categories", { auth: false }),
        apiRequest(
          `/api/v1/articles?page=1&page_size=18${activeCategory ? `&category=${encodeURIComponent(activeCategory)}` : ""}`,
          { auth: false }
        ),
      ]);

      const catBar = root.querySelector("#explore-categories");
      catBar.innerHTML = [
        `<button class="btn btn-sm ${!activeCategory ? "btn-primary" : "btn-outline"}" data-cat="">All Topics</button>`,
        ...(cats.items || []).map(
          (c) =>
            `<button class="btn btn-sm ${activeCategory === c.slug ? "btn-primary" : "btn-outline"}" data-cat="${escapeHtml(c.slug)}">${escapeHtml(c.name)}</button>`
        ),
      ].join("");
      catBar.querySelectorAll("button[data-cat]").forEach((btn) => {
        btn.addEventListener("click", () => {
          activeCategory = btn.getAttribute("data-cat") || "";
          load();
        });
      });

      grid.innerHTML = arts.items?.length
        ? `<div class="grid-3">${arts.items.map(renderArticleCard).join("")}</div>`
        : renderEmptyState({
            title: "No stories in this topic yet",
            description: "Try selecting another category or publish a story under this topic.",
            ctaLabel: "Write a story",
            ctaHref: "/editor",
          });
      wireLinks(grid, ctx.navigate);
    } catch (err) {
      grid.innerHTML = renderErrorState({ message: err.message });
      grid.querySelector("#retry-action-btn")?.addEventListener("click", load);
    }
  };
  await load();
}

export async function renderFeedPage(root, ctx) {
  updatePageMeta({ title: "My Feed", canonicalPath: "/feed" });
  root.innerHTML = `
    <div class="container page-section">
      <div class="page-header row-between">
        <div>
          <h1>Personalized Feed</h1>
          <p class="muted">Stories from writers and topics you follow.</p>
        </div>
        <a class="btn btn-outline btn-sm" href="/explore" data-link>Discover more writers</a>
      </div>
      <div id="feed-list">${renderSkeletonCards(6)}</div>
    </div>
  `;
  wireLinks(root, ctx.navigate);

  const box = root.querySelector("#feed-list");
  try {
    const res = await apiRequest("/api/v1/search/feed");
    box.innerHTML = res.items?.length
      ? `<div class="grid-3">${res.items.map(renderArticleCard).join("")}</div>`
      : renderEmptyState({
          title: "Your feed is quiet",
          description: "Follow authors on Draftly to curate your personalized reading stream.",
          ctaLabel: "Explore writers",
          ctaHref: "/explore",
        });
    wireLinks(box, ctx.navigate);
  } catch (err) {
    box.innerHTML = renderErrorState({ message: err.message });
    box.querySelector("#retry-action-btn")?.addEventListener("click", () => renderFeedPage(root, ctx));
  }
}

export async function renderTrendingPage(root, ctx) {
  updatePageMeta({ title: "Trending", canonicalPath: "/trending" });
  root.innerHTML = `
    <div class="container page-section">
      <div class="page-header">
        <h1>Trending on Draftly</h1>
        <p class="muted">Most appreciated and widely read stories across the community.</p>
      </div>
      <div id="trending-grid">${renderSkeletonCards(6)}</div>
    </div>
  `;
  const box = root.querySelector("#trending-grid");
  try {
    const res = await apiRequest("/api/v1/search/trending?limit=18", { auth: false });
    box.innerHTML = res.items?.length
      ? `<div class="grid-3">${res.items.map(renderArticleCard).join("")}</div>`
      : renderEmptyState({ title: "No trending stories yet", description: "Check back as readers engage with new posts." });
    wireLinks(box, ctx.navigate);
  } catch (err) {
    box.innerHTML = renderErrorState({ message: err.message });
    box.querySelector("#retry-action-btn")?.addEventListener("click", () => renderTrendingPage(root, ctx));
  }
}

export async function renderSearchPage(root, ctx) {
  updatePageMeta({ title: "Search", canonicalPath: "/search" });
  const initialQ = ctx.query.get("q") || "";
  const initialSort = ctx.query.get("sort") || "relevant";

  root.innerHTML = `
    <div class="container page-section">
      <div class="page-header">
        <h1>Search Draftly</h1>
        <p class="muted">Full-text search across published articles, authors, and publications.</p>
      </div>
      <form id="search-form" class="row" style="margin-bottom:1.5rem;">
        <input class="input" id="search-input" type="search" placeholder="Search stories, authors, publications..." value="${escapeHtml(initialQ)}" style="flex:1;min-width:220px;" aria-label="Search query" />
        <select class="select" id="search-sort" style="width:auto;" aria-label="Sort results">
          <option value="relevant" ${initialSort === "relevant" ? "selected" : ""}>Most Relevant</option>
          <option value="latest" ${initialSort === "latest" ? "selected" : ""}>Latest</option>
          <option value="popular" ${initialSort === "popular" ? "selected" : ""}>Most Popular</option>
        </select>
        <button class="btn btn-primary" type="submit">Search</button>
      </form>
      <div id="search-results">${renderSkeletonCards(3)}</div>
    </div>
  `;

  const runSearch = async (q, sort) => {
    const out = root.querySelector("#search-results");
    out.innerHTML = renderSkeletonCards(3);
    try {
      const res = await apiRequest(
        `/api/v1/search?q=${encodeURIComponent(q)}&sort=${encodeURIComponent(sort)}`,
        { auth: Boolean(store.user) }
      );
      if (!res.articles?.length && !res.authors?.length && !res.publications?.length) {
        out.innerHTML = renderEmptyState({
          title: "No matches found",
          description: q ? `No published articles, authors, or publications matched "${q}".` : "Enter a keyword to search Draftly.",
        });
        return;
      }
      out.innerHTML = `
        ${
          res.authors?.length
            ? `<div class="stack" style="margin-bottom:2rem;">
                <h2>Authors</h2>
                <div class="grid-3">
                  ${res.authors
                    .map(
                      (u) => `
                    <a class="card row" href="/u/${escapeHtml(u.username)}" data-link>
                      <div class="avatar">${escapeHtml((u.display_name || "U")[0].toUpperCase())}</div>
                      <div>
                        <strong>${escapeHtml(u.display_name)}</strong>
                        <div class="muted" style="font-size:0.85rem;">@${escapeHtml(u.username)} · ${u.followers_count || 0} followers</div>
                      </div>
                    </a>`
                    )
                    .join("")}
                </div>
              </div>`
            : ""
        }
        ${
          res.publications?.length
            ? `<div class="stack" style="margin-bottom:2rem;">
                <h2>Publications</h2>
                <div class="grid-3">
                  ${res.publications
                    .map(
                      (p) => `
                    <a class="card" href="/publications/${escapeHtml(p.slug)}" data-link>
                      <strong>${escapeHtml(p.name)}</strong>
                      <p class="muted" style="margin:0.25rem 0 0;font-size:0.88rem;">${escapeHtml(p.tagline || "")}</p>
                    </a>`
                    )
                    .join("")}
                </div>
              </div>`
            : ""
        }
        <div>
          <h2>Articles</h2>
          ${
            res.articles?.length
              ? `<div class="grid-3">${res.articles.map(renderArticleCard).join("")}</div>`
              : `<p class="muted">No matching articles.</p>`
          }
        </div>
      `;
      wireLinks(out, ctx.navigate);
    } catch (err) {
      out.innerHTML = renderErrorState({ message: err.message });
    }
  };

  root.querySelector("#search-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const q = root.querySelector("#search-input").value.trim();
    const sort = root.querySelector("#search-sort").value;
    runSearch(q, sort);
  });

  await runSearch(initialQ, initialSort);
}

export async function renderArticleReadingPage(root, ctx) {
  const slug = ctx.params.slug;
  root.innerHTML = `<div class="reading-container page-section">${renderSkeletonCards(1)}</div>`;

  try {
    const data = await apiRequest(`/api/v1/articles/${encodeURIComponent(slug)}`, { auth: Boolean(store.user) });
    const art = data.article;
    const author = art.author || {};
    const tags = data.tags || [];
    let liked = Boolean(data.viewer_state?.liked);
    let bookmarked = Boolean(data.viewer_state?.bookmarked);

    updatePageMeta({
      title: art.seo_title || art.title,
      description: art.seo_description || art.excerpt || art.subtitle || "",
      canonicalPath: `/articles/${art.slug}`,
    });

    const commentsRes = await apiRequest(`/api/v1/comments/article/${art.id}`, { auth: Boolean(store.user) });
    const comments = commentsRes.items || [];

    root.innerHTML = `
      <article class="reading-container page-section">
        <div class="row" style="margin-bottom:0.75rem;">
          ${art.category ? `<span class="badge badge-lavender">${escapeHtml(art.category.name)}</span>` : ""}
          ${art.is_premium ? `<span class="badge badge-lemon">Member-Only Story</span>` : ""}
          ${art.status !== "published" ? `<span class="badge">${escapeHtml(art.status.toUpperCase())}</span>` : ""}
        </div>
        <h1 class="serif-display" style="font-size:clamp(2rem,4vw,3rem);margin:0 0 0.6rem;">${escapeHtml(art.title)}</h1>
        ${art.subtitle ? `<p class="muted" style="font-size:1.2rem;margin:0 0 1.25rem;">${escapeHtml(art.subtitle)}</p>` : ""}

        <div class="row-between card" style="padding:1rem 1.25rem;margin-bottom:1.75rem;">
          <a class="row" href="/u/${escapeHtml(author.username || "author")}" data-link>
            <div class="avatar">${escapeHtml((author.display_name || "A")[0].toUpperCase())}</div>
            <div>
              <strong>${escapeHtml(author.display_name || author.username || "Draftly Author")}</strong>
              <div class="muted" style="font-size:0.84rem;">
                ${formatDate(art.published_at || art.updated_at)} · ${art.reading_time_minutes || 1} min read · ${art.views_count || 0} views
              </div>
            </div>
          </a>
          <div class="row">
            <button class="btn btn-sm ${liked ? "btn-primary" : "btn-outline"}" id="like-btn" type="button">
              ♥ <span id="like-count">${art.likes_count || 0}</span>
            </button>
            <button class="btn btn-sm ${bookmarked ? "btn-secondary" : "btn-outline"}" id="bookmark-btn" type="button">
              ${bookmarked ? "Saved" : "Bookmark"}
            </button>
            <button class="btn btn-sm btn-ghost" id="share-btn" type="button">Copy link</button>
            ${store.user && store.user.id !== art.author_id ? `<button class="btn btn-sm btn-ghost" id="report-btn" type="button">Report</button>` : ""}
            ${store.user?.id === art.author_id ? `<a class="btn btn-sm btn-outline" href="/editor/${art.id}" data-link>Edit</a>` : ""}
          </div>
        </div>

        ${art.cover_image_url ? `<img src="${escapeHtml(art.cover_image_url)}" alt="${escapeHtml(art.title)}" style="border-radius:var(--radius-md);margin-bottom:2rem;width:100%;" />` : ""}

        <div class="prose" id="article-body">
          ${sanitizeClientHtml(art.content_html || `<p>${escapeHtml(art.content_markdown || "")}</p>`)}
        </div>

        ${
          data.paywalled
            ? `<div class="card" style="margin-top:2rem;border-color:var(--brand-lemon);">
                <h3 style="margin-top:0;">This is a member-only story</h3>
                <p class="muted">Subscribe to Draftly Plus to read the full deep dive. Payment collection is disabled until an approved provider is configured.</p>
                <a class="btn btn-primary btn-sm" href="/plans" data-link>View Subscription Plans</a>
              </div>`
            : ""
        }

        ${
          tags.length
            ? `<div class="row" style="margin-top:2rem;">${tags.map((t) => `<span class="badge">#${escapeHtml(t.name)}</span>`).join("")}</div>`
            : ""
        }

        <section style="margin-top:3rem;padding-top:2rem;border-top:1px solid var(--border-subtle);">
          <h2>Discussion (${comments.length})</h2>
          ${
            store.user
              ? `<form id="comment-form" class="stack" style="margin-bottom:1.5rem;">
                  <textarea class="textarea" id="comment-input" placeholder="Share a thoughtful response..." required></textarea>
                  <div><button class="btn btn-primary btn-sm" type="submit">Post response</button></div>
                </form>`
              : `<p class="muted"><a href="/login" data-link style="text-decoration:underline;">Sign in</a> to join the discussion.</p>`
          }
          <div class="stack" id="comments-list">
            ${
              comments.length
                ? comments
                    .map(
                      (c) => `
                <div class="card" style="padding:1rem;">
                  <div class="row-between" style="font-size:0.85rem;margin-bottom:0.4rem;">
                    <strong>${escapeHtml(c.author?.display_name || c.author?.username || "Reader")}</strong>
                    <span class="muted">${formatDate(c.created_at)}${c.is_edited ? " (edited)" : ""}</span>
                  </div>
                  <p style="margin:0;">${escapeHtml(c.body)}</p>
                </div>`
                    )
                    .join("")
                : `<p class="muted">No comments yet. Start the conversation.</p>`
            }
          </div>
        </section>
      </article>
    `;
    wireLinks(root, ctx.navigate);

    // Deduplicated view counter
    let sessionHash = localStorage.getItem("draftly_session_hash");
    if (!sessionHash) {
      sessionHash = crypto.randomUUID().replace(/-/g, "");
      localStorage.setItem("draftly_session_hash", sessionHash);
    }
    apiRequest(`/api/v1/articles/${art.id}/view`, {
      method: "POST",
      auth: Boolean(store.user),
      body: { session_hash: sessionHash, read_seconds: 15, progress_percent: 50 },
    }).catch(() => {});

    root.querySelector("#share-btn")?.addEventListener("click", async () => {
      await navigator.clipboard?.writeText(window.location.href);
      showToast("Article link copied to clipboard", "success");
    });

    root.querySelector("#like-btn")?.addEventListener("click", async () => {
      if (!store.user) return ctx.navigate("/login");
      try {
        if (liked) {
          await apiRequest(`/api/v1/likes/articles/${art.id}`, { method: "DELETE" });
          liked = false;
          art.likes_count = Math.max(0, (art.likes_count || 1) - 1);
        } else {
          await apiRequest(`/api/v1/likes/articles/${art.id}`, { method: "POST" });
          liked = true;
          art.likes_count = (art.likes_count || 0) + 1;
        }
        root.querySelector("#like-count").textContent = String(art.likes_count);
        root.querySelector("#like-btn").className = `btn btn-sm ${liked ? "btn-primary" : "btn-outline"}`;
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    root.querySelector("#bookmark-btn")?.addEventListener("click", async () => {
      if (!store.user) return ctx.navigate("/login");
      try {
        if (bookmarked) {
          await apiRequest(`/api/v1/bookmarks/${art.id}`, { method: "DELETE" });
          bookmarked = false;
          showToast("Removed from bookmarks", "info");
        } else {
          await apiRequest("/api/v1/bookmarks", { method: "POST", body: { article_id: art.id, note: "" } });
          bookmarked = true;
          showToast("Saved to bookmarks", "success");
        }
        const btn = root.querySelector("#bookmark-btn");
        btn.textContent = bookmarked ? "Saved" : "Bookmark";
        btn.className = `btn btn-sm ${bookmarked ? "btn-secondary" : "btn-outline"}`;
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    root.querySelector("#report-btn")?.addEventListener("click", () => {
      openModal({
        title: "Report Story",
        bodyHtml: `
          <div class="stack">
            <div class="field">
              <label for="report-reason">Reason</label>
              <select class="select" id="report-reason">
                <option value="Spam or misleading">Spam or misleading</option>
                <option value="Harassment or hate">Harassment or hate</option>
                <option value="Plagiarism or copyright">Plagiarism or copyright</option>
              </select>
            </div>
            <div class="field">
              <label for="report-details">Additional context</label>
              <textarea class="textarea" id="report-details" placeholder="Optional details..."></textarea>
            </div>
          </div>
        `,
        confirmLabel: "Submit report",
        onConfirm: async (close) => {
          try {
            await apiRequest("/api/v1/reports", {
              method: "POST",
              body: {
                target_type: "article",
                target_id: art.id,
                reason: document.getElementById("report-reason").value,
                details: document.getElementById("report-details").value,
              },
            });
            showToast("Report submitted to moderation team", "success");
            close();
          } catch (err) {
            showToast(err.message, "error");
          }
        },
      });
    });

    root.querySelector("#comment-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const input = root.querySelector("#comment-input");
      try {
        await apiRequest("/api/v1/comments", {
          method: "POST",
          body: { article_id: art.id, body: input.value.trim() },
        });
        showToast("Comment posted", "success");
        await renderArticleReadingPage(root, ctx);
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  } catch (err) {
    root.innerHTML = `<div class="reading-container page-section">${renderErrorState({
      title: "Story unavailable",
      message: err.message,
    })}</div>`;
    root.querySelector("#retry-action-btn")?.addEventListener("click", () => renderArticleReadingPage(root, ctx));
  }
}
