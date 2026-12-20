import { useCallback, useMemo, useState } from "react";
import type { BoardSummary } from "../../../api/boards/boardsApi";
import type { FeedItem } from "../../../api/canvasFeed/canvasFeedApi";
import { feedError } from "../../../api/canvasFeed/canvasFeedError";
import { useCommunityApi } from "../useCommunityApi";
import { useCommunityQuery } from "../useCommunityQuery";

export type PlazaStory = { slug: string; title: string } & (
    | { kind: "board"; description: string; interest: string; board?: BoardSummary }
    | { kind: "canvas"; board: string; tags: string[]; item?: FeedItem }
);
export type PlazaSpread = { stories: PlazaStory[]; more: PlazaStory[] };

const subjects = new Map([
    ["art", "sketch"],
    ["travel", "weekend"],
    ["design", "type"],
    ["reading", "reading"],
]);

function arrange(boards: BoardSummary[], posts: FeedItem[], seed: number): PlazaSpread {
    const topics = new Map(boards.map((board) => [board.id, subjects.get(board.interest_ids[0])]));
    const stories: PlazaStory[] = [];
    const mixed = boards.length && posts.length;
    const limit = mixed ? 5 + Math.floor(seed * 3) : 7;
    let b = 0,
        c = 0;
    while (stories.length < limit && (b < boards.length || c < posts.length)) {
        if (
            b < boards.length &&
            (c >= posts.length || stories.length % 2 === Math.floor(seed * 2))
        ) {
            const board = boards[b++];
            stories.push({
                kind: "board",
                board,
                title: board.name,
                description: board.description,
                interest: board.interest_ids[0],
                slug: topics.get(board.id) ?? "sketch",
            });
        } else {
            const item = posts[c++];
            stories.push({
                kind: "canvas",
                item,
                title: item.canvas.title,
                board: item.board.name,
                tags: item.canvas.tags.map((tag) => tag.name),
                slug: topics.get(item.board.id) ?? "sketch",
            });
        }
    }
    const split = stories.length === 5 ? 3 : 4;
    return { stories: stories.slice(0, split), more: stories.slice(split) };
}

export function usePlazaFeed(params: URLSearchParams, enabled: boolean) {
    const { boards, feed } = useCommunityApi();
    const [seed] = useState(() => Math.random());
    const kind = params.get("kind");
    const interests = useMemo(() => params.getAll("interest_id"), [params]);
    const tags = useMemo(() => params.getAll("tag_id"), [params]);
    const load = useCallback(
        async (signal: AbortSignal) => {
            // The endpoints take one ID per facet. Union the matches within each facet.
            const topics = interests.length ? interests : [undefined];
            const keywords = tags.length ? tags : [undefined];
            const [directories, pages] = await Promise.all([
                Promise.all(
                    kind === "canvas" || tags.length
                        ? []
                        : topics.map((interest_id) =>
                              boards.listBoards("", false, undefined, signal, {
                                  interest_id,
                                  limit: 7,
                              }),
                          ),
                ),
                Promise.all(
                    kind === "board"
                        ? []
                        : topics.flatMap((interest_id) =>
                              keywords.map((tag_id) =>
                                  feed.listCanvases(
                                      { kind: "plaza" },
                                      { interest_id, tag_id },
                                      signal,
                                  ),
                              ),
                          ),
                ),
            ]);
            const directory = new Map(
                directories.flatMap((page) =>
                    page.items.map((board) => [board.id, board] as const),
                ),
            );
            const publications = new Map(
                pages.flatMap((page) => page.items.map((item) => [item.canvas.id, item] as const)),
            );
            const posts = [...publications.values()].sort(
                (a, b) => Date.parse(b.published_at) - Date.parse(a.published_at),
            );
            return arrange([...directory.values()], posts, seed);
        },
        [boards, feed, interests, tags, kind, seed],
    );
    return useCommunityQuery(JSON.stringify([kind, interests, tags]), load, feedError, enabled);
}
