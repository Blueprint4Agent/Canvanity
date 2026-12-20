import { describe, expect, it } from "vitest";
import { createPreviewSpread } from "../../../brand/examples";

describe("Plaza preview", () => {
    it.each([
        [0, 5],
        [0.4, 6],
        [0.6, 6],
        [0.999, 7],
    ])("mixes boards and canvases when the sample is %s", (sample, count) => {
        const { stories, more } = createPreviewSpread(() => sample);
        const all = [...stories, ...more];
        expect(all).toHaveLength(count);
        expect(new Set(all.map((story) => story.title)).size).toBe(count);
        expect(new Set(stories.map((story) => story.kind))).toEqual(new Set(["board", "canvas"]));
        for (const row of [stories, more]) {
            expect(new Set(row.map((story) => story.slug)).size).toBe(row.length);
        }
        expect(stories.findIndex((story) => story.slug === "weekend")).toBeLessThan(2);
    });
});
