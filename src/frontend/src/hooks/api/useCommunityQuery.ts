import { useCallback, useEffect, useState } from "react";
import { useAuthContext } from "../useAuth";
import { useServerConnectivity } from "../connectivity/useServerConnectivity";

export function useCommunityQuery<T, E extends string>(
    queryKey: string,
    load: (signal: AbortSignal) => Promise<T>,
    errorCode: (error: unknown) => E,
    enabled = true,
) {
    const { user, loading: authLoading } = useAuthContext();
    const { isDesktop, status } = useServerConnectivity();
    const available = enabled && !authLoading && (!isDesktop || status === "online");
    const key = JSON.stringify([user?.id ?? null, queryKey]);
    const [snapshot, setSnapshot] = useState<{
        key: string;
        data?: T;
        error?: E;
        loading: boolean;
    } | null>(null);
    const [revision, setRevision] = useState(0);
    const reload = useCallback(() => setRevision((value) => value + 1), []);
    useEffect(() => {
        if (!available) {
            setSnapshot(null);
            return;
        }
        const controller = new AbortController();
        setSnapshot({ key, loading: true });
        void load(controller.signal)
            .then((data) => {
                if (!controller.signal.aborted) setSnapshot({ key, data, loading: false });
            })
            .catch((error: unknown) => {
                if (!controller.signal.aborted)
                    setSnapshot({ key, error: errorCode(error), loading: false });
            });
        return () => controller.abort();
    }, [key, available, revision, load, errorCode]);
    const current = snapshot?.key === key && available ? snapshot : null;
    return {
        data: current?.data,
        error: current?.error,
        loading: authLoading || (current?.loading ?? available),
        available,
        reload,
    };
}
