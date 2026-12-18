import { useCallback } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useCommunityApi } from "../useCommunityApi";
import type { FeedSource } from "../../../api/canvasFeed/canvasFeedApi";
import { feedError } from "../../../api/canvasFeed/canvasFeedError";
import { useAuthContext } from "../../useAuth";
import { useCommunityQuery } from "../useCommunityQuery";

export type { FeedItem, FeedTag } from "../../../api/canvasFeed/canvasFeedApi";

export function useCanvasFeedApi(source: FeedSource | null, interest?: string, tag?: string) {
    const { listCanvases } = useCommunityApi().feed;
    const { user } = useAuthContext();
    const { pathname, search, state } = useLocation();
    const navigate = useNavigate();
    const kind = source?.kind;
    const id = source && source.kind !== "plaza" ? source.id : undefined;
    // Only the cursor trail travels with this history entry. Always fetch fresh posts.
    const scope = JSON.stringify([user?.id, kind, id, interest, tag]);
    const trail: string[] =
        state?.feedScope === scope && Array.isArray(state.cursors) ? state.cursors : [];
    const cursor = trail.at(-1);
    const load = useCallback(
        (signal: AbortSignal) => {
            const target: FeedSource =
                kind && kind !== "plaza" && id ? { kind, id } : { kind: "plaza" };
            return listCanvases(target, { interest_id: interest, tag_id: tag, cursor }, signal);
        },
        [kind, id, interest, tag, cursor, listCanvases],
    );
    const query = useCommunityQuery(JSON.stringify([scope, cursor]), load, feedError, !!source);
    const move = (cursors: string[]) =>
        navigate(
            { pathname, search },
            {
                state: { ...state, feedScope: scope, cursors },
            },
        );
    const next = query.data?.next_cursor;
    return {
        ...query,
        previous: trail.length ? () => move(trail.slice(0, -1)) : undefined,
        next: next ? () => move([...trail, next]) : undefined,
        retry: query.error === "invalidCursor" && cursor ? () => move([]) : query.reload,
    };
}

export type CanvasFeed = ReturnType<typeof useCanvasFeedApi>;

export function useTagSearch(query: string | null) {
    const { searchTags } = useCommunityApi().feed;
    const load = useCallback(
        (signal: AbortSignal) => searchTags(query ?? "", signal),
        [query, searchTags],
    );
    return useCommunityQuery(JSON.stringify(query), load, feedError, query !== null);
}

export function useDirectShelf(id: string | null) {
    const { getShelf } = useCommunityApi().feed;
    const load = useCallback((signal: AbortSignal) => getShelf(id!, signal), [id, getShelf]);
    return useCommunityQuery(JSON.stringify(id), load, feedError, !!id);
}
