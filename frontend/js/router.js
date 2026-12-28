import {
  renderArticleReadingPage,
  renderExplorePage,
  renderFeedPage,
  renderLandingPage,
  renderSearchPage,
  renderTrendingPage,
} from "../pages/discovery.js";
import {
  renderForgotPasswordPage,
  renderLoginPage,
  renderOAuthCallbackPage,
  renderOnboardingPage,
  renderRegisterPage,
  renderResetPasswordPage,
  renderVerifyEmailPage,
} from "../pages/auth.js";
import {
  renderArticleEditorPage,
  renderDraftsPage,
  renderPublishedPage,
  renderScheduledPage,
} from "../pages/editor.js";
import {
  renderBookmarksPage,
  renderEditProfilePage,
  renderFollowersFollowingPage,
  renderNotificationsPage,
  renderReadingHistoryPage,
  renderUserProfilePage,
} from "../pages/reader.js";
import {
  renderAIAssistantPage,
  renderCreatorAnalyticsPage,
  renderCreatorDashboardPage,
  renderPublicationDetailOrManagePage,
  renderPublicationsPage,
  renderVideoDetailsPage,
  renderVideoStudioPage,
} from "../pages/creator.js";
import {
  renderAccountSettingsPage,
  renderAdminDashboardPage,
  renderAdminModerationPage,
  renderAdminReportsPage,
  renderAdminUsersPage,
  renderPrivacySettingsPage,
  renderSubscriptionManagementPage,
  renderSubscriptionPlansPage,
} from "../pages/account_and_admin.js";
import {
  renderAboutPage,
  renderContactPage,
  renderHelpCenterPage,
  renderMaintenanceOrErrorPage,
  renderNotFoundPage,
  renderPrivacyPolicyPage,
  renderTermsPage,
} from "../pages/static_pages.js";

export const ROUTES = [
  { pattern: /^\/$/, handler: renderLandingPage },
  { pattern: /^\/explore$/, handler: renderExplorePage },
  { pattern: /^\/feed$/, handler: renderFeedPage, auth: true },
  { pattern: /^\/trending$/, handler: renderTrendingPage },
  { pattern: /^\/search$/, handler: renderSearchPage },
  { pattern: /^\/articles\/(?<slug>[^/]+)$/, handler: renderArticleReadingPage },

  { pattern: /^\/login$/, handler: renderLoginPage },
  { pattern: /^\/register$/, handler: renderRegisterPage },
  { pattern: /^\/verify-email$/, handler: renderVerifyEmailPage },
  { pattern: /^\/forgot-password$/, handler: renderForgotPasswordPage },
  { pattern: /^\/reset-password$/, handler: renderResetPasswordPage },
  { pattern: /^\/auth\/callback$/, handler: renderOAuthCallbackPage },
  { pattern: /^\/onboarding$/, handler: renderOnboardingPage, auth: true },

  { pattern: /^\/profile$/, handler: renderUserProfilePage, auth: true },
  { pattern: /^\/profile\/edit$/, handler: renderEditProfilePage, auth: true },
  { pattern: /^\/u\/(?<username>[^/]+)\/network$/, handler: renderFollowersFollowingPage },
  { pattern: /^\/u\/(?<username>[^/]+)$/, handler: renderUserProfilePage },
  { pattern: /^\/network$/, handler: renderFollowersFollowingPage, auth: true },

  { pattern: /^\/editor$/, handler: renderArticleEditorPage, auth: true },
  { pattern: /^\/editor\/(?<id>[^/]+)$/, handler: renderArticleEditorPage, auth: true },
  { pattern: /^\/drafts$/, handler: renderDraftsPage, auth: true },
  { pattern: /^\/published$/, handler: renderPublishedPage, auth: true },
  { pattern: /^\/scheduled$/, handler: renderScheduledPage, auth: true },

  { pattern: /^\/bookmarks$/, handler: renderBookmarksPage, auth: true },
  { pattern: /^\/history$/, handler: renderReadingHistoryPage, auth: true },
  { pattern: /^\/notifications$/, handler: renderNotificationsPage, auth: true },

  { pattern: /^\/dashboard$/, handler: renderCreatorDashboardPage, auth: true },
  { pattern: /^\/analytics$/, handler: renderCreatorAnalyticsPage, auth: true },
  { pattern: /^\/ai-assistant$/, handler: renderAIAssistantPage, auth: true },

  { pattern: /^\/publications$/, handler: renderPublicationsPage },
  { pattern: /^\/publications\/(?<slug>[^/]+)$/, handler: renderPublicationDetailOrManagePage },

  { pattern: /^\/studio$/, handler: renderVideoStudioPage, auth: true },
  { pattern: /^\/videos\/(?<slug>[^/]+)$/, handler: renderVideoDetailsPage },

  { pattern: /^\/plans$/, handler: renderSubscriptionPlansPage },
  { pattern: /^\/subscription$/, handler: renderSubscriptionManagementPage, auth: true },

  { pattern: /^\/settings\/account$/, handler: renderAccountSettingsPage, auth: true },
  { pattern: /^\/settings\/privacy$/, handler: renderPrivacySettingsPage, auth: true },

  { pattern: /^\/admin$/, handler: renderAdminDashboardPage, auth: true, admin: true },
  { pattern: /^\/admin\/users$/, handler: renderAdminUsersPage, auth: true, admin: true },
  { pattern: /^\/admin\/moderation$/, handler: renderAdminModerationPage, auth: true, admin: true },
  { pattern: /^\/admin\/reports$/, handler: renderAdminReportsPage, auth: true, admin: true },

  { pattern: /^\/help$/, handler: renderHelpCenterPage },
  { pattern: /^\/about$/, handler: renderAboutPage },
  { pattern: /^\/contact$/, handler: renderContactPage },
  { pattern: /^\/privacy$/, handler: renderPrivacyPolicyPage },
  { pattern: /^\/terms$/, handler: renderTermsPage },
  { pattern: /^\/maintenance$/, handler: (root, ctx) => renderMaintenanceOrErrorPage(root, ctx, "maintenance") },
  { pattern: /^\/error$/, handler: (root, ctx) => renderMaintenanceOrErrorPage(root, ctx, "error") },
  { pattern: /^\/404$/, handler: (root, ctx) => renderNotFoundPage(root, ctx, "/404") },
];

export function matchRoute(pathname) {
  const cleanPath = (pathname || "/").replace(/\/+$/, "") || "/";
  for (const route of ROUTES) {
    const match = cleanPath.match(route.pattern);
    if (match) {
      return { route, params: match.groups || {}, path: cleanPath };
    }
  }
  return { route: null, params: {}, path: cleanPath };
}
