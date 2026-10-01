import { useApi, STATIC_API, type Manifest } from "../lib/api";

/** Says, on a static build, that the numbers are a snapshot rather than live queries.
 *
 * A published copy of this dashboard reads exported JSON. Without this the page would look
 * identical to the live one while quietly ageing, which is the sort of claim the rest of the
 * project is careful not to make. Renders nothing when the API is live. */
export default function SnapshotNotice() {
  // Hooks cannot be called conditionally, so the request is always made and the result is
  // ignored when the API is live. resolve() leaves this path alone outside static mode, and
  // an absent manifest simply leaves `data` null.
  const { data } = useApi<Manifest>("/api/manifest");
  if (!STATIC_API || !data) return null;

  const generated = new Date(data.generated);
  const day = Number.isNaN(generated.getTime())
    ? data.generated
    : generated.toISOString().slice(0, 10);

  return (
    <div className="border-b border-[var(--color-line)] bg-[var(--color-panel)]">
      <div className="max-w-[1140px] mx-auto px-6 py-2 text-[12.5px] text-[var(--color-muted)]">
        <strong className="text-[var(--color-ink)]">Static snapshot.</strong>{" "}
        Exported {day} from commit <code>{data.commit}</code> — these are the API's answers at
        that moment, not live queries. Food search covers the top {data.foods_limit} foods per
        nutrient rather than all 7,730.
      </div>
    </div>
  );
}
