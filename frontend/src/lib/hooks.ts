import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { ApiError, DATA_CHANGED } from "@/lib/api";

interface Loaded<T> {
  key: string;
  data: T | null;
  error: ApiError | null;
}

export function useData<T>(load: () => Promise<T>, deps: unknown[]) {
  const loadRef = useRef(load);
  useLayoutEffect(() => {
    loadRef.current = load;
  });
  const [version, setVersion] = useState(0);
  const [state, setState] = useState<Loaded<T>>({ key: "", data: null, error: null });
  const key = `${JSON.stringify(deps)}#${version}`;

  useEffect(() => {
    let cancelled = false;
    loadRef.current().then(
      (data) => !cancelled && setState({ key, data, error: null }),
      (e: unknown) =>
        !cancelled &&
        setState((s) => ({
          key,
          data: s.data,
          error: e instanceof ApiError ? e : new ApiError(0, "network", "Could not reach the server."),
        })),
    );
    return () => {
      cancelled = true;
    };
  }, [key]);

  const reload = useCallback(() => setVersion((v) => v + 1), []);

  useEffect(() => {
    window.addEventListener(DATA_CHANGED, reload);
    return () => window.removeEventListener(DATA_CHANGED, reload);
  }, [reload]);

  return { data: state.data, error: state.error, loading: state.key !== key, reload };
}

export function useDebounced<T>(value: T, ms = 250): T {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return v;
}
