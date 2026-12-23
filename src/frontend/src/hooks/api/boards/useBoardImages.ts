import { useEffect, useState } from "react";
import type { BoardSummary } from "./useBoards";
import { useCommunityApi } from "../useCommunityApi";

// Keep authenticated media scoped to the current result page, including its minimap.
export function useBoardImages(boards?: BoardSummary[]): Map<string, string> | undefined {
    const { readBoardMedia } = useCommunityApi().boards;
    const [images, setImages] = useState<{ boards: BoardSummary[]; urls: Map<string, string> }>();
    useEffect(() => {
        if (!boards?.some((board) => board.avatar || board.cover)) return;
        const controller = new AbortController();
        const urls = new Map<string, string>();
        for (const board of boards) {
            const media = board.avatar ?? board.cover;
            if (!media) continue;
            const slot = board.avatar ? "avatar" : "cover";
            void readBoardMedia(board.id, slot, media.id, controller.signal)
                .then((blob) => {
                    if (controller.signal.aborted) return;
                    urls.set(board.id, URL.createObjectURL(blob));
                    setImages({ boards, urls: new Map(urls) });
                })
                .catch(() => {
                    // A removed or inaccessible picture leaves the board initial in place.
                });
        }
        return () => {
            controller.abort();
            urls.forEach((url) => URL.revokeObjectURL(url));
        };
    }, [boards, readBoardMedia]);
    return images && images.boards === boards ? images.urls : undefined;
}
