import {
  openModal,
  renderEmptyState,
  renderErrorState,
  renderSkeletonCards,
  showToast,
} from "../components/ui.js";
import { apiRequest } from "../js/api.js";
import { store } from "../js/state.js";
import { uploadToBucket } from "../js/supabase.js";
import {
  debounce,
  escapeHtml,
  formatDate,
  markdownToHtml,
  sanitizeClientHtml,
  updatePageMeta,
} from "../js/utils.js";

function wireLinks(root, navigate) {
  root.querySelectorAll("a[data-link]").forEach((a) => {
    a.addEventListener("click", (e) => {
      e.preventDefault();
      navigate(a.getAttribute("href"));
    });
  });
}

export async function renderArticleEditorPage(root, ctx) {
  updatePageMeta({ title: "Article Editor", canonicalPath: "/editor" });
  const editingId = ctx.params.id || null;
  let article = null;
  let categories = [];

  root.innerHTML = `<div class="container page-section">${renderSkeletonCards(1)}</div>`;

  try {
    const catsRes = await apiRequest("/api/v1/search/categories", { auth: false });
    categories = catsRes.items || [];
    if (editingId) {
      const res = await apiRequest(`/api/v1/articles/${editingId}`);
      article = res.article;
      article._tags = (res.tags || []).map((t) => t.name);
    }
  } catch (err) {
    root.innerHTML = `<div class="container page-section">${renderErrorState({ message: err.message })}</div>`;
    return;
  }

  const recoveryKey = `draftly_recovery_${editingId || "new"}`;
  const recoveredRaw = localStorage.getItem(recoveryKey);
  const initialTitle = article?.title || "";
  const initialSubtitle = article?.subtitle || "";
  const initialHtml = article?.content_html || "<p></p>";

  root.innerHTML = `
    <div class="container page-section">
      <div class="row-between" style="margin-bottom:1rem;">
        <div>
          <span class="badge badge-lavender" id="autosave-status">${article ? "Loaded draft" : "New draft"}</span>
          <span class="muted" id="editor-metrics" style="margin-left:0.75rem;font-size:0.88rem;">0 words · 1 min read</span>
        </div>
        <div class="row">
          <button class="btn btn-outline btn-sm" id="btn-save-version" type="button">Save snapshot</button>
          <button class="btn btn-outline btn-sm" id="btn-versions" type="button">History</button>
          <button class="btn btn-outline btn-sm" id="btn-preview" type="button">Preview</button>
          <button class="btn btn-secondary btn-sm" id="btn-schedule-modal" type="button">Schedule</button>
          <button class="btn btn-primary btn-sm" id="btn-publish-now" type="button">Publish now</button>
        </div>
      </div>

      ${
        recoveredRaw && !editingId
          ? `<div class="card row-between" style="margin-bottom:1rem;border-color:var(--brand-lemon);">
              <span>Unsaved local draft backup found.</span>
              <div class="row">
                <button class="btn btn-primary btn-sm" id="recover-yes" type="button">Restore backup</button>
                <button class="btn btn-ghost btn-sm" id="recover-no" type="button">Discard</button>
              </div>
            </div>`
          : ""
      }

      <div class="editor-shell">
        <div class="stack">
          <input class="input serif-display" id="ed-title" placeholder="Story title..." value="${escapeHtml(initialTitle)}" style="font-size:1.8rem;font-weight:700;" aria-label="Article title" />
          <input class="input" id="ed-subtitle" placeholder="Optional subtitle..." value="${escapeHtml(initialSubtitle)}" aria-label="Article subtitle" />

          <div>
            <div class="editor-toolbar" role="toolbar" aria-label="Formatting toolbar">
              <button class="btn btn-ghost btn-sm" data-cmd="formatBlock:H2" type="button">H2</button>
              <button class="btn btn-ghost btn-sm" data-cmd="formatBlock:H3" type="button">H3</button>
              <button class="btn btn-ghost btn-sm" data-cmd="bold" type="button"><strong>B</strong></button>
              <button class="btn btn-ghost btn-sm" data-cmd="italic" type="button"><em>I</em></button>
              <button class="btn btn-ghost btn-sm" data-cmd="underline" type="button"><u>U</u></button>
              <button class="btn btn-ghost btn-sm" data-cmd="insertUnorderedList" type="button">• List</button>
              <button class="btn btn-ghost btn-sm" data-cmd="insertOrderedList" type="button">1. List</button>
              <button class="btn btn-ghost btn-sm" data-cmd="formatBlock:BLOCKQUOTE" type="button">Quote</button>
              <button class="btn btn-ghost btn-sm" id="btn-insert-code" type="button">Code</button>
              <button class="btn btn-ghost btn-sm" id="btn-insert-link" type="button">Link</button>
              <button class="btn btn-ghost btn-sm" id="btn-insert-image" type="button">Image</button>
              <button class="btn btn-ghost btn-sm" id="btn-import-md" type="button">Paste Markdown</button>
              <button class="btn btn-ghost btn-sm" data-cmd="undo" type="button">Undo</button>
              <button class="btn btn-ghost btn-sm" data-cmd="redo" type="button">Redo</button>
            </div>
            <div class="editor-canvas" id="ed-canvas" contenteditable="true" aria-label="Article rich text content">${sanitizeClientHtml(initialHtml)}</div>
          </div>
        </div>

        <aside class="card stack">
          <h3 style="margin:0;">Story Settings</h3>
          <div class="field">
            <label for="ed-category">Category</label>
            <select class="select" id="ed-category">
              <option value="">Uncategorized</option>
              ${categories
                .map(
                  (c) =>
                    `<option value="${c.id}" ${article?.category_id === c.id ? "selected" : ""}>${escapeHtml(c.name)}</option>`
                )
                .join("")}
            </select>
          </div>
          <div class="field">
            <label for="ed-tags">Tags (comma-separated)</label>
            <input class="input" id="ed-tags" placeholder="ai, engineering, essays" value="${escapeHtml((article?._tags || []).join(", "))}" />
          </div>
          <div class="field">
            <label for="ed-slug">Custom URL slug</label>
            <input class="input" id="ed-slug" placeholder="auto-generated-from-title" value="${escapeHtml(article?.slug || "")}" />
          </div>
          <div class="field">
            <label for="ed-cover">Cover image</label>
            <input class="input" id="ed-cover-file" type="file" accept="image/png,image/jpeg,image/webp" />
            <input class="input" id="ed-cover" placeholder="https://..." value="${escapeHtml(article?.cover_image_url || "")}" />
          </div>
          <div class="field">
            <label for="ed-seo-desc">SEO description</label>
            <textarea class="textarea" id="ed-seo-desc" maxlength="200" style="min-height:4.5rem;">${escapeHtml(article?.seo_description || "")}</textarea>
          </div>
          <label class="row" style="font-size:0.9rem;">
            <input type="checkbox" id="ed-premium" ${article?.is_premium ? "checked" : ""} />
            Member-only story
          </label>
          ${
            article?.id
              ? `<div class="row">
                  <button class="btn btn-outline btn-sm" id="btn-unpublish" type="button">Unpublish</button>
                  <button class="btn btn-danger btn-sm" id="btn-archive" type="button">Archive</button>
                </div>`
              : ""
          }
        </aside>
      </div>
    </div>
  `;

  const titleEl = root.querySelector("#ed-title");
  const subEl = root.querySelector("#ed-subtitle");
  const canvasEl = root.querySelector("#ed-canvas");
  const statusEl = root.querySelector("#autosave-status");
  const metricsEl = root.querySelector("#editor-metrics");
  let isSaving = false;

  const updateMetrics = () => {
    const words = (canvasEl.innerText || "").trim().split(/\s+/).filter(Boolean).length;
    const mins = Math.max(1, Math.ceil(words / 225));
    metricsEl.textContent = `${words} words · ${mins} min read`;
  };
  updateMetrics();

  if (recoveredRaw && !editingId) {
    root.querySelector("#recover-yes")?.addEventListener("click", () => {
      try {
        const rec = JSON.parse(recoveredRaw);
        titleEl.value = rec.title || "";
        subEl.value = rec.subtitle || "";
        canvasEl.innerHTML = sanitizeClientHtml(rec.content_html || "");
        updateMetrics();
        showToast("Recovered local draft backup", "success");
      } catch {
        // ignore parse errors
      }
    });
    root.querySelector("#recover-no")?.addEventListener("click", () => {
      localStorage.removeItem(recoveryKey);
      showToast("Backup discarded", "info");
    });
  }

  const collectPayload = () => ({
    title: titleEl.value.trim() || "Untitled Draft",
    subtitle: subEl.value.trim(),
    content_markdown: canvasEl.innerText || "",
    content_html: sanitizeClientHtml(canvasEl.innerHTML),
    cover_image_url: root.querySelector("#ed-cover").value.trim() || null,
    category_id: root.querySelector("#ed-category").value || null,
    tags: root
      .querySelector("#ed-tags")
      .value.split(",")
      .map((t) => t.trim())
      .filter(Boolean),
    seo_description: root.querySelector("#ed-seo-desc").value.trim() || null,
    is_premium: root.querySelector("#ed-premium").checked,
  });

  const persistDraft = async ({ saveVersion = false } = {}) => {
    if (isSaving) return article;
    isSaving = true;
    statusEl.textContent = "Saving...";
    const payload = collectPayload();
    localStorage.setItem(recoveryKey, JSON.stringify(payload));
    try {
      if (!article?.id) {
        const created = await apiRequest("/api/v1/articles", { method: "POST", body: payload });
        article = created.article;
        root.querySelector("#ed-slug").value = article.slug;
        window.history.replaceState({}, "", `/editor/${article.id}`);
      } else {
        const slugVal = root.querySelector("#ed-slug").value.trim();
        const updated = await apiRequest(`/api/v1/articles/${article.id}`, {
          method: "PATCH",
          body: {
            ...payload,
            ...(slugVal ? { slug: slugVal } : {}),
            expected_updated_at: article.updated_at,
            save_version: saveVersion,
          },
        });
        article = updated.article;
      }
      statusEl.textContent = `Saved ${new Date().toLocaleTimeString()}`;
      localStorage.removeItem(recoveryKey);
      return article;
    } catch (err) {
      statusEl.textContent = err.status === 409 ? "Conflict detected" : "Autosave paused";
      showToast(err.message, "error");
      return null;
    } finally {
      isSaving = false;
    }
  };

  const debouncedSave = debounce(() => persistDraft({ saveVersion: false }), 1200);
  [titleEl, subEl, canvasEl].forEach((el) =>
    el.addEventListener("input", () => {
      updateMetrics();
      debouncedSave();
    })
  );

  root.querySelectorAll("[data-cmd]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const [cmd, arg] = btn.getAttribute("data-cmd").split(":");
      document.execCommand(cmd, false, arg || null);
      canvasEl.focus();
      debouncedSave();
    });
  });

  root.querySelector("#btn-insert-code").addEventListener("click", () => {
    document.execCommand("insertHTML", false, "<pre><code>// code here</code></pre><p></p>");
    debouncedSave();
  });

  root.querySelector("#btn-insert-link").addEventListener("click", () => {
    const url = window.prompt("Enter HTTPS URL:");
    if (url && /^https?:\/\//i.test(url)) {
      document.execCommand("createLink", false, url);
      debouncedSave();
    }
  });

  root.querySelector("#btn-insert-image").addEventListener("click", () => {
    const url = window.prompt("Enter image URL:");
    if (url && /^https?:\/\//i.test(url)) {
      document.execCommand("insertImage", false, url);
      debouncedSave();
    }
  });

  root.querySelector("#btn-import-md").addEventListener("click", () => {
    openModal({
      title: "Convert Markdown to Story",
      bodyHtml: `<textarea class="textarea" id="md-paste-box" placeholder="# Heading\n\nWrite Markdown here..."></textarea>`,
      confirmLabel: "Insert",
      onConfirm: (close) => {
        const md = document.getElementById("md-paste-box").value;
        canvasEl.innerHTML = sanitizeClientHtml(markdownToHtml(md));
        updateMetrics();
        debouncedSave();
        close();
      },
    });
  });

  root.querySelector("#ed-cover-file").addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const { publicUrl } = await uploadToBucket({
        bucket: "article-covers",
        userId: store.user.id,
        file,
      });
      root.querySelector("#ed-cover").value = publicUrl;
      showToast("Cover image uploaded", "success");
      debouncedSave();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  root.querySelector("#btn-save-version").addEventListener("click", async () => {
    const saved = await persistDraft({ saveVersion: true });
    if (saved) showToast("Version snapshot saved", "success");
  });

  root.querySelector("#btn-preview").addEventListener("click", () => {
    openModal({
      title: titleEl.value || "Article Preview",
      bodyHtml: `<div class="prose">${sanitizeClientHtml(canvasEl.innerHTML)}</div>`,
    });
  });

  root.querySelector("#btn-versions").addEventListener("click", async () => {
    if (!article?.id) return showToast("Save the draft first to view version history.", "info");
    const res = await apiRequest(`/api/v1/articles/${article.id}/versions`);
    openModal({
      title: "Version History",
      bodyHtml: res.items?.length
        ? `<div class="stack">${res.items
            .map(
              (v) => `<div class="card" style="padding:0.75rem;"><strong>v${v.version_number}</strong> · ${escapeHtml(v.change_summary)}<div class="muted" style="font-size:0.82rem;">${formatDate(v.created_at)}</div></div>`
            )
            .join("")}</div>`
        : `<p class="muted">No version snapshots yet.</p>`,
    });
  });

  root.querySelector("#btn-publish-now").addEventListener("click", async () => {
    const saved = await persistDraft({ saveVersion: true });
    if (!saved) return;
    try {
      const res = await apiRequest(`/api/v1/articles/${saved.id}/publish`, { method: "POST" });
      showToast("Story published!", "success");
      ctx.navigate(`/articles/${res.article.slug}`);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  root.querySelector("#btn-schedule-modal").addEventListener("click", async () => {
    const saved = await persistDraft({ saveVersion: true });
    if (!saved) return;
    openModal({
      title: "Schedule Publication",
      bodyHtml: `
        <div class="field">
          <label for="sched-datetime">Publish date &amp; time (local)</label>
          <input class="input" id="sched-datetime" type="datetime-local" required />
        </div>
      `,
      confirmLabel: "Schedule",
      onConfirm: async (close) => {
        const val = document.getElementById("sched-datetime").value;
        if (!val) return showToast("Choose a future date and time", "error");
        try {
          await apiRequest(`/api/v1/articles/${saved.id}/schedule`, {
            method: "POST",
            body: { scheduled_at: new Date(val).toISOString() },
          });
          showToast("Article scheduled!", "success");
          close();
          ctx.navigate("/scheduled");
        } catch (err) {
          showToast(err.message, "error");
        }
      },
    });
  });

  root.querySelector("#btn-unpublish")?.addEventListener("click", async () => {
    await apiRequest(`/api/v1/articles/${article.id}/unpublish`, { method: "POST" });
    showToast("Moved back to drafts", "info");
    ctx.navigate("/drafts");
  });

  root.querySelector("#btn-archive")?.addEventListener("click", async () => {
    await apiRequest(`/api/v1/articles/${article.id}/archive`, { method: "POST" });
    showToast("Article archived", "info");
    ctx.navigate("/dashboard");
  });
}

async function renderMyArticlesByStatus(root, ctx, { status, title, emptyTitle, emptyDesc }) {
  updatePageMeta({ title, canonicalPath: `/${status === "published" ? "published" : status === "scheduled" ? "scheduled" : "drafts"}` });
  root.innerHTML = `
    <div class="container page-section">
      <div class="page-header row-between">
        <div>
          <h1>${escapeHtml(title)}</h1>
          <p class="muted">Manage your ${escapeHtml(status)} stories.</p>
        </div>
        <a class="btn btn-primary btn-sm" href="/editor" data-link>New Story</a>
      </div>
      <div id="my-articles-box">${renderSkeletonCards(3)}</div>
    </div>
  `;
  wireLinks(root, ctx.navigate);

  const box = root.querySelector("#my-articles-box");
  try {
    const res = await apiRequest(`/api/v1/articles?mine=true&status=${status}`);
    if (!res.items?.length) {
      box.innerHTML = renderEmptyState({
        title: emptyTitle,
        description: emptyDesc,
        ctaLabel: "Open Editor",
        ctaHref: "/editor",
      });
      wireLinks(box, ctx.navigate);
      return;
    }
    box.innerHTML = `<div class="stack">${res.items
      .map(
        (a) => `
      <div class="card row-between">
        <div>
          <h3 style="margin:0 0 0.25rem;">${escapeHtml(a.title)}</h3>
          <div class="muted" style="font-size:0.86rem;">
            ${a.word_count || 0} words · Updated ${formatDate(a.updated_at)}
            ${a.scheduled_at ? ` · Scheduled for ${new Date(a.scheduled_at).toLocaleString()}` : ""}
          </div>
        </div>
        <div class="row">
          <a class="btn btn-outline btn-sm" href="/editor/${a.id}" data-link>Edit</a>
          ${a.status === "published" ? `<a class="btn btn-ghost btn-sm" href="/articles/${escapeHtml(a.slug)}" data-link>View</a>` : ""}
          <button class="btn btn-danger btn-sm" data-del-id="${a.id}" type="button">Delete</button>
        </div>
      </div>`
      )
      .join("")}</div>`;
    wireLinks(box, ctx.navigate);
    box.querySelectorAll("button[data-del-id]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await apiRequest(`/api/v1/articles/${btn.getAttribute("data-del-id")}`, { method: "DELETE" });
        showToast("Deleted", "info");
        renderMyArticlesByStatus(root, ctx, { status, title, emptyTitle, emptyDesc });
      });
    });
  } catch (err) {
    box.innerHTML = renderErrorState({ message: err.message });
  }
}

export function renderDraftsPage(root, ctx) {
  return renderMyArticlesByStatus(root, ctx, {
    status: "draft",
    title: "My Drafts",
    emptyTitle: "No drafts in progress",
    emptyDesc: "Start writing a new story and autosave will keep every word safe.",
  });
}

export function renderPublishedPage(root, ctx) {
  return renderMyArticlesByStatus(root, ctx, {
    status: "published",
    title: "Published Articles",
    emptyTitle: "No published stories yet",
    emptyDesc: "Publish your first story to share it with Draftly readers.",
  });
}

export function renderScheduledPage(root, ctx) {
  return renderMyArticlesByStatus(root, ctx, {
    status: "scheduled",
    title: "Scheduled Articles",
    emptyTitle: "No scheduled stories",
    emptyDesc: "Schedule stories in the editor to publish automatically at your chosen time.",
  });
}
