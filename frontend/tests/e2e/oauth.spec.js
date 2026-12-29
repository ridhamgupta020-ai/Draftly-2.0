import { expect, test } from "@playwright/test";
import { readFile } from "node:fs/promises";

const SUPABASE_URL = "https://jzkrcbgihfisoscucjqz.supabase.co";
const API_URL = "https://draftly-2-0.onrender.com";

function sessionFixture(isOnboarded = false) {
  const user = {
    id: "11111111-1111-1111-1111-111111111111",
    aud: "authenticated",
    role: "authenticated",
    email: "writer@example.test",
    app_metadata: { provider: "google", providers: ["google"] },
    user_metadata: { full_name: "Draftly Writer" },
    created_at: new Date().toISOString(),
  };
  return {
    access_token: "playwright-access-token",
    token_type: "bearer",
    expires_in: 3600,
    expires_at: Math.floor(Date.now() / 1000) + 3600,
    refresh_token: "playwright-refresh-token",
    user,
    profile: {
      id: user.id,
      username: isOnboarded ? "draftly_writer" : null,
      display_name: "Draftly Writer",
      is_onboarded: isOnboarded,
    },
  };
}

async function mockGoogleOAuth(
  page,
  { isOnboarded = false, tokenError = false, profileFails = false, holdToken = false } = {}
) {
  let exchangeCount = 0;
  let releaseToken;
  const tokenGate = holdToken
    ? new Promise((resolve) => {
        releaseToken = resolve;
      })
    : Promise.resolve();
  const session = sessionFixture(isOnboarded);

  await page.route(`${SUPABASE_URL}/auth/v1/authorize**`, async (route) => {
    const authorizeUrl = new URL(route.request().url());
    const redirectTo = authorizeUrl.searchParams.get("redirect_to");
    const callbackUrl = new URL(redirectTo);
    callbackUrl.searchParams.set("code", "playwright-pkce-code");
    await route.fulfill({ status: 302, headers: { location: callbackUrl.toString() } });
  });

  await page.route(`${SUPABASE_URL}/auth/v1/token?grant_type=pkce`, async (route) => {
    exchangeCount += 1;
    await tokenGate;
    if (tokenError) {
      await route.fulfill({
        status: 400,
        contentType: "application/json",
        body: JSON.stringify({ error: "invalid_grant", error_description: "The code has expired." }),
      });
      return;
    }
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(session) });
  });

  let allowProfileRetry = !profileFails;
  await page.route(`${API_URL}/api/v1/**`, async (route) => {
    const requestUrl = new URL(route.request().url());
    if (requestUrl.pathname === "/api/v1/auth/me") {
      if (!allowProfileRetry) {
        await route.abort("failed");
        return;
      }
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          user_id: session.user.id,
          profile: session.profile,
          settings: { theme_preference: "dark" },
          roles: ["reader"],
        }),
      });
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ items: [], unread_count: 0 }),
    });
  });

  return {
    exchangeCount: () => exchangeCount,
    releaseToken: () => releaseToken?.(),
    allowProfileRetry: () => {
      allowProfileRetry = true;
    },
  };
}

async function startGoogleSignIn(page) {
  await page.goto("/");
  await page.getByRole("link", { name: /sign in/i }).first().click();
  await page.getByRole("button", { name: "Continue with Google" }).click();
}

test("Vercel rewrites direct OAuth callback requests to the SPA shell", async () => {
  const configUrl = new URL("../../vercel.json", import.meta.url);
  const config = JSON.parse(await readFile(configUrl, "utf8"));
  expect(config.rewrites).toContainEqual({
    source: "/auth/callback",
    destination: "/index.html",
  });
});

test("missing OAuth code renders a branded retry state without a blank screen", async ({ page }) => {
  await page.goto("/auth/callback");
  await expect(page.getByRole("heading", { name: "We couldn't finish signing you in" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Try Google sign-in again" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Return to sign in" })).toBeVisible();

  const layout = await page.evaluate(() => ({
    viewportWidth: window.innerWidth,
    documentWidth: document.documentElement.scrollWidth,
  }));
  expect(layout.documentWidth).toBeLessThanOrEqual(layout.viewportWidth + 1);
});

test("provider errors and expired codes stay readable and retryable", async ({ page }) => {
  await page.goto("/auth/callback?error=access_denied&error_description=Google%20sign-in%20was%20cancelled");
  await expect(page.getByRole("alert")).toContainText("Google sign-in was cancelled");
  await expect(page.getByRole("button", { name: "Try Google sign-in again" })).toBeVisible();
});

test("new Google users go to onboarding and exchange the PKCE code once", async ({ page }) => {
  const oauth = await mockGoogleOAuth(page);
  await startGoogleSignIn(page);
  await expect(page).toHaveURL(/\/onboarding$/);
  await expect(page.getByRole("heading", { name: "Set up your creator identity" })).toBeVisible();
  expect(oauth.exchangeCount()).toBe(1);
});

test("onboarded Google users go to the feed and exchange the PKCE code once", async ({ page }) => {
  const oauth = await mockGoogleOAuth(page, { isOnboarded: true });
  await startGoogleSignIn(page);
  await expect(page).toHaveURL(/\/feed$/);
  expect(oauth.exchangeCount()).toBe(1);
});

test("invalid PKCE codes show an actionable error", async ({ page }) => {
  const oauth = await mockGoogleOAuth(page, { tokenError: true });
  await startGoogleSignIn(page);
  await expect(page.getByRole("heading", { name: "We couldn't finish signing you in" })).toBeVisible();
  await expect(page.getByRole("alert")).toContainText(/invalid|expired/i);
  await expect(page.getByRole("button", { name: "Try Google sign-in again" })).toBeVisible();
  expect(oauth.exchangeCount()).toBe(1);
});

test("an unavailable API shows a retry state and preserves the OAuth session", async ({ page }) => {
  const oauth = await mockGoogleOAuth(page, { profileFails: true });
  await startGoogleSignIn(page);
  await expect(page.getByRole("heading", { name: "We couldn't finish signing you in" })).toBeVisible();
  await expect(page.getByRole("alert")).toContainText("Your Google session is secure");
  oauth.allowProfileRetry();
  await page.getByRole("button", { name: "Retry profile loading" }).click();
  await expect(page).toHaveURL(/\/onboarding$/);
  expect(oauth.exchangeCount()).toBe(1);
});

test("OAuth callback keeps the branded progress screen visible during PKCE verification", async ({ page }) => {
  const oauth = await mockGoogleOAuth(page, { holdToken: true });
  await page.goto("/");
  await page.getByRole("link", { name: /sign in/i }).first().click();
  await page.getByRole("button", { name: "Continue with Google" }).click();
  await expect(page).toHaveURL(/\/auth\/callback\?code=/);
  await expect(page.getByRole("status")).toContainText("Verifying your secure Google sign-in");
  oauth.releaseToken();
  await expect(page).toHaveURL(/\/onboarding$/);
  expect(oauth.exchangeCount()).toBe(1);
});
