import { useEffect, useState } from "react";

/** Every number in this app comes from the API. Nothing is hard-coded in the UI. */
export async function fetchJSON<T>(path: string): Promise<T> {
  const r = await fetch(path);
  if (!r.ok) throw new Error(`${path} returned ${r.status}`);
  return r.json() as Promise<T>;
}

export function useApi<T>(path: string) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    setData(null);
    setError(null);
    fetchJSON<T>(path)
      .then((d) => live && setData(d))
      .catch((e) => live && setError(e.message));
    return () => {
      live = false;
    };
  }, [path]);
  return { data, error, loading: !data && !error };
}

export const pct = (n: number, d = 1) => `${n > 0 ? "+" : ""}${n.toFixed(d)}%`;
export const num = (n: number | null | undefined, d = 0) =>
  n === null || n === undefined ? "—" : Number(n).toLocaleString(undefined,
    { minimumFractionDigits: d, maximumFractionDigits: d });
