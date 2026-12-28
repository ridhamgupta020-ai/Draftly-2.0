import test from "node:test";
import assert from "node:assert/strict";

import { escapeHtml, markdownToHtml } from "../js/utils.js";
import { clearUserState, setAuthState, setTheme, store } from "../js/state.js";

test("escapeHtml neutralizes HTML injection characters", () => {
  const out = escapeHtml('<script>alert("xss")</script>');
  assert.equal(out.includes("<script>"), false);
  assert.equal(out, "&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;");
});

test("markdownToHtml converts headings, emphasis, blockquotes, and escapes raw HTML", () => {
  const md = "# Hello World\n\n> A quote\n\n**Bold** and *italic* and <img src=x onerror=alert(1)>";
  const html = markdownToHtml(md);
  assert.ok(html.includes("<h1>Hello World</h1>"));
  assert.ok(html.includes("<blockquote>A quote</blockquote>"));
  assert.ok(html.includes("<strong>Bold</strong>"));
  assert.ok(!html.includes("<img src=x"));
});

test("state store isolates and clears user state on logout/account switch", () => {
  setAuthState({
    user: { id: "u-1" },
    profile: { username: "alice" },
    roles: ["author", "admin"],
  });
  assert.equal(store.user.id, "u-1");
  assert.equal(store.roles.includes("admin"), true);

  clearUserState();
  assert.equal(store.user, null);
  assert.equal(store.profile, null);
  assert.deepEqual(store.roles, ["reader"]);
  assert.equal(store.unreadNotifications, 0);
});

test("theme toggles cleanly between dark and light", () => {
  setTheme("light");
  assert.equal(store.theme, "light");
  setTheme("dark");
  assert.equal(store.theme, "dark");
});
