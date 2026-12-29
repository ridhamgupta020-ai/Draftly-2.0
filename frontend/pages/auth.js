import { showToast } from "../components/ui.js";
import { apiRequest } from "../js/api.js";
import { supabase } from "../js/supabase.js";
import { store } from "../js/state.js";
import { escapeHtml, updatePageMeta } from "../js/utils.js";

function wireLinks(root, navigate) {
  root.querySelectorAll("a[data-link]").forEach((a) => {
    a.addEventListener("click", (e) => {
      e.preventDefault();
      navigate(a.getAttribute("href"));
    });
  });
}

function loadingMarkup(message) {
  return `
    <section class="auth-status container page-section" role="status" aria-live="polite">
      <div class="card auth-status-card stack">
        <span class="auth-spinner" aria-hidden="true"></span>
        <p class="auth-brand">Draftly</p>
        <h1>Signing you in</h1>
        <p class="muted">${escapeHtml(message)}</p>
      </div>
    </section>
  `;
}

function renderAuthFailure(root, { message, retryLabel = "Try again", retry }) {
  updatePageMeta({ title: "Sign-in issue", canonicalPath: "/auth/callback" });
  root.innerHTML = `
    <section class="auth-status container page-section" aria-labelledby="auth-error-title">
      <div class="card auth-status-card stack">
        <p class="auth-brand">Draftly</p>
        <h1 id="auth-error-title">We couldn't finish signing you in</h1>
        <p class="muted" role="alert">${escapeHtml(message)}</p>
        <button class="btn btn-primary" id="auth-retry-btn" type="button">${escapeHtml(retryLabel)}</button>
        <a class="muted" href="/login" data-link>Return to sign in</a>
      </div>
    </section>
  `;
  wireLinks(root, retry.navigate);
  root.querySelector("#auth-retry-btn")?.addEventListener("click", retry.run, { once: true });
}

async function startGoogleOAuth(root, ctx, button) {
  button.disabled = true;
  root.innerHTML = loadingMarkup("Opening Google's secure sign-in page. This usually takes a few seconds.");
  try {
    const { data, error } = await supabase.auth.signInWithOAuth({
      provider: "google",
      options: {
        redirectTo: `${window.location.origin}/auth/callback`,
      },
    });
    if (error) throw error;
    // Supabase redirects automatically in browsers. Keep a fallback for environments
    // where the browser redirect is suppressed but the authorization URL is returned.
    if (data?.url && window.location.pathname !== "/auth/callback") {
      window.location.assign(data.url);
    }
  } catch (error) {
    renderAuthFailure(root, {
      message: error?.message || "Google sign-in is unavailable right now. Please try again.",
      retryLabel: "Retry Google sign-in",
      retry: {
        navigate: ctx.navigate,
        run: () => {
          ctx.navigate("/login");
        },
      },
    });
  }
}

export function renderLoginPage(root, ctx) {
  updatePageMeta({ title: "Sign in", canonicalPath: "/login" });
  root.innerHTML = `
    <div class="container page-section" style="max-width:28rem;">
      <div class="card stack">
        <h1 style="margin:0;">Welcome back</h1>
        <p class="muted" style="margin:0;">Sign in to continue writing and reading on Draftly.</p>
        <button class="btn btn-outline" id="google-oauth-btn" type="button">Continue with Google</button>
        <hr style="border:none;border-top:1px solid var(--border-subtle);width:100%;" />
        <form id="login-form" class="stack">
          <div class="field">
            <label for="login-email">Email address</label>
            <input class="input" id="login-email" type="email" required autocomplete="email" />
          </div>
          <div class="field">
            <label for="login-password">Password</label>
            <input class="input" id="login-password" type="password" required autocomplete="current-password" />
          </div>
          <button class="btn btn-primary" type="submit" id="login-submit-btn">Sign in</button>
        </form>
        <div class="row-between" style="font-size:0.88rem;">
          <a href="/forgot-password" data-link class="muted">Forgot password?</a>
          <a href="/register" data-link>Create account</a>
        </div>
      </div>
    </div>
  `;
  wireLinks(root, ctx.navigate);
  root.querySelector("#google-oauth-btn").addEventListener("click", (event) => {
    void startGoogleOAuth(root, ctx, event.currentTarget);
  });
  root.querySelector("#login-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = root.querySelector("#login-submit-btn");
    btn.disabled = true;
    btn.textContent = "Signing in...";
    const email = root.querySelector("#login-email").value.trim();
    const password = root.querySelector("#login-password").value;
    try {
      const { error } = await supabase.auth.signInWithPassword({ email, password });
      if (error) return showToast(error.message, "error");
      const authState = await ctx.refreshAuth();
      if (authState?.backendUnavailable) {
        return showToast("Signed in, but Draftly's service is unavailable. Please retry in a moment.", "error");
      }
      showToast("Signed in successfully", "success");
      ctx.navigate(store.profile?.is_onboarded ? "/feed" : "/onboarding");
    } catch (error) {
      showToast(error?.message || "Sign-in failed. Please try again.", "error");
    } finally {
      btn.disabled = false;
      btn.textContent = "Sign in";
    }
  });
}

export function renderRegisterPage(root, ctx) {
  updatePageMeta({ title: "Create Account", canonicalPath: "/register" });
  root.innerHTML = `
    <div class="container page-section" style="max-width:28rem;">
      <div class="card stack">
        <h1 style="margin:0;">Join Draftly 2.0</h1>
        <p class="muted" style="margin:0;">Where ideas become stories. Create your free writer &amp; reader account.</p>
        <button class="btn btn-outline" id="google-oauth-btn" type="button">Sign up with Google</button>
        <hr style="border:none;border-top:1px solid var(--border-subtle);width:100%;" />
        <form id="register-form" class="stack">
          <div class="field">
            <label for="reg-name">Full name</label>
            <input class="input" id="reg-name" type="text" required maxlength="80" />
          </div>
          <div class="field">
            <label for="reg-email">Email address</label>
            <input class="input" id="reg-email" type="email" required autocomplete="email" />
          </div>
          <div class="field">
            <label for="reg-password">Password (min 8 chars)</label>
            <input class="input" id="reg-password" type="password" required minlength="8" autocomplete="new-password" />
          </div>
          <button class="btn btn-primary" type="submit" id="reg-submit-btn">Create account</button>
        </form>
        <p class="muted" style="font-size:0.86rem;margin:0;">
          Already have an account? <a href="/login" data-link style="text-decoration:underline;">Sign in</a>
        </p>
      </div>
    </div>
  `;
  wireLinks(root, ctx.navigate);
  root.querySelector("#google-oauth-btn").addEventListener("click", (event) => {
    void startGoogleOAuth(root, ctx, event.currentTarget);
  });
  root.querySelector("#register-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = root.querySelector("#reg-submit-btn");
    btn.disabled = true;
    const { data, error } = await supabase.auth.signUp({
      email: root.querySelector("#reg-email").value.trim(),
      password: root.querySelector("#reg-password").value,
      options: {
        emailRedirectTo: `${window.location.origin}/verify-email`,
        data: { full_name: root.querySelector("#reg-name").value.trim() },
      },
    });
    btn.disabled = false;
    if (error) return showToast(error.message, "error");
    if (data.session) {
      await ctx.refreshAuth();
      ctx.navigate("/onboarding");
    } else {
      ctx.navigate("/verify-email");
    }
  });
}

export function renderVerifyEmailPage(root, ctx) {
  updatePageMeta({ title: "Verify Email", canonicalPath: "/verify-email" });
  root.innerHTML = `
    <div class="container page-section" style="max-width:30rem;">
      <div class="card stack">
        <span class="badge badge-lavender">Email Verification</span>
        <h1 style="margin:0;">Check your inbox</h1>
        <p class="muted">We sent a verification link to your email address. Click the link to activate your Draftly 2.0 session, then continue to onboarding.</p>
        <div class="row">
          <a class="btn btn-primary" href="/login" data-link>Back to sign in</a>
          <a class="btn btn-outline" href="/explore" data-link>Browse stories</a>
        </div>
      </div>
    </div>
  `;
  wireLinks(root, ctx.navigate);
}

export function renderForgotPasswordPage(root, ctx) {
  updatePageMeta({ title: "Forgot Password", canonicalPath: "/forgot-password" });
  root.innerHTML = `
    <div class="container page-section" style="max-width:28rem;">
      <div class="card stack">
        <h1 style="margin:0;">Recover password</h1>
        <p class="muted" style="margin:0;">Enter your email and we will send a secure password reset link.</p>
        <form id="forgot-form" class="stack">
          <div class="field">
            <label for="forgot-email">Email address</label>
            <input class="input" id="forgot-email" type="email" required />
          </div>
          <button class="btn btn-primary" type="submit">Send reset link</button>
        </form>
        <a href="/login" data-link class="muted" style="font-size:0.88rem;">← Back to sign in</a>
      </div>
    </div>
  `;
  wireLinks(root, ctx.navigate);
  root.querySelector("#forgot-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const email = root.querySelector("#forgot-email").value.trim();
    const { error } = await supabase.auth.resetPasswordForEmail(email, {
      redirectTo: `${window.location.origin}/reset-password`,
    });
    if (error) return showToast(error.message, "error");
    showToast("If an account exists, a reset email has been sent.", "success");
  });
}

export function renderResetPasswordPage(root, ctx) {
  updatePageMeta({ title: "Reset Password", canonicalPath: "/reset-password" });
  root.innerHTML = `
    <div class="container page-section" style="max-width:28rem;">
      <div class="card stack">
        <h1 style="margin:0;">Set a new password</h1>
        <form id="reset-form" class="stack">
          <div class="field">
            <label for="new-password">New password (min 8 chars)</label>
            <input class="input" id="new-password" type="password" minlength="8" required />
          </div>
          <button class="btn btn-primary" type="submit">Update password</button>
        </form>
      </div>
    </div>
  `;
  root.querySelector("#reset-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const { error } = await supabase.auth.updateUser({
      password: root.querySelector("#new-password").value,
    });
    if (error) return showToast(error.message, "error");
    showToast("Password updated. You can now continue.", "success");
    ctx.navigate("/feed");
  });
}

export async function renderOAuthCallbackPage(root, ctx) {
  updatePageMeta({ title: "Signing in…", canonicalPath: "/auth/callback" });
  root.innerHTML = loadingMarkup("Verifying your secure Google sign-in with Supabase.");
  const params = new URLSearchParams(window.location.search);
  const oauthError = params.get("error_description") || params.get("error");
  if (oauthError) {
    renderAuthFailure(root, {
      message: oauthError,
      retryLabel: "Try Google sign-in again",
      retry: { navigate: ctx.navigate, run: () => ctx.navigate("/login") },
    });
    return;
  }

  try {
    // detectSessionInUrl is enabled in supabase.js. getSession waits for the SDK's
    // one-time PKCE exchange; do not exchange the callback code a second time here.
    const authState = await ctx.refreshAuth();
    if (authState?.backendUnavailable) {
      renderAuthFailure(root, {
        message: "Your Google session is secure, but Draftly's API is temporarily unavailable. Retry to finish loading your profile.",
        retryLabel: "Retry profile loading",
        retry: {
          navigate: ctx.navigate,
          run: async (event) => {
            const button = event.currentTarget;
            button.disabled = true;
            button.textContent = "Retrying…";
            const retryState = await ctx.refreshAuth();
            if (!retryState?.backendUnavailable && retryState?.user) {
              ctx.navigate(retryState.profile?.is_onboarded ? "/feed" : "/onboarding");
            } else {
              renderAuthFailure(root, {
                message: "Draftly still can't reach its API. Your session is saved; please try again shortly.",
                retryLabel: "Retry profile loading",
                retry: {
                  navigate: ctx.navigate,
                  run: (retryEvent) => {
                    retryEvent.currentTarget.disabled = false;
                    void renderOAuthCallbackPage(root, ctx);
                  },
                },
              });
            }
          },
        },
      });
      return;
    }
    if (!authState?.user) {
      const hasCode = params.has("code");
      renderAuthFailure(root, {
        message: hasCode
          ? "This Google sign-in link is invalid or expired. Start a new sign-in to continue."
          : "The sign-in link is missing or expired. Start a new Google sign-in to continue.",
        retryLabel: "Try Google sign-in again",
        retry: { navigate: ctx.navigate, run: () => ctx.navigate("/login") },
      });
      return;
    }
    ctx.navigate(authState.profile?.is_onboarded ? "/feed" : "/onboarding");
  } catch (error) {
    renderAuthFailure(root, {
      message: error?.message || "Google sign-in failed. The link may be expired; please try again.",
      retryLabel: "Try Google sign-in again",
      retry: { navigate: ctx.navigate, run: () => ctx.navigate("/login") },
    });
  }
}

export function renderOnboardingPage(root, ctx) {
  updatePageMeta({ title: "Onboarding", canonicalPath: "/onboarding" });
  const profile = store.profile || {};
  root.innerHTML = `
    <div class="container page-section" style="max-width:34rem;">
      <div class="card stack">
        <span class="badge badge-lemon">Welcome to Draftly</span>
        <h1 style="margin:0;">Set up your creator identity</h1>
        <form id="onboarding-form" class="stack">
          <div class="field">
            <label for="ob-username">Username (lowercase letters, numbers, underscores)</label>
            <input class="input" id="ob-username" required pattern="^[a-z0-9_]{3,32}$" value="${escapeHtml(profile.username || "")}" />
          </div>
          <div class="field">
            <label for="ob-display">Display name</label>
            <input class="input" id="ob-display" required maxlength="80" value="${escapeHtml(profile.display_name || "")}" />
          </div>
          <div class="field">
            <label for="ob-bio">Short bio</label>
            <textarea class="textarea" id="ob-bio" maxlength="400" placeholder="What do you write about?">${escapeHtml(profile.bio || "")}</textarea>
          </div>
          <div class="field">
            <label for="ob-tags">Topics of interest (comma-separated)</label>
            <input class="input" id="ob-tags" placeholder="engineering, design, culture" value="${escapeHtml((profile.expertise_tags || []).join(", "))}" />
          </div>
          <button class="btn btn-primary" type="submit">Finish setup</button>
        </form>
      </div>
    </div>
  `;
  root.querySelector("#onboarding-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const tags = root
        .querySelector("#ob-tags")
        .value.split(",")
        .map((t) => t.trim())
        .filter(Boolean);
      await apiRequest("/api/v1/auth/onboarding", {
        method: "POST",
        body: {
          username: root.querySelector("#ob-username").value.trim().toLowerCase(),
          display_name: root.querySelector("#ob-display").value.trim(),
          bio: root.querySelector("#ob-bio").value.trim(),
          expertise_tags: tags,
          become_author: true,
        },
      });
      await ctx.refreshAuth();
      showToast("Profile ready!", "success");
      ctx.navigate("/feed");
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}
