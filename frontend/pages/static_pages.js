import { showToast } from "../components/ui.js";
import { CONFIG } from "../js/config.js";
import { escapeHtml, updatePageMeta } from "../js/utils.js";

function wireLinks(root, navigate) {
  root.querySelectorAll("a[data-link]").forEach((a) => {
    a.addEventListener("click", (e) => {
      e.preventDefault();
      navigate(a.getAttribute("href"));
    });
  });
}

export function renderHelpCenterPage(root, ctx) {
  updatePageMeta({ title: "Help Center", canonicalPath: "/help" });
  root.innerHTML = `
    <div class="container page-section" style="max-width:48rem;">
      <div class="page-header"><h1>Help Center</h1><p class="muted">Guides for readers, writers, publication editors, and video creators.</p></div>
      <div class="stack">
        <div class="card"><h3>Writing &amp; Scheduling</h3><p class="muted">Drafts autosave continuously with version snapshots. Scheduled articles remain private until their scheduled UTC timestamp.</p></div>
        <div class="card"><h3>Publications</h3><p class="muted">Create a publication, invite writers or editors, and review submitted drafts before publishing.</p></div>
        <div class="card"><h3>Account &amp; Privacy</h3><p class="muted">Manage profile visibility, blocked users, notification preferences, or account deletion from Settings.</p></div>
      </div>
    </div>
  `;
  wireLinks(root, ctx.navigate);
}

export function renderAboutPage(root, ctx) {
  updatePageMeta({ title: "About Draftly", canonicalPath: "/about" });
  root.innerHTML = `
    <div class="container page-section" style="max-width:48rem;">
      <div class="page-header"><h1>About ${CONFIG.APP_NAME}</h1><p class="muted">${CONFIG.TAGLINE}</p></div>
      <div class="card stack">
        <p>Draftly 2.0 is a fresh, full-stack digital publishing and creator platform built for independent writers, technical publications, and video storytellers.</p>
        <p>Powered by Supabase PostgreSQL with Row Level Security, FastAPI, and modern web standards.</p>
        <div class="row"><a class="btn btn-primary" href="/explore" data-link>Explore Stories</a><a class="btn btn-outline" href="/contact" data-link>Contact Us</a></div>
      </div>
    </div>
  `;
  wireLinks(root, ctx.navigate);
}

export function renderContactPage(root) {
  updatePageMeta({ title: "Contact", canonicalPath: "/contact" });
  root.innerHTML = `
    <div class="container page-section" style="max-width:34rem;">
      <div class="page-header"><h1>Contact Draftly</h1><p class="muted">Questions, security disclosures, or editorial inquiries.</p></div>
      <form id="contact-form" class="card stack">
        <div class="field"><label for="ct-email">Your email</label><input class="input" id="ct-email" type="email" required /></div>
        <div class="field"><label for="ct-subject">Subject</label><input class="input" id="ct-subject" required /></div>
        <div class="field"><label for="ct-msg">Message</label><textarea class="textarea" id="ct-msg" required></textarea></div>
        <button class="btn btn-primary" type="submit">Prepare message</button>
      </form>
    </div>
  `;
  root.querySelector("#contact-form").addEventListener("submit", (e) => {
    e.preventDefault();
    showToast("Message validation passed. Configure an email relay to deliver support tickets.", "info");
  });
}

export function renderPrivacyPolicyPage(root) {
  updatePageMeta({ title: "Privacy Policy", canonicalPath: "/privacy" });
  root.innerHTML = `
    <div class="container page-section" style="max-width:48rem;">
      <div class="page-header"><h1>Privacy Policy</h1></div>
      <div class="card stack">
        <p>Draftly 2.0 collects only the data required to operate authentication, publishing, and creator analytics.</p>
        <p>Private drafts, bookmarks, reading history, notifications, and settings are isolated using PostgreSQL Row Level Security.</p>
        <p>You can export or permanently delete your account at any time in Account Settings.</p>
      </div>
    </div>
  `;
}

export function renderTermsPage(root) {
  updatePageMeta({ title: "Terms of Service", canonicalPath: "/terms" });
  root.innerHTML = `
    <div class="container page-section" style="max-width:48rem;">
      <div class="page-header"><h1>Terms of Service</h1></div>
      <div class="card stack">
        <p>Authors retain ownership of original stories and videos published on Draftly 2.0.</p>
        <p>Spam, harassment, impersonation, and unlawful content are subject to moderation and account suspension.</p>
      </div>
    </div>
  `;
}

export function renderNotFoundPage(root, ctx, path = "") {
  updatePageMeta({ title: "Page Not Found" });
  root.innerHTML = `
    <div class="container page-section" style="max-width:34rem;text-align:center;">
      <div class="card stack">
        <span class="badge badge-lemon" style="margin-inline:auto;">404</span>
        <h1 class="serif-display" style="margin:0;">This page wasn't drafted yet.</h1>
        <p class="muted">We couldn't find <code>${escapeHtml(path || window.location.pathname)}</code>.</p>
        <div class="row" style="justify-content:center;">
          <a class="btn btn-primary" href="/" data-link>Back Home</a>
          <a class="btn btn-outline" href="/explore" data-link>Explore Stories</a>
        </div>
      </div>
    </div>
  `;
  wireLinks(root, ctx.navigate);
}

export function renderMaintenanceOrErrorPage(root, ctx, mode = "error") {
  updatePageMeta({ title: mode === "maintenance" ? "Scheduled Maintenance" : "Service Error" });
  root.innerHTML = `
    <div class="container page-section" style="max-width:34rem;text-align:center;">
      <div class="card stack">
        <span class="badge badge-lavender" style="margin-inline:auto;">${mode === "maintenance" ? "Maintenance" : "500 Error"}</span>
        <h1 style="margin:0;">${mode === "maintenance" ? "We'll be right back" : "Unexpected error"}</h1>
        <p class="muted">${mode === "maintenance" ? "Draftly is undergoing scheduled maintenance." : "An unexpected application error occurred. Please try again shortly."}</p>
        <div class="row" style="justify-content:center;">
          <a class="btn btn-primary" href="/" data-link>Return Home</a>
        </div>
      </div>
    </div>
  `;
  wireLinks(root, ctx.navigate);
}
