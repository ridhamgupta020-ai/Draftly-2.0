import {
  renderEmptyState,
  renderErrorState,
  renderSkeletonCards,
  showToast,
} from "../components/ui.js";
import { apiRequest } from "../js/api.js";
import { store, setTheme } from "../js/state.js";
import { supabase } from "../js/supabase.js";
import { escapeHtml, formatDate, updatePageMeta } from "../js/utils.js";

function wireLinks(root, navigate) {
  root.querySelectorAll("a[data-link]").forEach((a) => {
    a.addEventListener("click", (e) => {
      e.preventDefault();
      navigate(a.getAttribute("href"));
    });
  });
}

export async function renderSubscriptionPlansPage(root, ctx) {
  updatePageMeta({ title: "Subscription Plans", canonicalPath: "/plans" });
  root.innerHTML = `<div class="container page-section">${renderSkeletonCards(2)}</div>`;
  try {
    const res = await apiRequest("/api/v1/subscriptions/plans", { auth: false });
    root.innerHTML = `
      <div class="container page-section">
        <div class="page-header">
          <h1>Subscription Plans</h1>
          <p class="muted">${escapeHtml(res.payment_status_message)}</p>
        </div>
        <div class="grid-2">
          ${(res.plans || [])
            .map(
              (plan) => `
            <div class="card stack">
              <div class="row-between">
                <h2 style="margin:0;">${escapeHtml(plan.name)}</h2>
                <span class="badge ${plan.price_cents > 0 ? "badge-lemon" : ""}">
                  ${plan.price_cents === 0 ? "Free" : `$${(plan.price_cents / 100).toFixed(2)}/${escapeHtml(plan.billing_interval)}`}
                </span>
              </div>
              <p class="muted">${escapeHtml(plan.description)}</p>
              <ul>${(plan.features || []).map((f) => `<li>${escapeHtml(f)}</li>`).join("")}</ul>
              ${
                plan.price_cents > 0
                  ? `<button class="btn btn-outline" disabled type="button">Payment collection disabled</button>`
                  : `<a class="btn btn-primary" href="${store.user ? "/feed" : "/register"}" data-link>Included free</a>`
              }
            </div>`
            )
            .join("")}
        </div>
      </div>
    `;
    wireLinks(root, ctx.navigate);
  } catch (err) {
    root.innerHTML = `<div class="container page-section">${renderErrorState({ message: err.message })}</div>`;
  }
}

export async function renderSubscriptionManagementPage(root, ctx) {
  updatePageMeta({ title: "Subscription Management", canonicalPath: "/subscription" });
  root.innerHTML = `<div class="container page-section">${renderSkeletonCards(1)}</div>`;
  try {
    const res = await apiRequest("/api/v1/subscriptions/me");
    root.innerHTML = `
      <div class="container page-section" style="max-width:44rem;">
        <div class="page-header"><h1>Subscription Management</h1></div>
        <div class="card stack">
          <div class="row-between">
            <strong>Current Plan</strong>
            <span class="badge">${escapeHtml(res.subscription?.plan?.name || "Reader Free")}</span>
          </div>
          <p class="muted">
            ${
              res.payments_enabled
                ? "Billing portal active."
                : "Payment collection is disabled until an approved payment provider is configured. No payment credentials are collected."
            }
          </p>
          <a class="btn btn-outline btn-sm" href="/plans" data-link>Compare plans</a>
        </div>
      </div>
    `;
    wireLinks(root, ctx.navigate);
  } catch (err) {
    root.innerHTML = `<div class="container page-section">${renderErrorState({ message: err.message })}</div>`;
  }
}

export async function renderAccountSettingsPage(root, ctx) {
  updatePageMeta({ title: "Account Settings", canonicalPath: "/settings/account" });
  const s = store.settings || {};
  root.innerHTML = `
    <div class="container page-section" style="max-width:42rem;">
      <div class="page-header row-between">
        <div><h1>Account Settings</h1></div>
        <a class="btn btn-outline btn-sm" href="/settings/privacy" data-link>Privacy Settings</a>
      </div>
      <form id="acct-settings-form" class="card stack" style="margin-bottom:2rem;">
        <div class="field">
          <label for="set-theme">Theme preference</label>
          <select class="select" id="set-theme">
            <option value="dark" ${store.theme === "dark" ? "selected" : ""}>Dark</option>
            <option value="light" ${store.theme === "light" ? "selected" : ""}>Light</option>
          </select>
        </div>
        <label class="row"><input type="checkbox" id="set-email-notif" ${s.email_notifications !== false ? "checked" : ""} /> Email notifications</label>
        <label class="row"><input type="checkbox" id="set-rt-notif" ${s.realtime_notifications !== false ? "checked" : ""} /> Realtime in-app notifications</label>
        <button class="btn btn-primary" type="submit">Save preferences</button>
      </form>

      <div class="card stack" style="border-color:var(--status-danger);">
        <h2 style="margin:0;color:var(--status-danger);">Danger Zone — Delete Account</h2>
        <p class="muted">Permanently delete your account, drafts, and personal data. Type <code>DELETE MY ACCOUNT</code> to confirm.</p>
        <div class="row">
          <input class="input" id="delete-confirm-input" placeholder="DELETE MY ACCOUNT" style="flex:1;" />
          <button class="btn btn-danger btn-sm" id="delete-account-btn" type="button">Delete Account</button>
        </div>
      </div>
    </div>
  `;
  wireLinks(root, ctx.navigate);

  root.querySelector("#acct-settings-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const theme = root.querySelector("#set-theme").value;
    setTheme(theme);
    await apiRequest("/api/v1/auth/settings", {
      method: "PATCH",
      body: {
        theme_preference: theme,
        email_notifications: root.querySelector("#set-email-notif").checked,
        realtime_notifications: root.querySelector("#set-rt-notif").checked,
      },
    });
    showToast("Settings saved", "success");
  });

  root.querySelector("#delete-account-btn").addEventListener("click", async () => {
    try {
      await apiRequest("/api/v1/auth/account", {
        method: "DELETE",
        body: { confirm_phrase: root.querySelector("#delete-confirm-input").value },
      });
      await supabase.auth.signOut();
      showToast("Account deleted", "info");
      ctx.navigate("/");
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}

export async function renderPrivacySettingsPage(root, ctx) {
  updatePageMeta({ title: "Privacy Settings", canonicalPath: "/settings/privacy" });
  const s = store.settings || {};
  root.innerHTML = `
    <div class="container page-section" style="max-width:42rem;">
      <div class="page-header"><h1>Privacy Settings</h1></div>
      <form id="privacy-form" class="card stack" style="margin-bottom:2rem;">
        <div class="field">
          <label for="priv-vis">Profile visibility</label>
          <select class="select" id="priv-vis">
            <option value="public" ${s.profile_visibility === "public" ? "selected" : ""}>Public</option>
            <option value="followers" ${s.profile_visibility === "followers" ? "selected" : ""}>Followers only</option>
            <option value="private" ${s.profile_visibility === "private" ? "selected" : ""}>Private</option>
          </select>
        </div>
        <label class="row"><input type="checkbox" id="priv-history" ${s.show_reading_history !== false ? "checked" : ""} /> Track reading history</label>
        <label class="row"><input type="checkbox" id="priv-mentions" ${s.allow_direct_mentions !== false ? "checked" : ""} /> Allow mentions</label>
        <button class="btn btn-primary" type="submit">Save privacy settings</button>
      </form>
      <div class="card stack">
        <h2 style="margin:0;">Blocked Users</h2>
        <div id="blocked-list">Loading...</div>
      </div>
    </div>
  `;

  root.querySelector("#privacy-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    await apiRequest("/api/v1/auth/settings", {
      method: "PATCH",
      body: {
        profile_visibility: root.querySelector("#priv-vis").value,
        show_reading_history: root.querySelector("#priv-history").checked,
        allow_direct_mentions: root.querySelector("#priv-mentions").checked,
      },
    });
    showToast("Privacy settings updated", "success");
  });

  try {
    const res = await apiRequest("/api/v1/profiles/blocks/list");
    const box = root.querySelector("#blocked-list");
    box.innerHTML = res.items?.length
      ? res.items
          .map(
            (b) => `<div class="row-between"><span>@${escapeHtml(b.blocked?.username || b.blocked_id)}</span><button class="btn btn-outline btn-sm" data-unblock="${b.blocked_id}">Unblock</button></div>`
          )
          .join("")
      : `<p class="muted">You haven't blocked any users.</p>`;
    box.querySelectorAll("button[data-unblock]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await apiRequest(`/api/v1/profiles/blocks/${btn.getAttribute("data-unblock")}`, { method: "DELETE" });
        renderPrivacySettingsPage(root, ctx);
      });
    });
  } catch (err) {
    root.querySelector("#blocked-list").textContent = err.message;
  }
}

export async function renderAdminDashboardPage(root, ctx) {
  updatePageMeta({ title: "Admin Dashboard", canonicalPath: "/admin" });
  root.innerHTML = `<div class="container page-section">${renderSkeletonCards(2)}</div>`;
  try {
    const data = await apiRequest("/api/v1/admin/overview");
    root.innerHTML = `
      <div class="container page-section">
        <div class="page-header row-between">
          <div>
            <h1>Admin Dashboard</h1>
            <p class="muted">Protected platform operations &amp; moderation.</p>
          </div>
          <div class="row">
            <a class="btn btn-outline btn-sm" href="/admin/users" data-link>User Management</a>
            <a class="btn btn-outline btn-sm" href="/admin/moderation" data-link>Content Moderation</a>
            <a class="btn btn-outline btn-sm" href="/admin/reports" data-link>Reports Queue</a>
          </div>
        </div>
        <div class="grid-4">
          <div class="stat-tile"><div class="muted">Total Users</div><div class="stat-value">${data.users.total}</div></div>
          <div class="stat-tile"><div class="muted">Published Articles</div><div class="stat-value">${data.articles.published}</div></div>
          <div class="stat-tile"><div class="muted">Published Videos</div><div class="stat-value">${data.videos.published}</div></div>
          <div class="stat-tile"><div class="muted">Open Reports</div><div class="stat-value">${data.reports.open}</div></div>
        </div>
      </div>
    `;
    wireLinks(root, ctx.navigate);
  } catch (err) {
    root.innerHTML = `<div class="container page-section">${renderErrorState({ title: "Admin Access Restricted", message: err.message })}</div>`;
  }
}

export async function renderAdminUsersPage(root, ctx) {
  updatePageMeta({ title: "User Management", canonicalPath: "/admin/users" });
  root.innerHTML = `<div class="container page-section">${renderSkeletonCards(2)}</div>`;
  try {
    const res = await apiRequest("/api/v1/admin/users");
    root.innerHTML = `
      <div class="container page-section">
        <div class="page-header row-between">
          <h1>User Management</h1>
          <a class="btn btn-outline btn-sm" href="/admin" data-link>← Admin Home</a>
        </div>
        <div class="card">
          <table class="data-table">
            <thead><tr><th>User</th><th>Roles</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>
              ${(res.items || [])
                .map(
                  (u) => `<tr>
                  <td><strong>${escapeHtml(u.display_name)}</strong><div class="muted">@${escapeHtml(u.username)}</div></td>
                  <td>${(u.roles || []).map((r) => `<span class="badge">${escapeHtml(r)}</span>`).join(" ")}</td>
                  <td>${u.is_suspended ? '<span class="badge">Suspended</span>' : "Active"}</td>
                  <td>
                    <button class="btn btn-outline btn-sm" data-suspend="${u.id}" data-cur="${u.is_suspended}">
                      ${u.is_suspended ? "Unsuspend" : "Suspend"}
                    </button>
                  </td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;
    wireLinks(root, ctx.navigate);
    root.querySelectorAll("button[data-suspend]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const uid = btn.getAttribute("data-suspend");
        const cur = btn.getAttribute("data-cur") === "true";
        try {
          await apiRequest(`/api/v1/admin/users/${uid}/suspend`, {
            method: "POST",
            body: { is_suspended: !cur, reason: "Admin action" },
          });
          showToast("User status updated", "success");
          renderAdminUsersPage(root, ctx);
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });
  } catch (err) {
    root.innerHTML = `<div class="container page-section">${renderErrorState({ message: err.message })}</div>`;
  }
}

export async function renderAdminModerationPage(root, ctx) {
  updatePageMeta({ title: "Content Moderation", canonicalPath: "/admin/moderation" });
  root.innerHTML = `
    <div class="container page-section">
      <div class="page-header row-between">
        <h1>Content Moderation</h1>
        <a class="btn btn-outline btn-sm" href="/admin" data-link>← Admin Home</a>
      </div>
      <div id="mod-logs-box">${renderSkeletonCards(1)}</div>
    </div>
  `;
  wireLinks(root, ctx.navigate);
  try {
    const res = await apiRequest("/api/v1/admin/audit-logs");
    root.querySelector("#mod-logs-box").innerHTML = res.items?.length
      ? `<div class="card"><table class="data-table"><thead><tr><th>Event</th><th>Resource</th><th>Date</th></tr></thead><tbody>
        ${res.items.map((l) => `<tr><td>${escapeHtml(l.event_type)}</td><td>${escapeHtml(l.resource_type)}:${escapeHtml(l.resource_id || "")}</td><td>${formatDate(l.created_at)}</td></tr>`).join("")}
      </tbody></table></div>`
      : renderEmptyState({ title: "No audit logs yet", description: "Administrative and moderation actions will be recorded here." });
  } catch (err) {
    root.querySelector("#mod-logs-box").innerHTML = renderErrorState({ message: err.message });
  }
}

export async function renderAdminReportsPage(root, ctx) {
  updatePageMeta({ title: "Reports Management", canonicalPath: "/admin/reports" });
  root.innerHTML = `<div class="container page-section">${renderSkeletonCards(2)}</div>`;
  try {
    const res = await apiRequest("/api/v1/admin/reports?status_filter=all");
    root.innerHTML = `
      <div class="container page-section">
        <div class="page-header row-between">
          <h1>Reports Management</h1>
          <a class="btn btn-outline btn-sm" href="/admin" data-link>← Admin Home</a>
        </div>
        ${
          res.items?.length
            ? `<div class="stack">${res.items
                .map(
                  (r) => `<div class="card row-between">
                  <div>
                    <span class="badge">${escapeHtml(r.status)}</span>
                    <strong>${escapeHtml(r.target_type)}: ${escapeHtml(r.reason)}</strong>
                    <p class="muted" style="margin:0.25rem 0 0;">${escapeHtml(r.details || "")}</p>
                  </div>
                  ${
                    r.status === "open"
                      ? `<button class="btn btn-primary btn-sm" data-resolve="${r.id}" data-type="${r.target_type}" data-target="${r.target_id}">Resolve</button>`
                      : ""
                  }
                </div>`
                )
                .join("")}</div>`
            : renderEmptyState({ title: "No reports in queue", description: "Community content reports will appear here for review." })
        }
      </div>
    `;
    wireLinks(root, ctx.navigate);
    root.querySelectorAll("button[data-resolve]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await apiRequest("/api/v1/admin/moderation/actions", {
          method: "POST",
          body: {
            target_type: btn.getAttribute("data-type"),
            target_id: btn.getAttribute("data-target"),
            action: "mark_reviewed",
            report_id: btn.getAttribute("data-resolve"),
            report_status: "resolved",
          },
        });
        showToast("Report resolved", "success");
        renderAdminReportsPage(root, ctx);
      });
    });
  } catch (err) {
    root.innerHTML = `<div class="container page-section">${renderErrorState({ message: err.message })}</div>`;
  }
}
