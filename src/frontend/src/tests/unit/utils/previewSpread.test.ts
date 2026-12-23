import { describe, expect, it } from "vitest";
import { createPreviewSpread, filterPreviewSpread } from "../../../brand/examples";

describe("Plaza preview", () => {
    it.each([
        [0, 5],
        [0.4, 6],
        [0.6, 6],
        [0.999, 7],
    ])("places distinct canvases in the four canvas groups for sample %s", (sample, count) => {
        const { stories, more, groups } = createPreviewSpread(() => sample);
        expect(stories.length + more.length).toBe(count);
        const combined = [
            ...stories,
            ...more,
            ...groups.popular,
            ...groups.subscriptions,
            ...groups.latest,
        ];
        expect(groups.latest.map((item) => item.title)).toEqual([
            "비가 그친 뒤, 서촌",
            "첫차를 타고 강릉으로",
            "을지로의 한글 간판들",
        ]);
        expect(new Set(combined.map((story) => story.title)).size).toBe(combined.length);
        expect(combined.every((story) => story.board && story.tags.length > 0)).toBe(true);
        for (const row of [stories, more]) {
            expect(new Set(row.map((story) => story.slug)).size).toBe(row.length);
        }
        expect(stories.findIndex((story) => story.slug === "weekend")).toBeLessThan(2);
    });

    it("varies board order and frames four smaller suggestions with two large covers", () => {
        const first = createPreviewSpread(() => 0);
        const next = createPreviewSpread(() => 0.999);
        const boards = first.groups.suggestedBoards;
        expect(new Set(boards.map((board) => board.slug)).size).toBe(6);
        expect(next.groups.suggestedBoards.map((board) => board.slug)).not.toEqual(
            boards.map((board) => board.slug),
        );
        for (const sample of [first, next]) {
            const sizes = sample.groups.suggestedBoards.map((board) => board.diameter);
            expect(new Set(sizes).size).toBe(6);
            expect(Math.max(...sizes.slice(1, 5))).toBeLessThan(Math.min(sizes[0], sizes[5]));
            expect(filterPreviewSpread(sample, new URLSearchParams())).toBe(sample);
        }
    });

    it("keeps only canvases when filtering or opening old board URLs", () => {
        const sample = createPreviewSpread();
        expect(filterPreviewSpread(sample, new URLSearchParams("kind=board"))).toBe(sample);
        const params = new URLSearchParams("interest_id=travel&interest_id=art");
        const { stories, more } = filterPreviewSpread(sample, params);
        expect([...stories, ...more]).toHaveLength(7);
        expect(stories[0].title).toBe("비가 그친 뒤, 서촌");
        expect(stories[1].title).toBe("첫차를 타고 강릉으로");
    });
});
