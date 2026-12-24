import { useCallback, useMemo } from "react";
import { plazaSpread } from "../../../utils/plazaSpread";
import { feedError } from "../../../api/canvasFeed/canvasFeedError";
import { useCommunityApi } from "../useCommunityApi";
import { useCommunityQuery } from "../useCommunityQuery";

export function usePlazaFeed(params: URLSearchParams, enabled: boolean) {
    const { feed } = useCommunityApi();
    const interests = useMemo(() => params.getAll("interest_id"), [params]);
    const tags = useMemo(() => params.getAll("tag_id"), [params]);
    const load = useCallback(
        async (signal: AbortSignal) => {
            // The endpoint takes one ID per facet. Union the matches within each facet.
            const topics = interests.length ? interests : [undefined];
            const keywords = tags.length ? tags : [undefined];
            const pages = await Promise.all(
                topics.flatMap((interest_id) =>
                    keywords.map((tag_id) =>
                        feed.listCanvases({ kind: "plaza" }, { interest_id, tag_id }, signal),
                    ),
                ),
            );
            const publications = new Map(
                pages.flatMap((page) => page.items.map((item) => [item.canvas.id, item] as const)),
            );
            const posts = [...publications.values()]
                .sort((a, b) => Date.parse(b.published_at) - Date.parse(a.published_at))
                .slice(0, 7);
            return plazaSpread(
                posts.map((item) => ({
                    item,
                    title: item.canvas.title,
                    summary: item.canvas.summary,
                    board: item.board.name,
                    shelf: item.shelf.name,
                    authorId: item.canvas.author_id,
                    publishedAt: item.published_at,
                    tags: item.canvas.tags.map((tag) => tag.name),
                    slug: item.board.slug,
                })),
            );
        },
        [feed, interests, tags],
    );
    return useCommunityQuery(JSON.stringify([interests, tags]), load, feedError, enabled);
}
