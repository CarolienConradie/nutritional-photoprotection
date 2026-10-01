import type { ReactNode } from "react";

export function Panel({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <div className={`bg-[var(--color-panel)] border border-[var(--color-line)] rounded-lg p-5 overflow-x-auto ${className}`}>
      {children}
    </div>
  );
}

export function Stat({ value, label, highlight = false }:
  { value: ReactNode; label: ReactNode; highlight?: boolean }) {
  return (
    <div className={`bg-[var(--color-panel)] border rounded-lg px-4 py-3 ${
      highlight ? "border-[var(--color-accent)]" : "border-[var(--color-line)]"}`}>
      <div className={`text-2xl font-semibold tracking-tight tabular ${
        highlight ? "text-[var(--color-accent)]" : ""}`}>{value}</div>
      <div className="text-xs text-[var(--color-muted)] mt-1 leading-snug">{label}</div>
    </div>
  );
}

export function PageHead({ title, lede, note }:
  { title: string; lede?: ReactNode; note?: ReactNode }) {
  return (
    <div className="mb-6">
      <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
      {lede && <p className="text-[var(--color-muted)] mt-2 max-w-[78ch] text-[15px]">{lede}</p>}
      {note && (
        <div className="mt-4 border-l-[3px] border-[var(--color-warn)] pl-3 py-2 text-[13.5px]
                        text-[var(--color-muted)] bg-[color-mix(in_srgb,var(--color-warn)_7%,transparent)]">
          {note}
        </div>
      )}
    </div>
  );
}

export function Tag({ children, tone = "neutral" }:
  { children: ReactNode; tone?: "neutral" | "good" | "warn" | "null" }) {
  const map = {
    neutral: "border-[var(--color-line)] text-[var(--color-muted)]",
    good: "border-[var(--color-accent)] text-[var(--color-accent)]",
    warn: "border-[var(--color-warn)] text-[var(--color-warn)]",
    null: "border-[var(--color-line)] text-[var(--color-muted)] opacity-70",
  } as const;
  return (
    <span className={`text-[11px] px-2 py-[2px] rounded-full border whitespace-nowrap ${map[tone]}`}>
      {children}
    </span>
  );
}

export function Table({ head, children, caption }:
  { head: ReactNode[]; children: ReactNode; caption?: string }) {
  return (
    <table className="w-full text-[13.5px] border-collapse">
      {caption && <caption className="sr-only">{caption}</caption>}
      <thead>
        {/* scope="col" so a screen reader announces the column heading with each cell. */}
        <tr>{head.map((h, i) => (
          <th key={i} scope="col"
              className="text-left px-2.5 py-2 border-b border-[var(--color-line)]
                         text-[11px] uppercase tracking-wider font-semibold
                         text-[var(--color-muted)] whitespace-nowrap">{h}</th>
        ))}</tr>
      </thead>
      <tbody>{children}</tbody>
    </table>
  );
}

export const Td = ({ children, num = false, className = "" }:
  { children?: ReactNode; num?: boolean; className?: string }) => {
  // Cells default to one line, but a caller asking for wrapping must actually get it. With both
  // whitespace-nowrap and whitespace-normal on the element, the stylesheet's order decides, not
  // the class order -- and nowrap won, so max-w-* cells spilled into the next column.
  const wrap = /(^|\s)whitespace-/.test(className) ? "" : "whitespace-nowrap";
  return (
    <td className={`px-2.5 py-2 border-b border-[var(--color-line)] ${wrap}
                    ${num ? "text-right tabular font-[var(--font-mono)] text-[12.5px]" : ""} ${className}`}>
      {children}
    </td>
  );
};

export const Code = ({ children }: { children: ReactNode }) => (
  <code className="font-[var(--font-mono)] text-[12.5px] px-1.5 py-[1px] rounded
                   bg-[color-mix(in_srgb,var(--color-ink)_7%,transparent)]">{children}</code>
);

export function Loading({ error }: { error?: string | null }) {
  // role="alert" / role="status" so a screen reader is told about the failure or the wait
  // instead of being left on a silently empty page.
  if (error) return (
    <Panel><div role="alert" className="text-[var(--color-warn)] text-sm">
      Could not load: {error}. Is the API running on :8137 and <Code>npi_dev</Code> populated?
    </div></Panel>
  );
  return (
    <div role="status" className="text-[var(--color-muted)] text-sm py-8">Loading…</div>
  );
}

/** A reusable forest plot. Used for both effect sizes and percent changes. */
export function Forest({ rows, xLabel, zero = 0, label }: {
  rows: { label: string; value: number; lo?: number; hi?: number; sub?: string; muted?: boolean;
          dashed?: boolean }[];
  xLabel: string; zero?: number; label?: string;
}) {
  if (!rows.length) return <div className="text-[var(--color-muted)] text-sm">No data.</div>;
  const W = 860, rowH = 38, pad = { l: 250, r: 30, t: 16, b: 40 };
  const H = pad.t + rows.length * rowH + pad.b;
  const lo = Math.min(zero, ...rows.map((r) => r.lo ?? r.value));
  const hi = Math.max(...rows.map((r) => r.hi ?? r.value));
  const x = (v: number) => pad.l + ((v - lo) / (hi - lo || 1)) * (W - pad.l - pad.r);
  const title = label ?? `Forest plot of ${xLabel}`;
  return (
    <>
    {/* role="img" plus a <title> so the chart has an accessible name; without one a screen
        reader meets an unlabelled graphic. The equivalent numbers follow in a table below. */}
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" style={{ maxWidth: W }}
         role="img" aria-label={title}>
      <title>{title}</title>
      {/* The zero line decides whether an interval excludes no effect, which is the entire
          point of the chart, so it uses ink rather than the 1.3:1 border token. */}
      <line x1={x(zero)} x2={x(zero)} y1={pad.t - 6} y2={H - pad.b + 6}
            stroke="var(--color-ink)" strokeWidth={1.5} strokeOpacity={0.55} />
      {rows.map((r, i) => {
        const y = pad.t + i * rowH + rowH / 2;
        const col = r.muted ? "var(--color-muted)" : "var(--color-accent)";
        return (
          <g key={i}>
            <text x={pad.l - 12} y={y + 3} textAnchor="end" fontSize={12.5} fill="var(--color-ink)">
              {r.label}
            </text>
            {r.sub && <text x={pad.l - 12} y={y + 17} textAnchor="end" fontSize={10.5}
                            fill="var(--color-muted)">{r.sub}</text>}
            {r.lo !== undefined && r.hi !== undefined && (
              <line x1={x(r.lo)} x2={x(r.hi)} y1={y} y2={y} stroke={col} strokeWidth={2}
                    strokeDasharray={r.dashed ? "5 3" : undefined} />
            )}
            <circle cx={x(r.value)} cy={y} r={5} fill={col} />
            <title>{`${r.label}: ${r.value.toFixed(2)}${
              r.lo !== undefined ? ` (${r.lo.toFixed(2)} to ${r.hi!.toFixed(2)})` : ""}`}</title>
          </g>
        );
      })}
      {[lo, zero, hi].map((v, i) => (
        <text key={i} x={x(v)} y={H - 16} textAnchor="middle" fontSize={11}
              fill="var(--color-muted)">{v.toFixed(1)}</text>
      ))}
      <text x={(pad.l + W - pad.r) / 2} y={H - 2} textAnchor="middle" fontSize={11.5}
            fill="var(--color-muted)">{xLabel}</text>
    </svg>
    {/* The same values as a table, reachable by screen reader and keyboard. An SVG <title>
        inside a <g> gives a mouse tooltip but is not dependably announced. */}
    <details className="mt-2">
      <summary className="text-[12px] text-[var(--color-muted)] cursor-pointer">
        {title} — as a table
      </summary>
      <div className="mt-2 overflow-x-auto">
        <Table head={["Row", "Estimate", "95% CI"]} caption={title}>
          {rows.map((r, i) => (
            <tr key={i}>
              <Td>{r.label}{r.sub ? ` (${r.sub})` : ""}</Td>
              <Td num>{r.value.toFixed(2)}</Td>
              <Td num>
                {r.lo !== undefined && r.hi !== undefined
                  ? `${r.lo.toFixed(2)} to ${r.hi.toFixed(2)}`
                  : "not estimable"}
              </Td>
            </tr>
          ))}
        </Table>
      </div>
    </details>
    </>
  );
}
