import { useCallback, useEffect, useState } from "react";
import { api } from "./api";

// Paged, searchable list from one endpoint. params: extra query values.
export function useList(path, { params = {}, enabled = true, pageSize = 20 } = {}) {
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [state, setState] = useState({ rows: [], count: 0, loading: enabled, error: "" });
  const [tick, setTick] = useState(0);
  const key = JSON.stringify(params);

  useEffect(() => setPage(1), [search, key]);

  useEffect(() => {
    if (!enabled) return;
    let alive = true;
    const q = new URLSearchParams({ page, page_size: pageSize, ...JSON.parse(key) });
    if (search.trim()) q.set("search", search.trim());
    setState((s) => ({ ...s, loading: true }));
    const timer = setTimeout(() => {
      api.get(`${path}?${q}`)
        .then((d) => alive && setState({ rows: d.results ?? d, count: d.count ?? (d.results ?? d).length, loading: false, error: "" }))
        .catch((e) => alive && setState((s) => ({ ...s, loading: false, error: e.message })));
    }, search ? 250 : 0);
    return () => { alive = false; clearTimeout(timer); };
  }, [path, page, search, key, enabled, pageSize, tick]);

  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { ...state, page, setPage, search, setSearch, reload, pageSize };
}
