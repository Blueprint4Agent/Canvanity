import { useCommunityApi } from "../useCommunityApi";
import { useCommunityQuery } from "../useCommunityQuery";
import { useCallback, useEffect, useRef, useState } from "react";
import {
    BoardRequestError,
    type BoardCreateInput,
    type BoardHome,
    type BoardSummary,
} from "../../../api/boards/boardsApi";
import { useAuthContext } from "../../useAuth";
import { useServerConnectivity } from "../../connectivity/useServerConnectivity";
export type { BoardCreateInput, BoardHome, BoardSummary } from "../../../api/boards/boardsApi";

function errorCode(error: unknown): string {
    return error instanceof BoardRequestError ? error.code : "BOARD_UNAVAILABLE";
}
export function useBoards({
    q = "",
    mine = false,
    cursor,
    interest_id,
    enabled = true,
    limit = 6,
}: {
    q?: string;
    mine?: boolean;
    cursor?: string;
    interest_id?: string;
    enabled?: boolean;
    limit?: number;
}) {
    const { listBoards } = useCommunityApi().boards;
    const load = useCallback(
        (signal: AbortSignal) => listBoards(q, mine, cursor, signal, { interest_id, limit }),
        [q, mine, cursor, interest_id, limit, listBoards],
    );
    return useCommunityQuery(
        JSON.stringify([q, mine, cursor, interest_id, limit]),
        load,
        errorCode,
        enabled,
    );
}
export function useBoardHome(slug: string) {
    const { getBoardHome } = useCommunityApi().boards;
    const load = useCallback(
        (signal: AbortSignal) => getBoardHome(slug, signal),
        [slug, getBoardHome],
    );
    return useCommunityQuery(slug, load, errorCode);
}
export function useBoardActions() {
    const { createBoard, deleteEmptyBoard, joinBoard, leaveBoard } = useCommunityApi().boards;
    const { user } = useAuthContext();
    const { isDesktop, status } = useServerConnectivity();
    const available = !!user && (!isDesktop || status === "online");
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const active = useRef<AbortController | null>(null);
    const owner = user?.id;
    const identity = useRef(owner);
    identity.current = owner;
    useEffect(() => {
        setBusy(false);
        setError(null);
        return () => {
            active.current?.abort();
            active.current = null;
        };
    }, [owner]);
    const submit = useCallback(
        async <T>(action: (signal: AbortSignal) => Promise<T>): Promise<T | undefined> => {
            if (!available || active.current) return undefined;
            const actor = identity.current;
            const controller = new AbortController();
            active.current = controller;
            setBusy(true);
            setError(null);
            try {
                const result = await action(controller.signal);
                return controller.signal.aborted || identity.current !== actor ? undefined : result;
            } catch (error: unknown) {
                if (!controller.signal.aborted) setError(errorCode(error));
                return undefined;
            } finally {
                if (active.current === controller) {
                    active.current = null;
                    setBusy(false);
                }
            }
        },
        [available],
    );
    return {
        busy,
        error,
        available,
        clearError: () => setError(null),
        create: (input: BoardCreateInput) => submit((signal) => createBoard(input, signal)),
        join: (id: string) =>
            submit(async (signal) => {
                await joinBoard(id, signal);
                return true;
            }),
        leave: (id: string) =>
            submit(async (signal) => {
                await leaveBoard(id, signal);
                return true;
            }),
        remove: (board: BoardSummary, slug: string) =>
            submit(async (signal) => {
                await deleteEmptyBoard(board.id, board.revision, slug, signal);
                return true;
            }),
    };
}
