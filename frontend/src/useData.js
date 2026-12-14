import { useEffect, useState } from "react";
import { api } from "./api";

// Loads one API path. Pass enabled=false to skip (e.g. the role can't see it).
export function useData(path, enabled = true) {
  const [state, setState] = useState({ data: null, error: null, loading: enabled });
  useEffect(() => {
    if (!enabled) return;
    let alive = true;
    setState((s) => ({ ...s, loading: true }));
    api.get(path)
      .then((data) => alive && setState({ data, error: null, loading: false }))
      .catch((error) => alive && setState({ data: null, error, loading: false }));
    return () => { alive = false; };
  }, [path, enabled]);
  return state;
}
