import { getBasePath, publicPath } from "./utils/basePath";
import { AccountSubscriptionProvider } from "./hooks/api/billing/useSubscriptionSnapshot";
import { KeyboardShortcutsProvider } from "./hooks/useKeyboardShortcuts";
import { ToastProvider } from "./hooks/useToast";
import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";

import { App } from "./App";
import { DesktopTitleBar } from "./components/layout/DesktopTitleBar";
import { ConnectivityRecovery } from "./hooks/connectivity/ConnectivityRecovery";
import { ServerConnectivityProvider } from "./hooks/connectivity/useServerConnectivity";
import { AppConfigProvider } from "./hooks/AppConfigProvider";
import { AuthProvider } from "./hooks/useAuth";
import { initializeDesktopRuntime } from "./utils/desktopRuntime";
import { TextProvider } from "./design/TextProvider";
import "./i18n";
import "./styles/app.css";

initializeDesktopRuntime();

// Standalone previews never mount the live session, config, inbox or recovery providers.
const BrandPreview = React.lazy(() => import("./brand/BrandPreview"));
const preview = window.location.pathname.replace(/\/$/, "") === publicPath("brand");

ReactDOM.createRoot(document.getElementById("root")!).render(
    <React.StrictMode>
        <TextProvider>
            {preview ? (
                <React.Suspense fallback={null}>
                    <BrandPreview />
                </React.Suspense>
            ) : (
                <BrowserRouter basename={getBasePath() || "/"}>
                    <ServerConnectivityProvider>
                        <DesktopTitleBar />
                        <ToastProvider>
                            <AppConfigProvider>
                                <AuthProvider>
                                    <AccountSubscriptionProvider>
                                        <ConnectivityRecovery />
                                        <KeyboardShortcutsProvider>
                                            <App />
                                        </KeyboardShortcutsProvider>
                                    </AccountSubscriptionProvider>
                                </AuthProvider>
                            </AppConfigProvider>
                        </ToastProvider>
                    </ServerConnectivityProvider>
                </BrowserRouter>
            )}
        </TextProvider>
    </React.StrictMode>,
);
