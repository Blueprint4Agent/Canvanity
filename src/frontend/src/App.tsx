import { resolveLoginReturnPath } from "./utils/authReturnPath";
import { InterestCatalogProvider } from "./hooks/api/interests/useInterestCatalog";
import { CanvasSnapshotCacheProvider } from "./hooks/useCanvasSnapshotCache";
import { AppLayoutProvider } from "./hooks/useAppLayout";
import { InboxProvider, useInboxContext } from "./hooks/api/inbox/InboxProvider";
import { useSubscription } from "./hooks/api/billing/useSubscription";
import { tierFor } from "./utils/billingPlans";
import { useTranslation } from "react-i18next";
import { lazy, Suspense, useState, type ReactNode } from "react";
import { Navigate, Outlet, Route, Routes, useSearchParams } from "react-router-dom";

import { AppLayout } from "./components/layout/AppLayout";
import { useAuthContext } from "./hooks/useAuth";
import { useAppConfig } from "./hooks/useFeatures";
import { useTheme } from "./hooks/useTheme";
import { LoadingPage } from "./pages/main/LoadingPage";
import { ShowCaseNotFoundPage } from "./pages/main/ShowCaseNotFoundPage";
import { ShowCasePage } from "./pages/main/ShowCasePage";
import { ServerUnavailablePage } from "./pages/main/ServerUnavailablePage";
import { useServerConnectivity } from "./hooks/connectivity/useServerConnectivity";

import { RouteBoundary } from "./components/layout/RouteBoundary";

const ForgotPasswordEmailSentPage = lazy(() =>
    import("./pages/login/ForgotPasswordEmailSentPage").then((module) => ({
        default: module.ForgotPasswordEmailSentPage,
    })),
);
const ForgotPasswordPage = lazy(() =>
    import("./pages/login/ForgotPasswordPage").then((module) => ({
        default: module.ForgotPasswordPage,
    })),
);
const LoginPage = lazy(() =>
    import("./pages/login/LoginPage").then((module) => ({ default: module.LoginPage })),
);
const ResetPasswordPage = lazy(() =>
    import("./pages/login/ResetPasswordPage").then((module) => ({
        default: module.ResetPasswordPage,
    })),
);
const ResetPasswordSuccessPage = lazy(() =>
    import("./pages/login/ResetPasswordSuccessPage").then((module) => ({
        default: module.ResetPasswordSuccessPage,
    })),
);
const SignupEmailSentPage = lazy(() =>
    import("./pages/login/SignupEmailSentPage").then((module) => ({
        default: module.SignupEmailSentPage,
    })),
);
const SignupPage = lazy(() =>
    import("./pages/login/SignupPage").then((module) => ({ default: module.SignupPage })),
);
const VerifyEmailPage = lazy(() =>
    import("./pages/login/VerifyEmailPage").then((module) => ({ default: module.VerifyEmailPage })),
);
const LandingPage = lazy(() =>
    import("./pages/main/LandingPage").then((module) => ({ default: module.LandingPage })),
);
const AdminServerPage = lazy(() =>
    import("./pages/admin/AdminServerPage").then((module) => ({ default: module.AdminServerPage })),
);
const AdminPage = lazy(() =>
    import("./pages/admin/AdminPage").then((module) => ({ default: module.AdminPage })),
);
const SettingsPage = lazy(() =>
    import("./pages/settings/SettingsPage").then((module) => ({ default: module.SettingsPage })),
);

const MyCanvasPage = lazy(() =>
    import("./pages/canvas/MyCanvasPage").then((module) => ({ default: module.MyCanvasPage })),
);

const ShelfPage = lazy(() =>
    import("./pages/board/ShelfPage").then((module) => ({ default: module.ShelfPage })),
);

const BoardHomePage = lazy(() =>
    import("./pages/board/BoardHomePage").then((module) => ({ default: module.BoardHomePage })),
);

const BoardCreateAction = lazy(() =>
    import("./pages/board/BoardCreateAction").then((module) => ({
        default: module.BoardCreateAction,
    })),
);
const BoardPage = lazy(() =>
    import("./pages/board/BoardPage").then((module) => ({ default: module.BoardPage })),
);

const ProfilePage = lazy(() =>
    import("./pages/profile/ProfilePage").then((module) => ({ default: module.ProfilePage })),
);

const HomePage = lazy(() =>
    import("./pages/main/HomePage").then((module) => ({ default: module.HomePage })),
);

const PromptBuilderPage = lazy(() =>
    import("./pages/prompts/PromptBuilderPage").then((module) => ({
        default: module.PromptBuilderPage,
    })),
);

const PlansPage = lazy(() =>
    import("./pages/billing/PlansPage").then((module) => ({ default: module.PlansPage })),
);

const AdminInquiriesPage = lazy(() =>
    import("./pages/support/InquirySettings").then((module) => ({
        default: module.AdminInquiriesPage,
    })),
);
const InboxPage = lazy(() =>
    import("./pages/inbox/InboxPage").then((module) => ({ default: module.InboxPage })),
);

function AppShell({ children }: { children: ReactNode }) {
    const { user } = useAuthContext();
    const billing = useSubscription(user?.id);
    const tier = !billing.error && billing.subscription ? tierFor(billing.subscription.plan) : null;
    return (
        <InterestCatalogProvider>
            <CanvasSnapshotCacheProvider owner={user?.id ?? "guest"}>
                <InboxProvider>
                    <InboxShell tier={tier}>{children}</InboxShell>
                </InboxProvider>
            </CanvasSnapshotCacheProvider>
        </InterestCatalogProvider>
    );
}

function InboxShell({
    children,
    tier,
}: {
    children: ReactNode;
    tier: import("./utils/billingPlans").SubscriptionTier | null;
}) {
    const { unread } = useInboxContext();
    return (
        <AppLayout
            communityAction={
                <Suspense fallback={null}>
                    <BoardCreateAction />
                </Suspense>
            }
            subscriptionTier={tier}
            inboxUnread={unread}
        >
            {children}
        </AppLayout>
    );
}

function NotFoundRoute({
    loginEnabled,
    configLoading,
}: {
    loginEnabled: boolean;
    configLoading: boolean;
}) {
    const { user, loading } = useAuthContext();

    if (loading || configLoading) {
        return <LoadingPage />;
    }

    if (user || !loginEnabled) {
        return (
            <AppShell>
                <ShowCaseNotFoundPage />
            </AppShell>
        );
    }

    return (
        <main className="page">
            <ShowCaseNotFoundPage />
        </main>
    );
}

function AuthDialogRoute({
    children,
    guestOnly = false,
}: {
    children: ReactNode;
    guestOnly?: boolean;
}) {
    const { user, loading } = useAuthContext();
    const [params] = useSearchParams();
    if (guestOnly && !loading && user && params.get("switch") !== "1")
        return <Navigate to={resolveLoginReturnPath(params.get("next"))} replace />;
    return (
        <>
            <HomePage />
            <RouteBoundary fallback={<LoadingPage />}>{children}</RouteBoundary>
        </>
    );
}

export function App() {
    return (
        <AppLayoutProvider>
            <AppContent />
        </AppLayoutProvider>
    );
}

function AppContent() {
    const { revalidateSession } = useAuthContext();
    useTheme();
    const { t } = useTranslation();
    const {
        data: appConfig,
        loading: configLoading,
        error: configError,
        reload: reloadConfig,
    } = useAppConfig();
    const { checkNow, status: connectivityStatus } = useServerConnectivity();
    const [retryingConfig, setRetryingConfig] = useState(false);

    if (configLoading) {
        return <LoadingPage message={t("app.loadingSession")} />;
    }
    if (!appConfig) {
        return (
            <ServerUnavailablePage
                checking={
                    retryingConfig ||
                    connectivityStatus === "checking" ||
                    connectivityStatus === "reconnecting"
                }
                error={configError}
                onRetry={() => {
                    setRetryingConfig(true);
                    void checkNow()
                        .then(() => reloadConfig())
                        .then(() => revalidateSession())
                        .catch(() => undefined)
                        .finally(() => setRetryingConfig(false));
                }}
            />
        );
    }

    const loginEnabled = appConfig.login_enabled;
    const development = appConfig.app_mode === "development";
    const homePath = "/home";

    return (
        <Routes>
            <Route path="/" element={<Navigate to={homePath} replace />} />
            <Route
                path="/welcome"
                element={
                    <RouteBoundary fallback={<LoadingPage />}>
                        {development ? (
                            <LandingPage loginEnabled={loginEnabled} />
                        ) : (
                            <Navigate to={homePath} replace />
                        )}
                    </RouteBoundary>
                }
            />
            <Route path="/loading" element={<LoadingPage />} />
            <Route
                path="/plans"
                element={
                    appConfig.billing_enabled ? (
                        <main className="plans-screen">
                            <RouteBoundary fallback={<LoadingPage />}>
                                <PlansPage />
                            </RouteBoundary>
                        </main>
                    ) : (
                        <Navigate to={homePath} replace />
                    )
                }
            />
            <Route
                element={
                    <AppShell>
                        <RouteBoundary fallback={<LoadingPage />}>
                            <Outlet />
                        </RouteBoundary>
                    </AppShell>
                }
            >
                <Route path="/home" element={<HomePage />} />
                <Route path="/prompt-builder" element={<PromptBuilderPage />} />
                <Route path="/admin/inquiries" element={<AdminInquiriesPage />} />
                <Route path="/notifications" element={<InboxPage />} />
                <Route path="/profile" element={<ProfilePage />} />
                <Route path="/my-canvas" element={<MyCanvasPage />} />
                <Route path="/board" element={<BoardPage />} />
                <Route path="/b/:slug" element={<BoardHomePage />} />
                <Route path="/b/:slug/posts" element={<ShelfPage />} />
                <Route path="/b/:slug/s/:shelfSlug" element={<ShelfPage />} />
                <Route path="/dashboard" element={<Navigate to={homePath} replace />} />
                <Route
                    path="/show-case"
                    element={development ? <ShowCasePage /> : <Navigate to={homePath} replace />}
                />
                <Route
                    path="/show-case/loading"
                    element={
                        development ? <LoadingPage preview /> : <Navigate to={homePath} replace />
                    }
                />
                <Route
                    path="/show-case/404"
                    element={
                        development ? (
                            <ShowCaseNotFoundPage preview />
                        ) : (
                            <Navigate to={homePath} replace />
                        )
                    }
                />
                <Route
                    path="/login"
                    element={
                        loginEnabled ? (
                            <AuthDialogRoute guestOnly>
                                <LoginPage embedded />
                            </AuthDialogRoute>
                        ) : (
                            <Navigate to={homePath} replace />
                        )
                    }
                />
                <Route
                    path="/signup"
                    element={
                        loginEnabled ? (
                            <AuthDialogRoute guestOnly>
                                <SignupPage embedded />
                            </AuthDialogRoute>
                        ) : (
                            <Navigate to={homePath} replace />
                        )
                    }
                />
                <Route
                    path="/signup/email-sent"
                    element={
                        loginEnabled && appConfig.email_enabled ? (
                            <AuthDialogRoute>
                                <SignupEmailSentPage embedded />
                            </AuthDialogRoute>
                        ) : (
                            <Navigate to={homePath} replace />
                        )
                    }
                />
                <Route
                    path="/forgot-password"
                    element={
                        loginEnabled && appConfig.email_enabled ? (
                            <AuthDialogRoute>
                                <ForgotPasswordPage embedded />
                            </AuthDialogRoute>
                        ) : (
                            <Navigate to={homePath} replace />
                        )
                    }
                />
                <Route
                    path="/forgot-password/email-sent"
                    element={
                        loginEnabled && appConfig.email_enabled ? (
                            <AuthDialogRoute>
                                <ForgotPasswordEmailSentPage embedded />
                            </AuthDialogRoute>
                        ) : (
                            <Navigate to={homePath} replace />
                        )
                    }
                />
                <Route
                    path="/reset-password"
                    element={
                        loginEnabled && appConfig.email_enabled ? (
                            <AuthDialogRoute>
                                <ResetPasswordPage embedded />
                            </AuthDialogRoute>
                        ) : (
                            <Navigate to={homePath} replace />
                        )
                    }
                />
                <Route
                    path="/reset-password/success"
                    element={
                        loginEnabled && appConfig.email_enabled ? (
                            <AuthDialogRoute>
                                <ResetPasswordSuccessPage embedded />
                            </AuthDialogRoute>
                        ) : (
                            <Navigate to={homePath} replace />
                        )
                    }
                />
                <Route
                    path="/verify-email"
                    element={
                        loginEnabled && appConfig.email_enabled ? (
                            <AuthDialogRoute>
                                <VerifyEmailPage embedded />
                            </AuthDialogRoute>
                        ) : (
                            <Navigate to={homePath} replace />
                        )
                    }
                />
                <Route path="/demo/admin" element={<AdminPage demo />} />
                <Route path="/demo/admin/server" element={<AdminServerPage demo />} />
                <Route path="/demo/admin/inquiries" element={<AdminInquiriesPage demo />} />
                <Route path="/admin" element={<AdminPage />} />
                <Route path="/admin/server" element={<AdminServerPage />} />
                <Route path="/settings" element={<SettingsPage />} />
            </Route>
            <Route
                path="*"
                element={
                    <NotFoundRoute loginEnabled={loginEnabled} configLoading={configLoading} />
                }
            />
        </Routes>
    );
}
