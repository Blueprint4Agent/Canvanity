import { useEffect, useState } from "react";
import {
    readRecentAccounts,
    RECENT_ACCOUNTS_EVENT,
    RECENT_ACCOUNTS_KEY,
} from "../utils/recentAccounts";
export function useRecentAccounts(enabled = true) {
    const [accounts, setAccounts] = useState(() => (enabled ? readRecentAccounts() : []));
    useEffect(() => {
        if (!enabled) return;
        const refresh = () => setAccounts(readRecentAccounts());
        refresh();
        const onStorage = (event: StorageEvent) => {
            if (!event.key || event.key === RECENT_ACCOUNTS_KEY) refresh();
        };
        window.addEventListener(RECENT_ACCOUNTS_EVENT, refresh);
        window.addEventListener("storage", onStorage);
        return () => {
            window.removeEventListener(RECENT_ACCOUNTS_EVENT, refresh);
            window.removeEventListener("storage", onStorage);
        };
    }, [enabled]);
    return enabled ? accounts : [];
}
