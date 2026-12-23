import { createContext, useContext, useMemo, useRef, type ReactNode } from "react";

import type { CanvasCamera } from "../canvas/canvasRules";

type SnapshotCache = Map<string, string>;
const Context = createContext<SnapshotCache | null>(null);
type SavedPosition = { camera: CanvasCamera; width: number; height: number };
const Positions = createContext<Map<string, SavedPosition> | null>(null);
export const useCanvasPositions = () => useContext(Positions);

/** Replace only account-owned pixels; preserve the mounted page and user input. */
export function CanvasSnapshotCacheProvider({
    children,
    owner,
}: {
    children: ReactNode;
    owner: string | number;
}) {
    const cache = useMemo<SnapshotCache>(() => new Map(), [owner]);
    const positions = useMemo(() => new Map<string, SavedPosition>(), [owner]);
    return (
        <Positions.Provider value={positions}>
            <Context.Provider value={cache}>{children}</Context.Provider>
        </Positions.Provider>
    );
}
export function useCanvasSnapshotCache() {
    const shared = useContext(Context);
    const local = useRef<SnapshotCache>(new Map());
    return shared ?? local.current;
}
