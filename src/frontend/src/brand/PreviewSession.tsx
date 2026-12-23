import { useEffect, useState, type ReactNode } from "react";
import { AppConfigContext } from "../hooks/AppConfigProvider";
import { AuthContext } from "../hooks/useAuth";
import { CommunityApiProvider } from "../hooks/api/useCommunityApi";
import { InterestCatalogProvider } from "../hooks/api/interests/useInterestCatalog";
import { CanvasSnapshotCacheProvider } from "../hooks/useCanvasSnapshotCache";
import { KeyboardShortcutsProvider } from "../hooks/useKeyboardShortcuts";
import { author } from "./examples";
import { createPreviewApi } from "./previewApi";

const config = {
    api_base_path: "",
    frontend_base_path: "",
    app_layout: "focused" as const,
    app_mode: import.meta.env.DEV ? ("development" as const) : ("production" as const),
    billing_enabled: false,
    demo_enabled: false,
    email_enabled: false,
    oauth_enabled: false,
    login_enabled: false,
    oauth_providers: [],
};
const settings = {
    data: config,
    loading: false,
    error: null,
    reload: async () => config,
    ensureConfig: async () => config,
};
async function unavailable(): Promise<never> {
    throw new Error("Account operations are unavailable in previews");
}

export function PreviewSession({ children }: { children: ReactNode }) {
    const [api] = useState(createPreviewApi);
    const [user, setUser] = useState(author);
    const [photo, setPhoto] = useState<string | null>(null);
    useEffect(
        () => () => {
            if (photo) URL.revokeObjectURL(photo);
        },
        [photo],
    );
    return (
        <AppConfigContext.Provider value={settings}>
            <AuthContext.Provider
                value={{
                    user,
                    loading: false,
                    profileImageUrl: photo,
                    updateProfile: async (fields) =>
                        setUser((current) => ({ ...current, ...fields })),
                    uploadPhoto: async (file) => setPhoto(URL.createObjectURL(file)),
                    deletePhoto: async () => setPhoto(null),
                    login: unavailable,
                    logout: unavailable,
                    signup: unavailable,
                    deleteAccount: unavailable,
                    refreshSession: unavailable,
                    revalidateSession: unavailable,
                }}
            >
                <CommunityApiProvider value={api}>
                    <InterestCatalogProvider>
                        <CanvasSnapshotCacheProvider owner="preview">
                            <KeyboardShortcutsProvider>{children}</KeyboardShortcutsProvider>
                        </CanvasSnapshotCacheProvider>
                    </InterestCatalogProvider>
                </CommunityApiProvider>
            </AuthContext.Provider>
        </AppConfigContext.Provider>
    );
}
