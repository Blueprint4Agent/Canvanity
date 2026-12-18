import { act, renderHook, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { http, HttpResponse } from "msw";
import { server } from "../../mocks/server";
import * as api from "../../../api/canvasFeed/canvasFeedApi";
import { useCanvasFeedApi } from "../../../hooks/api/canvasFeed/useCanvasFeedApi";
import { setAccessToken, clearAccessToken } from "../../../store/session";

let owner = 1;
vi.mock("../../../hooks/useAuth", () => ({
    useAuthContext: () => ({ user: { id: owner }, loading: false }),
}));
vi.mock("../../../hooks/connectivity/useServerConnectivity", () => ({
    useServerConnectivity: () => ({ isDesktop: false, status: "online" }),
}));

describe("canvas publication feed", () => {
    afterEach(() => {
        vi.restoreAllMocks();
        clearAccessToken();
        owner = 1;
    });
    it("isolates accounts and ignores a late response after changing filters", async () => {
        // Given: the first filter is slow.
        let resolve!: (value: api.FeedPage) => void;
        const pending = new Promise<api.FeedPage>((done) => {
            resolve = done;
        });
        const load = vi
            .spyOn(api, "listCanvases")
            .mockReturnValueOnce(pending)
            .mockResolvedValueOnce({ items: [], next_cursor: "account-one" })
            .mockResolvedValueOnce({ items: [] });
        const { result, rerender } = renderHook(
            ({ interest }) => useCanvasFeedApi({ kind: "plaza" }, interest),
            { initialProps: { interest: "travel" }, wrapper: MemoryRouter },
        );
        // When: changing filters, then switching accounts.
        rerender({ interest: "daily" });
        await waitFor(() => expect(result.current.next).toBeDefined());
        await act(async () => {
            resolve({ items: [], next_cursor: "stale" });
            await pending;
        });
        expect(result.current.data?.next_cursor).toBe("account-one");
        expect(load.mock.calls[0][2].aborted).toBe(true);
        owner = 2;
        rerender({ interest: "daily" });
        // Then: old results are hidden immediately and the new query starts at the beginning.
        expect(result.current.data).toBeUndefined();
        await waitFor(() => expect(result.current.data?.items).toEqual([]));
        expect(result.current.next).toBeUndefined();
        expect(load.mock.calls[2][1].cursor).toBeUndefined();
    });
    it("uses the scoped endpoint and clears a page when access is revoked", async () => {
        // Given: the server grants the first page and rejects the second.
        setAccessToken("fixture");
        const requests: Request[] = [];
        server.use(
            http.get(/.*\/api\/v1\/shelves\/sample\/canvases$/, ({ request }) => {
                requests.push(request);
                return requests.length === 1
                    ? HttpResponse.json({ items: [], next_cursor: "next-page" })
                    : HttpResponse.json({ detail: { error: "CANVAS_NOT_FOUND" } }, { status: 404 });
            }),
        );
        const { result } = renderHook(() => useCanvasFeedApi({ kind: "shelf", id: "sample" }), {
            wrapper: MemoryRouter,
        });
        await waitFor(() => expect(result.current.next).toBeDefined());
        // When: requesting the next page.
        act(() => {
            result.current.next?.();
        });
        // Then: no stale page or cursor is displayed.
        await waitFor(() => expect(result.current.error).toBe("inaccessible"));
        expect(result.current.data).toBeUndefined();
        expect(requests[1].headers.get("Authorization")).toBe("Bearer fixture");
        expect(new URL(requests[1].url).searchParams.get("cursor")).toBe("next-page");
    });
});
