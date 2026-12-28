import test from "node:test";
import assert from "node:assert/strict";

import { matchRoute } from "../js/router.js";

const REQUIRED_PATHS = [
  "/",
  "/explore",
  "/feed",
  "/trending",
  "/search",
  "/articles/hello-world",
  "/login",
  "/register",
  "/verify-email",
  "/forgot-password",
  "/reset-password",
  "/auth/callback",
  "/onboarding",
  "/u/alice",
  "/profile/edit",
  "/editor",
  "/drafts",
  "/published",
  "/scheduled",
  "/bookmarks",
  "/history",
  "/u/alice/network",
  "/notifications",
  "/dashboard",
  "/analytics",
  "/ai-assistant",
  "/publications",
  "/publications/manage",
  "/studio",
  "/videos/my-video",
  "/plans",
  "/subscription",
  "/settings/account",
  "/settings/privacy",
  "/admin",
  "/admin/users",
  "/admin/moderation",
  "/admin/reports",
  "/help",
  "/about",
  "/contact",
  "/privacy",
  "/terms",
  "/404",
  "/maintenance",
  "/error",
];

test("router matches all 45+ required application pages", () => {
  for (const path of REQUIRED_PATHS) {
    const matched = matchRoute(path);
    assert.ok(matched.route, `Expected route match for ${path}`);
    assert.equal(typeof matched.route.handler, "function");
  }
  const unknown = matchRoute("/does-not-exist-xyz");
  assert.equal(unknown.route, null);
});
