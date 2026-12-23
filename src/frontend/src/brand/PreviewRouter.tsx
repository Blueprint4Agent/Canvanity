import { useEffect, useState, type ReactNode } from "react";
import { parsePath, Router, type Navigator, type To } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useToast } from "../hooks/useToast";
import { PLAZA_FILTER_LIMIT } from "../utils/plazaFilters";
import { publicPath } from "../utils/basePath";
import { defaultBoard, defaultShelf, interests, previewTags } from "./examples";

export const previews = {
    home: "/home",
    "my-canvas": "/my-canvas",
    board: "/board",
    "board-home": "/b/" + defaultBoard,
    posts: "/b/" + defaultBoard + "/posts",
    shelf: "/b/" + defaultBoard + "/s/" + defaultShelf,
    profile: "/profile",
    settings: "/settings",
};

function slug(value: string | null, fallback: string) {
    return value && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(value) ? value : fallback;
}

function readLocation() {
    const params = new URLSearchParams(window.location.search);
    const preview = params.get("preview");
    const board = "/b/" + slug(params.get("board"), defaultBoard);
    const paths = {
        ...previews,
        "board-home": board,
        posts: board + "/posts",
        shelf: board + "/s/" + slug(params.get("shelf"), defaultShelf),
    };
    const pathname =
        preview && Object.hasOwn(paths, preview)
            ? paths[preview as keyof typeof paths]
            : paths.home;
    for (const key of ["preview", "board", "shelf"]) params.delete(key);
    if (pathname === previews.home) {
        // Older shared links can contain more filters than the toolbar accepts.
        for (const key of ["interest_id", "tag_id"]) {
            const catalog = key === "interest_id" ? interests : previewTags;
            const ids = [...new Set(params.getAll(key))].filter((id) =>
                catalog.some((item) => item.id === id),
            );
            params.delete(key);
            for (const id of ids.slice(0, PLAZA_FILTER_LIMIT)) params.append(key, id);
        }
    }
    return {
        pathname,
        search: params.size ? "?" + params.toString() : "",
        hash: window.location.hash,
        key: window.history.state?.key ?? "default",
        state: window.history.state?.previewState ?? null,
    };
}

export function previewName(path: string) {
    if (path.startsWith("/b/")) {
        if (path.includes("/s/")) return "shelf";
        return path.endsWith("/posts") ? "posts" : "board-home";
    }
    if (path === "/settings") return "settings";
    if (path === "/profile") return "profile";
    if (path === "/board") return "board";
    if (path === "/my-canvas") return "my-canvas";
    return "home";
}

// Translate the app's links at one boundary, including open-in-new-tab and back/forward.
function href(to: To) {
    const { pathname = "/home", search, hash = "" } = typeof to === "string" ? parsePath(to) : to;
    const params = new URLSearchParams({ preview: previewName(pathname) });
    if (pathname.startsWith("/b/")) {
        const [, , board, , shelf] = pathname.split("/");
        if (board !== defaultBoard) params.set("board", board);
        if (shelf && shelf !== defaultShelf) params.set("shelf", shelf);
    }
    for (const [key, value] of new URLSearchParams(search)) {
        if (["tag_id", "interest_id", "shelf_id", "search", "kind", "section"].includes(key))
            params.append(key, value);
    }
    return publicPath("brand") + "?" + params.toString() + hash;
}

export function PreviewRouter({ children }: { children: ReactNode }) {
    const toast = useToast();
    const { t } = useTranslation();
    const [location, setLocation] = useState(readLocation);
    useEffect(() => {
        const read = () => setLocation(readLocation());
        window.addEventListener("popstate", read);
        return () => window.removeEventListener("popstate", read);
    }, []);
    const change = (to: To, previewState: unknown, replace: boolean) => {
        const { pathname } = typeof to === "string" ? parsePath(to) : to;
        if (pathname && pathname !== "/home" && previewName(pathname) === "home") {
            toast(t("previewPages.outside"));
            return;
        }
        const state = { key: Math.random().toString(36).slice(2), previewState };
        if (replace) window.history.replaceState(state, "", href(to));
        else window.history.pushState(state, "", href(to));
        setLocation(readLocation());
    };
    const navigator: Navigator = {
        createHref: href,
        go: (delta) => window.history.go(delta),
        push: (to, state) => change(to, state, false),
        replace: (to, state) => change(to, state, true),
    };
    return (
        <Router location={location} navigator={navigator}>
            {children}
        </Router>
    );
}
