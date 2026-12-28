import {
  renderArticleCard,
  renderEmptyState,
  renderErrorState,
  renderSkeletonCards,
  showToast,
} from "../components/ui.js";
import { apiRequest } from "../js/api.js";
import { setUnreadCount, store } from "../js/state.js";
import { uploadToBucket } from "../js/supabase.js";
import { escapeHtml, formatDate, updatePageMeta } from "../js/utils.js";

function wireLinks(root, navigate) {
  root.querySelectorAll("a[data-link]").forEach((a) => {
    a.addEventListener("click", (e) => {
      e.preventDefault();
      navigate(a.getAttribute("href"));
    });
  });
}

export async function renderUserProfilePage(root, ctx) {
  const username = ctx.params.username || store.profile?.username;
  if (!username) {
    ctx.navigate("/login");
    return;
  }
  root.innerHTML = `<div class="container page-section">${renderSkeletonCards(2)}</div>`;

  try {
    const [profRes, artsRes] = await Promise.all([
      apiRequest(`/api/v1/profiles/${encodeURIComponent(username)}`, { auth: Boolean(store.user) }),
      apiRequest(`/api/v1/profiles/${encodeURIComponent(username)}/articles`, { auth: Boolean(store.user) }),
    ]);
    const p = profRes.profile;
    let isFollowing = Boolean(profRes.is_following);
    const isMe = store.user?.id === p.id;
    updatePageMeta({ title: `${p.display_name} (@${p.username})`, canonicalPath: `/u/${p.username}` });

    root.innerHTML = `
      <div class="container page-section">
        <div class="card row-between" style="margin-bottom:2rem;">
          <div class="row">
            ${
              p.avatar_url
                ? `<img class="avatar" style="width:4.5rem;height:4.5rem;" src="${escapeHtml(p.avatar_url)}" alt="${escapeHtml(p.display_name)}" />`
                : `<div class="avatar" style="width:4.5rem;height:4.5rem;font-size:1.4rem;">${escapeHtml((p.display_name || "U")[0].toUpperCase())}</div>`
            }
            <div>
              <h1 style="margin:0;">${escapeHtml(p.display_name)}</h1>
              <div class="muted">@${escapeHtml(p.username)} ${p.location ? `· ${escapeHtml(p.location)}` : ""}</div>
              <p style="margin:0.45rem 0 0;">${escapeHtml(p.bio || "")}</p>
              <div class="row muted" style="font-size:0.86rem;margin-top:0.5rem;">
                <a href="/u/${escapeHtml(p.username)}/network" data-link><strong>${p.followers_count || 0}</strong> followers</a>
                <a href="/u/${escapeHtml(p.username)}/network" data-link><strong>${p.following_count || 0}</strong> following</a>
              </div>
            </div>
          </div>
          <div class="row">
            ${
              isMe
                ? `<a class="btn btn-outline btn-sm" href="/profile/edit" data-link>Edit profile</a>
                   <a class="btn btn-primary btn-sm" href="/dashboard" data-link>Creator Dashboard</a>`
                : `<button class="btn ${isFollowing ? "btn-outline" : "btn-primary"} btn-sm" id="follow-toggle-btn" type="button">
                    ${isFollowing ? "Following" : "Follow"}
                  </button>`
            }
          </div>
        </div>

        <h2>Published Stories</h2>
        ${
          artsRes.items?.length
            ? `<div class="grid-3">${artsRes.items.map(renderArticleCard).join("")}</div>`
            : renderEmptyState({
                title: "No published stories yet",
                description: isMe ? "Write and publish your first story to build your audience." : "This author hasn't published any stories yet.",
                ctaLabel: isMe ? "Write Story" : "",
                ctaHref: isMe ? "/editor" : "",
              })
        }
      </div>
    `;
    wireLinks(root, ctx.navigate);

    root.querySelector("#follow-toggle-btn")?.addEventListener("click", async () => {
      if (!store.user) return ctx.navigate("/login");
      if (isFollowing) {
        await apiRequest(`/api/v1/follows/${p.id}`, { method: "DELETE" });
        isFollowing = false;
      } else {
        await apiRequest(`/api/v1/follows/${p.id}`, { method: "POST" });
        isFollowing = true;
      }
      renderUserProfilePage(root, ctx);
    });
  } catch (err) {
    root.innerHTML = `<div class="container page-section">${renderErrorState({ message: err.message })}</div>`;
  }
}

export async function renderEditProfilePage(root, ctx) {
  updatePageMeta({ title: "Edit Profile", canonicalPath: "/profile/edit" });
  const p = store.profile || {};
  root.innerHTML = `
    <div class="container page-section" style="max-width:36rem;">
      <div class="page-header"><h1>Edit Profile</h1></div>
      <form id="edit-profile-form" class="card stack">
        <div class="field">
          <label for="ep-avatar-file">Profile Avatar</label>
          <input class="input" id="ep-avatar-file" type="file" accept="image/png,image/jpeg,image/webp" />
          <input class="input" id="ep-avatar-url" placeholder="Avatar URL" value="${escapeHtml(p.avatar_url || "")}" />
        </div>
        <div class="field">
          <label for="ep-name">Display name</label>
          <input class="input" id="ep-name" required maxlength="80" value="${escapeHtml(p.display_name || "")}" />
        </div>
        <div class="field">
          <label for="ep-bio">Bio</label>
          <textarea class="textarea" id="ep-bio" maxlength="400">${escapeHtml(p.bio || "")}</textarea>
        </div>
        <div class="field">
          <label for="ep-location">Location</label>
          <input class="input" id="ep-location" maxlength="100" value="${escapeHtml(p.location || "")}" />
        </div>
        <div class="field">
          <label for="ep-website">Website URL</label>
          <input class="input" id="ep-website" type="url" placeholder="https://..." value="${escapeHtml(p.website_url || "")}" />
        </div>
        <div class="row">
          <button class="btn btn-primary" type="submit">Save changes</button>
          <a class="btn btn-outline" href="/profile" data-link>Cancel</a>
        </div>
      </form>
    </div>
  `;
  wireLinks(root, ctx.navigate);

  root.querySelector("#ep-avatar-file").addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const { publicUrl } = await uploadToBucket({ bucket: "avatars", userId: store.user.id, file });
      root.querySelector("#ep-avatar-url").value = publicUrl;
      showToast("Avatar uploaded", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  root.querySelector("#edit-profile-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await apiRequest("/api/v1/profiles/me", {
        method: "PATCH",
        body: {
          display_name: root.querySelector("#ep-name").value.trim(),
          bio: root.querySelector("#ep-bio").value.trim(),
          location: root.querySelector("#ep-location").value.trim() || null,
          website_url: root.querySelector("#ep-website").value.trim() || null,
          avatar_url: root.querySelector("#ep-avatar-url").value.trim() || null,
        },
      });
      await ctx.refreshAuth();
      showToast("Profile updated", "success");
      ctx.navigate(`/u/${store.profile.username}`);
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}

export async function renderBookmarksPage(root, ctx) {
  updatePageMeta({ title: "Bookmarks", canonicalPath: "/bookmarks" });
  root.innerHTML = `
    <div class="container page-section">
      <div class="page-header">
        <h1>Saved Bookmarks</h1>
        <p class="muted">Your private reading list.</p>
      </div>
      <div id="bookmarks-box">${renderSkeletonCards(3)}</div>
    </div>
  `;
  const box = root.querySelector("#bookmarks-box");
  try {
    const res = await apiRequest("/api/v1/bookmarks");
    const items = (res.items || []).filter((b) => b.article);
    box.innerHTML = items.length
      ? `<div class="grid-3">${items.map((b) => renderArticleCard(b.article)).join("")}</div>`
      : renderEmptyState({
          title: "No bookmarks yet",
          description: "Save stories while browsing to build your personal reference library.",
          ctaLabel: "Explore Stories",
          ctaHref: "/explore",
        });
    wireLinks(box, ctx.navigate);
  } catch (err) {
    box.innerHTML = renderErrorState({ message: err.message });
  }
}

export async function renderReadingHistoryPage(root, ctx) {
  updatePageMeta({ title: "Reading History", canonicalPath: "/history" });
  root.innerHTML = `
    <div class="container page-section">
      <div class="page-header">
        <h1>Reading History</h1>
        <p class="muted">Stories you have recently read.</p>
      </div>
      <div id="history-box">${renderSkeletonCards(3)}</div>
    </div>
  `;
  const box = root.querySelector("#history-box");
  try {
    const res = await apiRequest("/api/v1/articles/reading-history");
    const items = (res.items || []).filter((h) => h.article);
    box.innerHTML = items.length
      ? `<div class="stack">${items
          .map(
            (h) => `
          <div class="card row-between">
            <div>
              <a href="/articles/${escapeHtml(h.article.slug)}" data-link><strong>${escapeHtml(h.article.title)}</strong></a>
              <div class="muted" style="font-size:0.85rem;">Last read ${formatDate(h.last_read_at)} · ${h.progress_percent}% progress</div>
            </div>
            <a class="btn btn-outline btn-sm" href="/articles/${escapeHtml(h.article.slug)}" data-link>Resume</a>
          </div>`
          )
          .join("")}</div>`
      : renderEmptyState({
          title: "No reading history yet",
          description: "Stories you read while signed in appear here privately.",
          ctaLabel: "Browse Explore",
          ctaHref: "/explore",
        });
    wireLinks(box, ctx.navigate);
  } catch (err) {
    box.innerHTML = renderErrorState({ message: err.message });
  }
}

export async function renderFollowersFollowingPage(root, ctx) {
  updatePageMeta({ title: "Followers & Following", canonicalPath: "/network" });
  const username = ctx.params.username || store.profile?.username;
  if (!username) return ctx.navigate("/login");

  root.innerHTML = `<div class="container page-section">${renderSkeletonCards(2)}</div>`;
  try {
    const profRes = await apiRequest(`/api/v1/profiles/${encodeURIComponent(username)}`, { auth: Boolean(store.user) });
    const uid = profRes.profile.id;
    const [followersRes, followingRes] = await Promise.all([
      apiRequest(`/api/v1/follows/${uid}/followers`, { auth: false }),
      apiRequest(`/api/v1/follows/${uid}/following`, { auth: false }),
    ]);

    const renderList = (items, key) =>
      items.length
        ? items
            .map((r) => {
              const p = r[key] || {};
              return `<a class="card row" href="/u/${escapeHtml(p.username)}" data-link>
                <div class="avatar">${escapeHtml((p.display_name || "U")[0].toUpperCase())}</div>
                <div><strong>${escapeHtml(p.display_name)}</strong><div class="muted" style="font-size:0.84rem;">@${escapeHtml(p.username)}</div></div>
              </a>`;
            })
            .join("")
        : `<p class="muted">None yet.</p>`;

    root.innerHTML = `
      <div class="container page-section">
        <div class="page-header row-between">
          <div><h1>@${escapeHtml(username)}'s Network</h1></div>
          <a class="btn btn-outline btn-sm" href="/u/${escapeHtml(username)}" data-link>Back to profile</a>
        </div>
        <div class="grid-2">
          <div class="stack"><h2>Followers (${followersRes.items?.length || 0})</h2>${renderList(followersRes.items || [], "follower")}</div>
          <div class="stack"><h2>Following (${followingRes.items?.length || 0})</h2>${renderList(followingRes.items || [], "following")}</div>
        </div>
      </div>
    `;
    wireLinks(root, ctx.navigate);
  } catch (err) {
    root.innerHTML = `<div class="container page-section">${renderErrorState({ message: err.message })}</div>`;
  }
}

export async function renderNotificationsPage(root, ctx) {
  updatePageMeta({ title: "Notifications", canonicalPath: "/notifications" });
  root.innerHTML = `
    <div class="container page-section" style="max-width:46rem;">
      <div class="page-header row-between">
        <div>
          <h1>Notifications</h1>
          <p class="muted">Live updates from followers, readers, publications, and schedules.</p>
        </div>
        <button class="btn btn-outline btn-sm" id="mark-all-read-btn" type="button">Mark all read</button>
      </div>
      <div id="notifications-box">${renderSkeletonCards(2)}</div>
    </div>
  `;

  const load = async () => {
    const box = root.querySelector("#notifications-box");
    try {
      const res = await apiRequest("/api/v1/notifications");
      setUnreadCount(res.unread_count || 0);
      if (!res.items?.length) {
        box.innerHTML = renderEmptyState({
          title: "All caught up",
          description: "New likes, comments, followers, and scheduled publishing updates appear here in real time.",
        });
        return;
      }
      box.innerHTML = `<div class="stack">${res.items
        .map(
          (n) => `
        <div class="card row-between" style="${n.is_read ? "opacity:0.75;" : "border-color:var(--brand-lemon);"}">
          <div>
            <strong>${escapeHtml(n.title)}</strong>
            <p class="muted" style="margin:0.2rem 0 0;font-size:0.9rem;">${escapeHtml(n.message)}</p>
            <div class="muted" style="font-size:0.8rem;margin-top:0.25rem;">${formatDate(n.created_at)}</div>
          </div>
          <div class="row">
            ${n.action_url ? `<a class="btn btn-outline btn-sm" href="${escapeHtml(n.action_url)}" data-link>Open</a>` : ""}
            ${!n.is_read ? `<button class="btn btn-ghost btn-sm" data-read-id="${n.id}" type="button">Mark read</button>` : ""}
          </div>
        </div>`
        )
        .join("")}</div>`;
      wireLinks(box, ctx.navigate);
      box.querySelectorAll("button[data-read-id]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          await apiRequest(`/api/v1/notifications/${btn.getAttribute("data-read-id")}/read`, { method: "POST" });
          load();
        });
      });
    } catch (err) {
      box.innerHTML = renderErrorState({ message: err.message });
    }
  };

  root.querySelector("#mark-all-read-btn").addEventListener("click", async () => {
    await apiRequest("/api/v1/notifications/read-all", { method: "POST" });
    showToast("All notifications marked as read", "success");
    load();
  });

  await load();
}
