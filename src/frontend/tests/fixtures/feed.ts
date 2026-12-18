import type { components } from "../../src/api/generated/openapi";

export const tag = { id: "60000000-0000-4000-8000-000000000001", name: "sketch" };
export const feedItems: components["schemas"]["CanvasFeedItem"][] = [
    ["The art of noticing", "A quick sketch from my walk along the river."],
    ["Notes from the studio", "The materials and small decisions behind this week's work."],
    ["Morning light", "A study of shadows seen from the same window."],
    ["작은 정원", "베란다의 식물을 그림으로 기록했습니다."],
    ["Books on the nightstand", "A collection of passages I keep coming back to."],
    ["여행의 조각", "오래된 거리와 골목에서 만난 장면들."],
].map(([title, summary], i) => ({
    board: {
        id: "10000000-0000-4000-8000-000000000001",
        slug: "agent-lab",
        name: "에이전트 연구소",
    },
    shelf: { id: "30000000-0000-4000-8000-000000000002", slug: "general", name: "자유 이야기" },
    canvas: {
        id: `40000000-0000-4000-8000-00000000000${i}`,
        board_id: "10000000-0000-4000-8000-000000000001",
        shelf_id: "30000000-0000-4000-8000-000000000002",
        author_id: 1,
        title,
        summary,
        visibility: "public",
        status: "published",
        tags: [tag],
    },
    view: "publication",
    publication_revision: 1,
    source_metadata_revision: 1,
    source_document_revision: 1,
    published_at: `2026-12-${18 - i}T12:00:00Z`,
}));
