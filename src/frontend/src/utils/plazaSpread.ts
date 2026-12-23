import type { FeedItem } from "../api/canvasFeed/canvasFeedApi";

export type PlazaStory = {
    slug: string;
    title: string;
    summary: string;
    board: string;
    shelf: string;
    authorId: number | null;
    publishedAt: string;
    stats?: { views: number; likes: number };
    tags: string[];
    item?: FeedItem;
};
export type PlazaBoard = {
    slug: string;
    name: string;
    description: string;
    interestId: string;
    diameter: number;
    offset: number;
    alignStart: boolean;
};
export type PlazaSpread = {
    stories: PlazaStory[];
    more: PlazaStory[];
};

export function plazaSpread(canvases: PlazaStory[]): PlazaSpread {
    const split = canvases.length === 5 ? 3 : 4;
    return { stories: canvases.slice(0, split), more: canvases.slice(split, 7) };
}
