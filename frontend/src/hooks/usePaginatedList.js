import { useCallback, useEffect, useRef, useState } from "react";
import api, { formatApiErrorDetail } from "../lib/api";

export const PAGE_SIZE = 50;

export default function usePaginatedList(path) {
    const [items, setItems] = useState(null);
    const [hasMore, setHasMore] = useState(true);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState("");
    const offset = useRef(0);
    const busy = useRef(false);
    const active = useRef(false);

    const loadMore = useCallback(async () => {
        if (busy.current || !active.current) return;
        busy.current = true;
        setLoading(true);
        setError("");
        try {
            const { data } = await api.get(path, { params: { limit: PAGE_SIZE, offset: offset.current } });
            if (!active.current) return;
            offset.current += data.length;
            setItems((previous) => {
                const merged = new Map((previous || []).map((item) => [item.id, item]));
                data.forEach((item) => merged.set(item.id, item));
                return [...merged.values()];
            });
            setHasMore(data.length === PAGE_SIZE);
        } catch (err) {
            if (active.current) {
                setError(formatApiErrorDetail(err));
                setItems((previous) => previous || []);
            }
        } finally {
            busy.current = false;
            if (active.current) setLoading(false);
        }
    }, [path]);

    useEffect(() => {
        active.current = true;
        loadMore();
        return () => { active.current = false; };
    }, [loadMore]);

    const removeItem = (id) => {
        offset.current = Math.max(0, offset.current - 1);
        setItems((previous) => previous.filter((item) => item.id !== id));
    };
    return { items, setItems, hasMore, loading, error, loadMore, removeItem };
}
