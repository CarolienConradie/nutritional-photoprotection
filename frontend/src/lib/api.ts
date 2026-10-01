import { useEffect, useState } from "react";

/** True when the app was built to read exported JSON instead of talking to the API.
 *
 * `npm run build:static` sets VITE_STATIC_API=1 and scripts/export_static_api.py writes the
 * files. Nothing else in the app changes: every page still asks for "/api/overview", and
 * resolve() turns that into the file that holds the answer. */
export const STATIC_API = import.meta.env.VITE_STATIC_API === "1";

/** Map an API path to whatever actually serves it.
 *
 * A static host ignores query strings -- "/api/foods?nutrient=DHA" and "/api/foods" are the
 * same request for a file -- so the parameterised endpoints get one file per value, and the
 * page narrows within it. BASE_URL keeps this working when the site is served from a
 * subpath rather than a domain root. */
export function resolve(path: string): string {
  if (!STATIC_API) return path;
  const [endpoint, query] = path.split("?");
  const params = new URLSearchParams(query ?? "");
  const base = import.meta.env.BASE_URL ?? "/";
  const file =
    endpoint === "/api/foods" ? `foods-${params.get("nutrient") ?? "EPA"}` :
    endpoint === "/api/foods/combined" ? "foods-combined" :
    endpoint.replace(/^\/api\//, "");
  return `${base}api/${file}.json`;
}

/** Provenance of a static build: when it was generated and from which commit. */
export type Manifest = {
  generated: string; commit: string; files: number; foods_limit: number;
  caveats: string[];
};

/** Every number in this app comes from the API. Nothing is hard-coded in the UI. */
async function fetchJSON<T>(path: string, signal?: AbortSignal): Promise<T> {
  const r = await fetch(resolve(path), { signal });
  if (!r.ok) {
    // The API answers 503 with a JSON `detail` when a generated report is missing; that
    // sentence is far more useful to a reader than the bare status code.
    const detail = await r
      .json()
      .then((b) => (b as { detail?: string }).detail)
      .catch(() => undefined);
    throw new Error(detail ?? `${path} returned ${r.status}`);
  }
  return r.json() as Promise<T>;
}

type ApiState<T> = { path: string; data: T | null; error: string | null; loading: boolean };

export function useApi<T>(path: string) {
  const [state, setState] = useState<ApiState<T>>(
    () => ({ path, data: null, error: null, loading: true }),
  );

  // Clear the previous path's result during render rather than in the effect. React
  // documents this for state derived from a changed input, and it means no frame ever shows
  // one endpoint's data under another endpoint's page.
  if (state.path !== path) {
    setState({ path, data: null, error: null, loading: true });
  }

  useEffect(() => {
    const controller = new AbortController();
    fetchJSON<T>(path, controller.signal)
      .then((d) => setState((s) => (s.path === path
        ? { path, data: d, error: null, loading: false } : s)))
      .catch((e) => {
        // An abort is this effect tearing down, not a failure worth reporting.
        if (e.name === "AbortError") return;
        setState((s) => (s.path === path
          ? { path, data: null, error: e.message, loading: false } : s));
      });
    return () => controller.abort();
  }, [path]);

  // `loading` is tracked, not inferred. Deriving it as `!data && !error` made any falsy but
  // valid payload -- 0, "", or a JSON null -- look like a request still in flight.
  return { data: state.data, error: state.error, loading: state.loading };
}

export const pct = (n: number, d = 1) => `${n > 0 ? "+" : ""}${n.toFixed(d)}%`;
export const num = (n: number | null | undefined, d = 0) =>
  n === null || n === undefined ? "—" : Number(n).toLocaleString(undefined,
    { minimumFractionDigits: d, maximumFractionDigits: d });
