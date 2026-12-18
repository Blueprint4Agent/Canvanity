import type { components } from "../generated/openapi";

type CanvasCode = components["schemas"]["CanvasErrorDetail"]["error"];
export type FeedError = "unavailable" | "inaccessible" | "invalidCursor";

export class FeedRequestError extends Error {
    constructor(public readonly reason: FeedError) {
        super(reason);
    }
}

export function rejectFeed(status: number, error: unknown): never {
    if ([401, 403, 404].includes(status)) throw new FeedRequestError("inaccessible");
    const cursorCode: CanvasCode = "CANVAS_INVALID_CURSOR";
    if (status === 422 && error && typeof error === "object" && "detail" in error) {
        const detail = error.detail;
        if (
            detail &&
            typeof detail === "object" &&
            "error" in detail &&
            detail.error === cursorCode
        )
            throw new FeedRequestError("invalidCursor");
    }
    throw new FeedRequestError("unavailable");
}

export function feedError(error: unknown): FeedError {
    return error instanceof FeedRequestError ? error.reason : "unavailable";
}
