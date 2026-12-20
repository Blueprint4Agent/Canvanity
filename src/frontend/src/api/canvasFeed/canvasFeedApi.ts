import type { components, paths } from "../generated/openapi";
import { apiClient, getAuthHeader } from "../http";
import { rejectFeed } from "./canvasFeedError";

export type FeedItem = components["schemas"]["CanvasFeedItem"];
export type FeedPage = components["schemas"]["CanvasFeedResponse"];
export type FeedTag = components["schemas"]["TagResponse"];
type Query = NonNullable<paths["/api/v1/canvases"]["get"]["parameters"]["query"]>;
export type FeedSource = { kind: "plaza" } | { kind: "shelf" | "board"; id: string };

export async function listCanvases(
    source: FeedSource,
    filters: Pick<Query, "cursor" | "interest_id" | "tag_id">,
    signal: AbortSignal,
): Promise<FeedPage> {
    const query = { ...filters, limit: source.kind === "plaza" ? 7 : 6, sort: "latest" as const };
    const options = { signal, cache: "no-store" as const, headers: getAuthHeader() };
    const { data, response, error } =
        source.kind === "shelf"
            ? await apiClient.GET("/api/v1/shelves/{shelf_id}/canvases", {
                  ...options,
                  params: { query, path: { shelf_id: source.id } },
              })
            : source.kind === "board"
              ? await apiClient.GET("/api/v1/boards/{board_id}/canvases", {
                    ...options,
                    params: { query, path: { board_id: source.id } },
                })
              : await apiClient.GET("/api/v1/canvases", { ...options, params: { query } });
    if (!data) rejectFeed(response.status, error);
    return data;
}

export async function searchTags(q: string, signal: AbortSignal): Promise<FeedTag[]> {
    const { data, error, response } = await apiClient.GET("/api/v1/tags", {
        params: { query: { q, limit: 20 } },
        signal,
        cache: "no-store",
        headers: getAuthHeader(),
    });
    if (!data) rejectFeed(response.status, error);
    return data.items;
}

export async function getShelf(id: string, signal: AbortSignal) {
    const { data, error, response } = await apiClient.GET("/api/v1/shelves/{shelf_id}", {
        params: { path: { shelf_id: id } },
        signal,
        cache: "no-store",
        headers: getAuthHeader(),
    });
    if (!data) rejectFeed(response.status, error);
    return data.shelf;
}
