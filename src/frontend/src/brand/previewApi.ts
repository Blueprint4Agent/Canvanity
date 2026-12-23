import { BoardRequestError } from "../api/boards/boardsApi";
import { FeedRequestError } from "../api/canvasFeed/canvasFeedError";
import type { CommunityApi } from "../hooks/api/useCommunityApi";
import { author, createExamples, interests, makeBoard } from "./examples";

function page<T>(rows: T[], cursor?: string | null, limit = 6) {
    const start = Number(cursor ?? 0);
    const end = start + limit;
    return { items: rows.slice(start, end), next_cursor: end < rows.length ? String(end) : null };
}

/** Private to one mounted preview. Nothing falls through to a live API. */
export function createPreviewApi(): CommunityApi {
    const { homes, tags, posts } = createExamples();
    let nextId = homes.length + 1;
    const byId = (id: string) => {
        const home = homes.find((item) => item.board.id === id);
        if (!home) throw new BoardRequestError("BOARD_NOT_FOUND");
        return home;
    };
    return {
        interests: { getInterests: async () => interests },
        boards: {
            async readBoardMedia() {
                throw new BoardRequestError("BOARD_NOT_FOUND");
            },
            async listBoards(q, mine, cursor, _signal, { interest_id, limit } = {}) {
                return page(
                    homes
                        .filter((home) => !mine || home.board.owner_id === author.id)
                        .map((home) => home.board)
                        .filter((board) => !interest_id || board.interest_ids.includes(interest_id))
                        .filter((board) =>
                            board.name.toLocaleLowerCase().includes(q.toLocaleLowerCase()),
                        ),
                    cursor,
                    limit,
                );
            },
            async getBoardHome(slug) {
                const home = homes.find((item) => item.board.slug === slug);
                if (!home) throw new BoardRequestError("BOARD_NOT_FOUND");
                return { ...home };
            },
            async createBoard(input) {
                if (homes.some((home) => home.board.slug === input.slug))
                    throw new BoardRequestError("BOARD_SLUG_TAKEN");
                const home = makeBoard(input, nextId++);
                homes.unshift(home);
                return home.board;
            },
            async joinBoard(id) {
                const home = byId(id);
                const grade = home.grades[0];
                home.membership = {
                    status: "active",
                    role: "member",
                    grade_id: grade.id,
                    grade_name: grade.name,
                };
            },
            async leaveBoard(id) {
                byId(id).membership = null;
            },
            async deleteEmptyBoard(id) {
                homes.splice(homes.indexOf(byId(id)), 1);
            },
        },
        feed: {
            async listCanvases(source, { interest_id, tag_id, cursor }) {
                return page(
                    posts.filter(
                        ({ board, shelf, canvas }) =>
                            (source.kind === "plaza" ||
                                (source.kind === "board" ? board.id : shelf.id) === source.id) &&
                            (!interest_id ||
                                byId(board.id).board.interest_ids.includes(interest_id)) &&
                            (!tag_id || canvas.tags.some((tag) => tag.id === tag_id)),
                    ),
                    cursor,
                );
            },
            async searchTags(q) {
                return tags.filter((tag) => tag.name.includes(q.trim()));
            },
            async getShelf(id) {
                for (const home of homes) {
                    const shelf = home.shelves.find((item) => item.id === id);
                    if (shelf) return { ...shelf, board_id: home.board.id, is_visible: true };
                }
                throw new FeedRequestError("inaccessible");
            },
        },
    };
}
