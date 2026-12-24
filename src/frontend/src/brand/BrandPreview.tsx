import { IconProvider } from "../design/IconProvider";
import { inkIcons } from "./inkIcons";
import { stickerIcons } from "./stickerIcons";
import { lazy, Suspense, useState } from "react";
import { Check, LogOut, Layers } from "../design/icons";
import { useTranslation } from "react-i18next";
import { Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { StaticFeed } from "../components/features/canvasFeed/CanvasFeed";
import { BoardCreateAction } from "../pages/board/BoardCreateAction";
import { AppLayout } from "../components/layout/AppLayout";
import { DropdownMenu, Spinner } from "../components/ui";
import { useTheme } from "../hooks/useTheme";
import { ToastProvider } from "../hooks/useToast";
import { BoardHomePage } from "../pages/board/BoardHomePage";
import { BoardPage } from "../pages/board/BoardPage";
import { ShelfPage } from "../pages/board/ShelfPage";
import { MyCanvasPage } from "../pages/canvas/MyCanvasPage";
import { ProfilePage } from "../pages/profile/ProfilePage";
import { publicPath } from "../utils/basePath";
import { PreviewRouter, previews, previewName } from "./PreviewRouter";
import { previewAuthors, previewSubscriptions } from "./examples";
import { PreviewHome } from "./PreviewMagazine";
import { PreviewSession } from "./PreviewSession";

const SettingsPage = lazy(() =>
    import("../pages/settings/SettingsPage").then(({ SettingsPage }) => ({
        default: SettingsPage,
    })),
);

function PreviewControls({
    stickers,
    toggleIcons,
}: {
    stickers: boolean;
    toggleIcons: () => void;
}) {
    const { t } = useTranslation();
    const { pathname } = useLocation();
    const navigate = useNavigate();
    const current = previewName(pathname);
    return (
        <aside
            className="brand-controls"
            aria-label={t("previewPages.title")}
            title={t("previewPages.note")}
        >
            <Layers className="brand-controls__icon" size={16} aria-hidden="true" />
            <DropdownMenu
                label={t("previewPages.title")}
                triggerLabel={t("previewPages.badge") + " · " + t("previewPages." + current)}
                items={[
                    ...Object.entries(previews).map(([name, path]) => ({
                        id: path,
                        label: t("previewPages." + name),
                        icon: name === current ? <Check /> : undefined,
                    })),
                    {
                        id: "icons",
                        label: t(stickers ? "previewPages.useInk" : "previewPages.useStickers"),
                    },
                    { id: "exit", label: t("previewPages.exit"), icon: <LogOut /> },
                ]}
                onSelect={(path) => {
                    if (path === "icons") toggleIcons();
                    else if (path === "exit") window.location.assign(publicPath("home"));
                    else navigate(path);
                }}
            />
        </aside>
    );
}

export default function BrandPreview() {
    useTheme();
    const [stickers, setStickers] = useState(false);
    return (
        <IconProvider icons={stickers ? stickerIcons : inkIcons}>
            <ToastProvider>
                <PreviewRouter>
                    <PreviewSession>
                        <AppLayout
                            communityAction={<BoardCreateAction />}
                            persistCommunityPath={false}
                        >
                            <StaticFeed.Provider value={previewAuthors}>
                                <Routes>
                                    <Route path="/home" element={<PreviewHome />} />
                                    <Route path="/my-canvas" element={<MyCanvasPage />} />
                                    <Route
                                        path="/board"
                                        element={
                                            <BoardPage
                                                previewSubscriptions={previewSubscriptions}
                                            />
                                        }
                                    />
                                    <Route path="/b/:slug" element={<BoardHomePage />} />
                                    <Route path="/b/:slug/posts" element={<ShelfPage />} />
                                    <Route path="/b/:slug/s/:shelfSlug" element={<ShelfPage />} />
                                    <Route path="/profile" element={<ProfilePage />} />
                                    <Route
                                        path="/settings"
                                        element={
                                            <Suspense fallback={<Spinner />}>
                                                <SettingsPage preview />
                                            </Suspense>
                                        }
                                    />
                                </Routes>
                            </StaticFeed.Provider>
                        </AppLayout>
                        <PreviewControls
                            stickers={stickers}
                            toggleIcons={() => setStickers((value) => !value)}
                        />
                    </PreviewSession>
                </PreviewRouter>
            </ToastProvider>
        </IconProvider>
    );
}
