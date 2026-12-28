import {
  renderEmptyState,
  renderErrorState,
  renderSkeletonCards,
  showToast,
} from "../components/ui.js";
import { apiRequest } from "../js/api.js";
import { CONFIG } from "../js/config.js";
import { store } from "../js/state.js";
import { supabase, uploadToBucket } from "../js/supabase.js";
import { escapeHtml, formatDate, updatePageMeta } from "../js/utils.js";

function wireLinks(root, navigate) {
  root.querySelectorAll("a[data-link]").forEach((a) => {
    a.addEventListener("click", (e) => {
      e.preventDefault();
      navigate(a.getAttribute("href"));
    });
  });
}

export async function renderCreatorDashboardPage(root, ctx) {
  updatePageMeta({ title: "Creator Dashboard", canonicalPath: "/dashboard" });
  root.innerHTML = `<div class="container page-section">${renderSkeletonCards(3)}</div>`;

  try {
    const data = await apiRequest("/api/v1/analytics/creator?period=monthly");
    const m = data.measured || {};
    root.innerHTML = `
      <div class="container page-section">
        <div class="page-header row-between">
          <div>
            <h1>Creator Dashboard</h1>
            <p class="muted">Draft it. Publish it. Grow it.</p>
          </div>
          <div class="row">
            <a class="btn btn-primary btn-sm" href="/editor" data-link>New Article</a>
            <a class="btn btn-secondary btn-sm" href="/studio" data-link>Video Studio</a>
            <a class="btn btn-outline btn-sm" href="/ai-assistant" data-link>AI Assistant</a>
          </div>
        </div>

        <div class="grid-4" style="margin-bottom:2rem;">
          <div class="stat-tile"><div class="muted">Published</div><div class="stat-value">${m.published_articles ?? 0}</div></div>
          <div class="stat-tile"><div class="muted">Drafts</div><div class="stat-value">${m.draft_articles ?? 0}</div></div>
          <div class="stat-tile"><div class="muted">Scheduled</div><div class="stat-value">${m.scheduled_articles ?? 0}</div></div>
          <div class="stat-tile"><div class="muted">Total Views</div><div class="stat-value">${m.article_views ?? 0}</div></div>
        </div>

        <div class="grid-3">
          <a class="card" href="/drafts" data-link><h3>My Drafts</h3><p class="muted">Continue editing unfinished drafts.</p></a>
          <a class="card" href="/published" data-link><h3>Published Articles</h3><p class="muted">Review live stories and updates.</p></a>
          <a class="card" href="/scheduled" data-link><h3>Scheduled Queue</h3><p class="muted">Manage upcoming automatic releases.</p></a>
          <a class="card" href="/analytics" data-link><h3>Detailed Analytics</h3><p class="muted">Measured vs estimated reader trends.</p></a>
          <a class="card" href="/publications/manage" data-link><h3>Publications</h3><p class="muted">Manage editorial teams and submissions.</p></a>
          <a class="card" href="/bookmarks" data-link><h3>Bookmarks &amp; History</h3><p class="muted">Review saved research and reads.</p></a>
        </div>
      </div>
    `;
    wireLinks(root, ctx.navigate);
  } catch (err) {
    root.innerHTML = `<div class="container page-section">${renderErrorState({ message: err.message })}</div>`;
  }
}

export async function renderCreatorAnalyticsPage(root, ctx) {
  updatePageMeta({ title: "Creator Analytics", canonicalPath: "/analytics" });
  let period = "monthly";

  root.innerHTML = `
    <div class="container page-section">
      <div class="page-header row-between">
        <div>
          <h1>Creator Analytics</h1>
          <p class="muted">Measured database metrics separated clearly from session estimates.</p>
        </div>
        <select class="select" id="analytics-period" style="width:auto;" aria-label="Timeframe filter">
          <option value="daily">Last 24 hours</option>
          <option value="weekly">Last 7 days</option>
          <option value="monthly" selected>Last 30 days</option>
          <option value="yearly">Last 12 months</option>
        </select>
      </div>
      <div id="analytics-body">${renderSkeletonCards(3)}</div>
    </div>
  `;

  const load = async () => {
    const body = root.querySelector("#analytics-body");
    body.innerHTML = renderSkeletonCards(3);
    try {
      const data = await apiRequest(`/api/v1/analytics/creator?period=${period}`);
      const m = data.measured || {};
      const est = data.estimates || {};
      body.innerHTML = `
        <h2 style="margin-top:0;">Measured Counters</h2>
        <div class="grid-4" style="margin-bottom:1.5rem;">
          <div class="stat-tile"><div class="muted">Article Views</div><div class="stat-value">${m.article_views ?? 0}</div></div>
          <div class="stat-tile"><div class="muted">Likes</div><div class="stat-value">${m.likes ?? 0}</div></div>
          <div class="stat-tile"><div class="muted">Comments</div><div class="stat-value">${m.comments ?? 0}</div></div>
          <div class="stat-tile"><div class="muted">Followers</div><div class="stat-value">${m.followers ?? 0}</div></div>
        </div>

        <h2>Estimated Metrics (${escapeHtml(period)})</h2>
        <div class="grid-3" style="margin-bottom:0.5rem;">
          <div class="stat-tile"><div class="muted">Est. Unique Readers</div><div class="stat-value">${est.unique_readers_in_period ?? 0}</div></div>
          <div class="stat-tile"><div class="muted">Est. Avg Read Time</div><div class="stat-value">${est.avg_read_seconds_in_period ?? 0}s</div></div>
          <div class="stat-tile"><div class="muted">Engagement Rate</div><div class="stat-value">${est.engagement_rate_percent ?? 0}%</div></div>
        </div>
        <p class="muted" style="font-size:0.85rem;margin-bottom:2rem;">${escapeHtml(est.note || "")}</p>

        <h2>Top-Performing Articles</h2>
        ${
          data.top_articles?.length
            ? `<div class="card"><table class="data-table"><thead><tr><th>Title</th><th>Status</th><th>Views</th><th>Likes</th><th>Comments</th></tr></thead><tbody>
              ${data.top_articles
                .map(
                  (a) => `<tr>
                  <td><a href="/articles/${escapeHtml(a.slug)}" data-link>${escapeHtml(a.title)}</a></td>
                  <td><span class="badge">${escapeHtml(a.status)}</span></td>
                  <td>${a.views_count || 0}</td>
                  <td>${a.likes_count || 0}</td>
                  <td>${a.comments_count || 0}</td>
                </tr>`
                )
                .join("")}
            </tbody></table></div>`
            : renderEmptyState({ title: "No article data yet", description: "Publish articles to track performance over time." })
        }
      `;
      wireLinks(body, ctx.navigate);
    } catch (err) {
      body.innerHTML = renderErrorState({ message: err.message });
    }
  };

  root.querySelector("#analytics-period").addEventListener("change", (e) => {
    period = e.target.value;
    load();
  });
  await load();
}

export async function renderAIAssistantPage(root) {
  updatePageMeta({ title: "AI Writing Assistant", canonicalPath: "/ai-assistant" });
  root.innerHTML = `
    <div class="container page-section" style="max-width:52rem;">
      <div class="page-header">
        <h1>AI Writing Assistant</h1>
        <p class="muted">Brainstorm ideas, craft headlines, improve grammar, or generate SEO summaries.</p>
      </div>
      <div id="ai-status-banner" class="card" style="margin-bottom:1.25rem;">Checking server AI configuration...</div>
      <form id="ai-form" class="card stack">
        <div class="grid-2">
          <div class="field">
            <label for="ai-action">Task</label>
            <select class="select" id="ai-action">
              <option value="ideas">Generate article ideas</option>
              <option value="titles">Generate headlines</option>
              <option value="outline">Create outline</option>
              <option value="grammar">Improve grammar</option>
              <option value="rewrite">Rewrite text</option>
              <option value="summarize">Summarize article</option>
              <option value="expand">Expand paragraph</option>
              <option value="tone">Change writing tone</option>
              <option value="seo">Generate SEO description</option>
              <option value="tags">Suggest tags</option>
              <option value="captions">Social sharing captions</option>
            </select>
          </div>
          <div class="field">
            <label for="ai-tone">Target tone</label>
            <select class="select" id="ai-tone">
              <option value="editorial">Editorial</option>
              <option value="analytical">Analytical</option>
              <option value="conversational">Conversational</option>
              <option value="concise">Concise</option>
            </select>
          </div>
        </div>
        <div class="field">
          <label for="ai-input">Topic or draft passage</label>
          <textarea class="textarea" id="ai-input" required placeholder="Paste a paragraph, draft, or topic idea..."></textarea>
        </div>
        <div class="row">
          <button class="btn btn-primary" id="ai-run-btn" type="submit">Generate suggestion</button>
        </div>
      </form>
      <div id="ai-output-card" class="card stack" style="margin-top:1.25rem;display:none;">
        <div class="row-between">
          <strong>Suggestion</strong>
          <button class="btn btn-outline btn-sm" id="ai-copy-btn" type="button">Copy output</button>
        </div>
        <pre id="ai-output-text" style="white-space:pre-wrap;margin:0;font-family:var(--font-sans);"></pre>
      </div>
    </div>
  `;

  const banner = root.querySelector("#ai-status-banner");
  try {
    const status = await apiRequest("/api/v1/ai/status", { auth: false });
    banner.innerHTML = status.enabled
      ? `<span class="badge badge-lemon">Active</span> Connected to server provider <strong>${escapeHtml(status.provider)}</strong>.`
      : `<span class="badge">Disabled</span> No server-side AI API key is configured. Set <code>AI_PROVIDER</code> and <code>AI_API_KEY</code> on the backend to enable live generation.`;
  } catch (err) {
    banner.textContent = err.message;
  }

  root.querySelector("#ai-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = root.querySelector("#ai-run-btn");
    btn.disabled = true;
    btn.textContent = "Generating...";
    try {
      const res = await apiRequest("/api/v1/ai/assist", {
        method: "POST",
        body: {
          action_type: root.querySelector("#ai-action").value,
          tone: root.querySelector("#ai-tone").value,
          text: root.querySelector("#ai-input").value.trim(),
        },
      });
      root.querySelector("#ai-output-card").style.display = "grid";
      root.querySelector("#ai-output-text").textContent = res.output;
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = "Generate suggestion";
    }
  });

  root.querySelector("#ai-copy-btn").addEventListener("click", async () => {
    await navigator.clipboard?.writeText(root.querySelector("#ai-output-text").textContent);
    showToast("Copied to clipboard", "success");
  });
}

export async function renderPublicationsPage(root, ctx) {
  updatePageMeta({ title: "Publications", canonicalPath: "/publications" });
  root.innerHTML = `
    <div class="container page-section">
      <div class="page-header row-between">
        <div>
          <h1>Publications</h1>
          <p class="muted">Independent magazines, engineering blogs, and collective newsletters.</p>
        </div>
        ${store.user ? `<a class="btn btn-primary btn-sm" href="/publications/manage" data-link>Create / Manage Publication</a>` : ""}
      </div>
      <div id="pubs-grid">${renderSkeletonCards(3)}</div>
    </div>
  `;
  wireLinks(root, ctx.navigate);

  const box = root.querySelector("#pubs-grid");
  try {
    const res = await apiRequest("/api/v1/publications", { auth: false });
    box.innerHTML = res.items?.length
      ? `<div class="grid-3">${res.items
          .map(
            (p) => `
          <a class="card stack" href="/publications/${escapeHtml(p.slug)}" data-link>
            <h3 style="margin:0;">${escapeHtml(p.name)}</h3>
            <p class="muted" style="margin:0;">${escapeHtml(p.tagline || p.description || "")}</p>
            <span class="muted" style="font-size:0.84rem;">${p.followers_count || 0} followers</span>
          </a>`
          )
          .join("")}</div>`
      : renderEmptyState({
          title: "No publications yet",
          description: "Start a publication to collaborate with writers and editors.",
          ctaLabel: "Create Publication",
          ctaHref: "/publications/manage",
        });
    wireLinks(box, ctx.navigate);
  } catch (err) {
    box.innerHTML = renderErrorState({ message: err.message });
  }
}

export async function renderPublicationDetailOrManagePage(root, ctx) {
  const slug = ctx.params.slug;
  if (!slug || slug === "manage") {
    updatePageMeta({ title: "Manage Publications", canonicalPath: "/publications/manage" });
    root.innerHTML = `
      <div class="container page-section" style="max-width:44rem;">
        <div class="page-header"><h1>Create Publication</h1></div>
        <form id="create-pub-form" class="card stack">
          <div class="field"><label for="pub-name">Publication Name</label><input class="input" id="pub-name" required minlength="2" maxlength="100" /></div>
          <div class="field"><label for="pub-tagline">Tagline</label><input class="input" id="pub-tagline" maxlength="180" /></div>
          <div class="field"><label for="pub-desc">Description</label><textarea class="textarea" id="pub-desc" maxlength="2000"></textarea></div>
          <button class="btn btn-primary" type="submit">Create publication</button>
        </form>
      </div>
    `;
    root.querySelector("#create-pub-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const res = await apiRequest("/api/v1/publications", {
          method: "POST",
          body: {
            name: root.querySelector("#pub-name").value.trim(),
            tagline: root.querySelector("#pub-tagline").value.trim(),
            description: root.querySelector("#pub-desc").value.trim(),
          },
        });
        showToast("Publication created!", "success");
        ctx.navigate(`/publications/${res.publication.slug}`);
      } catch (err) {
        showToast(err.message, "error");
      }
    });
    return;
  }

  root.innerHTML = `<div class="container page-section">${renderSkeletonCards(2)}</div>`;
  try {
    const res = await apiRequest(`/api/v1/publications/${encodeURIComponent(slug)}`, { auth: Boolean(store.user) });
    const pub = res.publication;
    updatePageMeta({ title: pub.name, canonicalPath: `/publications/${pub.slug}` });
    root.innerHTML = `
      <div class="container page-section">
        <div class="card row-between" style="margin-bottom:2rem;">
          <div>
            <span class="badge badge-lavender">Publication</span>
            <h1 style="margin:0.4rem 0 0.25rem;">${escapeHtml(pub.name)}</h1>
            <p class="muted" style="margin:0;">${escapeHtml(pub.tagline || pub.description || "")}</p>
          </div>
          ${store.user ? `<button class="btn btn-primary btn-sm" id="follow-pub-btn" type="button">Follow Publication</button>` : ""}
        </div>
        <h2>Approved Issues &amp; Stories</h2>
        ${
          res.articles?.length
            ? `<div class="grid-3">${res.articles
                .filter((s) => s.article)
                .map(
                  (s) => `<a class="card" href="/articles/${escapeHtml(s.article.slug)}" data-link><h3>${escapeHtml(s.article.title)}</h3><p class="muted">${escapeHtml(s.article.subtitle || "")}</p></a>`
                )
                .join("")}</div>`
            : renderEmptyState({ title: "No published issues yet", description: "Stories approved by publication editors will appear here." })
        }
      </div>
    `;
    wireLinks(root, ctx.navigate);
    root.querySelector("#follow-pub-btn")?.addEventListener("click", async () => {
      await apiRequest(`/api/v1/publications/${pub.id}/follow`, { method: "POST" });
      showToast(`Following ${pub.name}`, "success");
    });
  } catch (err) {
    root.innerHTML = `<div class="container page-section">${renderErrorState({ message: err.message })}</div>`;
  }
}

export async function renderVideoStudioPage(root, ctx) {
  updatePageMeta({ title: "Video Creator Studio", canonicalPath: "/studio" });
  root.innerHTML = `
    <div class="container page-section">
      <div class="page-header">
        <h1>Video Creator Studio</h1>
        <p class="muted">Upload MP4/WebM videos or record from your camera. Direct browser playback via signed Supabase Storage URLs.</p>
      </div>
      <div class="grid-2" style="margin-bottom:2rem;">
        <form id="video-upload-form" class="card stack">
          <h2 style="margin:0;">Upload or Record Video</h2>
          <div class="field"><label for="vid-title">Title</label><input class="input" id="vid-title" required maxlength="200" /></div>
          <div class="field"><label for="vid-desc">Description</label><textarea class="textarea" id="vid-desc" style="min-height:4.5rem;"></textarea></div>
          <div class="field"><label for="vid-tags">Tags (comma-separated)</label><input class="input" id="vid-tags" placeholder="tutorial, behind-the-scenes" /></div>
          <div class="field"><label for="vid-file">Video file (MP4 / WebM / MOV, max 250 MB)</label><input class="input" id="vid-file" type="file" accept="video/mp4,video/webm,video/quicktime" /></div>
          <div class="row">
            <button class="btn btn-outline btn-sm" id="btn-record-toggle" type="button">Record with Camera</button>
            <button class="btn btn-primary" id="btn-vid-save" type="submit">Save &amp; Upload Video</button>
          </div>
          <video id="studio-preview" controls style="display:none;border-radius:var(--radius-sm);width:100%;"></video>
        </form>
        <div class="card stack">
          <h2 style="margin:0;">Creator Video Library</h2>
          <div id="studio-library">${renderSkeletonCards(1)}</div>
        </div>
      </div>
    </div>
  `;

  let recordedBlob = null;
  let mediaRecorder = null;
  let stream = null;
  const preview = root.querySelector("#studio-preview");
  const recordBtn = root.querySelector("#btn-record-toggle");

  recordBtn.addEventListener("click", async () => {
    if (mediaRecorder && mediaRecorder.state === "recording") {
      mediaRecorder.stop();
      recordBtn.textContent = "Record with Camera";
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      return showToast("Camera recording is not supported in this browser.", "error");
    }
    try {
      stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: true });
      const chunks = [];
      mediaRecorder = new MediaRecorder(stream);
      mediaRecorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunks.push(e.data);
      };
      mediaRecorder.onstop = () => {
        recordedBlob = new Blob(chunks, { type: "video/webm" });
        preview.src = URL.createObjectURL(recordedBlob);
        preview.style.display = "block";
        stream.getTracks().forEach((t) => t.stop());
        showToast("Recording captured — ready to upload!", "success");
      };
      preview.srcObject = stream;
      preview.muted = true;
      preview.style.display = "block";
      preview.play().catch(() => {});
      mediaRecorder.start();
      recordBtn.textContent = "Stop Recording";
    } catch (err) {
      showToast(`Camera/microphone permission denied: ${err.message}`, "error");
    }
  });

  const loadLibrary = async () => {
    const lib = root.querySelector("#studio-library");
    try {
      const res = await apiRequest("/api/v1/videos?mine=true");
      lib.innerHTML = res.items?.length
        ? `<div class="stack">${res.items
            .map(
              (v) => `
            <div class="card row-between" style="padding:0.9rem;">
              <div>
                <a href="/videos/${escapeHtml(v.slug)}" data-link><strong>${escapeHtml(v.title)}</strong></a>
                <div class="muted" style="font-size:0.84rem;">${escapeHtml(v.status)} · ${v.views_count || 0} views</div>
              </div>
              <div class="row">
                <button class="btn btn-outline btn-sm" data-pub-vid="${v.id}" data-status="${v.status}" type="button">
                  ${v.status === "published" ? "Unpublish" : "Publish"}
                </button>
              </div>
            </div>`
            )
            .join("")}</div>`
        : renderEmptyState({ title: "No videos yet", description: "Upload or record your first creator video." });
      wireLinks(lib, ctx.navigate);
      lib.querySelectorAll("button[data-pub-vid]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const vid = btn.getAttribute("data-pub-vid");
          const isPub = btn.getAttribute("data-status") === "published";
          await apiRequest(`/api/v1/videos/${vid}/${isPub ? "unpublish" : "publish"}`, { method: "POST" });
          showToast(isPub ? "Video unpublished" : "Video published!", "success");
          loadLibrary();
        });
      });
    } catch (err) {
      lib.innerHTML = renderErrorState({ message: err.message });
    }
  };

  root.querySelector("#video-upload-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fileInput = root.querySelector("#vid-file").files?.[0];
    const fileToUpload =
      fileInput || (recordedBlob ? new File([recordedBlob], "recording.webm", { type: "video/webm" }) : null);
    if (fileToUpload && fileToUpload.size > CONFIG.MAX_VIDEO_BYTES) {
      return showToast("Video exceeds 250 MB limit.", "error");
    }

    try {
      const created = await apiRequest("/api/v1/videos", {
        method: "POST",
        body: {
          title: root.querySelector("#vid-title").value.trim(),
          description: root.querySelector("#vid-desc").value.trim(),
          tags: root
            .querySelector("#vid-tags")
            .value.split(",")
            .map((t) => t.trim())
            .filter(Boolean),
        },
      });
      const video = created.video;
      if (fileToUpload) {
        const up = await apiRequest(`/api/v1/videos/${video.id}/upload-url`, {
          method: "POST",
          body: {
            filename: fileToUpload.name,
            mime_type: fileToUpload.type || "video/mp4",
            file_size_bytes: fileToUpload.size,
          },
        });
        if (up.upload?.token) {
          await supabase.storage.from("videos").uploadToSignedUrl(up.storage_path, up.upload.token, fileToUpload);
        } else {
          await uploadToBucket({ bucket: "videos", userId: store.user.id, file: fileToUpload, folder: video.id });
        }
      }
      showToast("Video saved to Studio!", "success");
      loadLibrary();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  await loadLibrary();
}

export async function renderVideoDetailsPage(root, ctx) {
  const slug = ctx.params.slug;
  root.innerHTML = `<div class="container page-section">${renderSkeletonCards(1)}</div>`;
  try {
    const res = await apiRequest(`/api/v1/videos/${encodeURIComponent(slug)}`, { auth: Boolean(store.user) });
    const v = res.video;
    updatePageMeta({ title: v.title, canonicalPath: `/videos/${v.slug}` });
    const commentsRes = await apiRequest(`/api/v1/videos/${v.id}/comments`, { auth: false });
    root.innerHTML = `
      <div class="container page-section" style="max-width:56rem;">
        <div class="card stack">
          ${
            res.playback_url
              ? `<video controls src="${escapeHtml(res.playback_url)}" style="width:100%;border-radius:var(--radius-sm);background:#000;"></video>`
              : `<div class="empty-state"><p class="muted">No playable video stream attached or signed playback unavailable.</p></div>`
          }
          <h1 style="margin:0;">${escapeHtml(v.title)}</h1>
          <div class="row-between muted" style="font-size:0.88rem;">
            <span>By ${escapeHtml(v.creator?.display_name || v.creator?.username || "Creator")} · ${formatDate(v.published_at || v.created_at)}</span>
            <button class="btn btn-outline btn-sm" id="vid-like-btn" type="button">♥ ${v.likes_count || 0}</button>
          </div>
          <p>${escapeHtml(v.description || "")}</p>
        </div>
        <div class="card stack" style="margin-top:1.5rem;">
          <h2 style="margin:0;">Comments (${commentsRes.items?.length || 0})</h2>
          ${
            store.user
              ? `<form id="vid-comment-form" class="row"><input class="input" id="vid-comment-input" required placeholder="Add a comment..." style="flex:1;" /><button class="btn btn-primary btn-sm" type="submit">Post</button></form>`
              : `<p class="muted">Sign in to comment.</p>`
          }
          <div class="stack">
            ${(commentsRes.items || [])
              .map((c) => `<div><strong>${escapeHtml(c.author?.display_name || "User")}</strong>: ${escapeHtml(c.body)}</div>`)
              .join("")}
          </div>
        </div>
      </div>
    `;
    root.querySelector("#vid-like-btn")?.addEventListener("click", async () => {
      if (!store.user) return ctx.navigate("/login");
      await apiRequest(`/api/v1/videos/${v.id}/like`, { method: "POST" });
      showToast("Liked video", "success");
      renderVideoDetailsPage(root, ctx);
    });
    root.querySelector("#vid-comment-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      await apiRequest(`/api/v1/videos/${v.id}/comments`, {
        method: "POST",
        body: { body: root.querySelector("#vid-comment-input").value.trim() },
      });
      renderVideoDetailsPage(root, ctx);
    });
  } catch (err) {
    root.innerHTML = `<div class="container page-section">${renderErrorState({ message: err.message })}</div>`;
  }
}
