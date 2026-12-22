import type { FeedItem } from "../api/canvasFeed/canvasFeedApi";

export type PlazaStory = {
    slug: string;
    title: string;
    board: string;
    tags: string[];
    item?: FeedItem;
};
export type PlazaSpread = { stories: PlazaStory[]; more: PlazaStory[] };

export function plazaSpread(canvases: PlazaStory[]): PlazaSpread {
    const split = canvases.length === 5 ? 3 : 4;
    return { stories: canvases.slice(0, split), more: canvases.slice(split, 7) };
}
