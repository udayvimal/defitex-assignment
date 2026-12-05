import { useCallback } from "react";
import { useSearchParams } from "react-router-dom";

export function useOpenCandidate() {
  const [params, setParams] = useSearchParams();
  return useCallback(
    (id: number) => {
      const next = new URLSearchParams(params);
      next.set("candidate", String(id));
      setParams(next);
    },
    [params, setParams],
  );
}
