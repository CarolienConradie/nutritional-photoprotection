import { useMemo, useState } from "react";
import { useApi } from "../lib/api";
import { Code, Loading, PageHead, Panel, Table, Tag, Td } from "../components/UI";

type Trial = {
  family_key: string; family_label: string; design: string; n_randomised: number | null;
  country: string | null; publications: number; arms: number; confounded: boolean | null;
  pmids: string | null;
};

export default function Evidence() {
  const { data, error } = useApi<Trial[]>("/api/trials");
  const [design, setDesign] = useState("all");
  const [q, setQ] = useState("");
  const filtered = useMemo(() => (data ?? []).filter(
    (t) => (design === "all" || t.design === design) &&
      (q === "" || (t.family_key + t.family_label).toLowerCase().includes(q.toLowerCase()))
  ), [data, design, q]);
  if (!data) return <Loading error={error} />;
  const designs = [...new Set(data.map((t) => t.design))];

  return (
    <>
      <PageHead title="Evidence" lede={<>Every trial in the database, with the publications that
        report it. A trial appearing with more than one publication is a case where counting
        papers would have double-counted the evidence.</>} />
      <div className="flex gap-3 mb-4 flex-wrap items-center">
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search trials…"
          className="bg-[var(--color-panel)] border border-[var(--color-line)] rounded-md
                     px-3 py-1.5 text-sm min-w-[220px]" />
        <select value={design} onChange={(e) => setDesign(e.target.value)}
          className="bg-[var(--color-panel)] border border-[var(--color-line)] rounded-md
                     px-3 py-1.5 text-sm">
          <option value="all">All designs</option>
          {designs.map((d) => <option key={d} value={d}>{d}</option>)}
        </select>
        <span className="text-xs text-[var(--color-muted)]">
          {filtered.length} of {data.length} trials
        </span>
      </div>
      <Panel>
        <Table head={["Trial", "Description", "Design", "n", "Pubs", "Arms", "Flags", "PMIDs"]}>
          {filtered.map((t) => (
            <tr key={t.family_key}>
              <Td><Code>{t.family_key}</Code></Td>
              <Td className="whitespace-normal max-w-[30ch] text-[13px]">{t.family_label}</Td>
              <Td>{t.design}</Td>
              <Td num>{t.n_randomised ?? "—"}</Td>
              <Td num>{t.publications}</Td>
              <Td num>{t.arms}</Td>
              <Td>
                <span className="flex gap-1.5 flex-wrap">
                  {t.publications > 1 && <Tag tone="warn">{t.publications} papers, 1 trial</Tag>}
                  {t.confounded && <Tag tone="null">multi-ingredient</Tag>}
                  {t.design.startsWith("rct") ? <Tag tone="good">randomised</Tag>
                    : <Tag tone="null">uncontrolled</Tag>}
                </span>
              </Td>
              <Td className="text-[11.5px] text-[var(--color-muted)]">{t.pmids}</Td>
            </tr>
          ))}
        </Table>
      </Panel>
      <p className="text-[13px] text-[var(--color-muted)] mt-3 max-w-[80ch]">
        Every extracted value carries field-level provenance recording where it came from — table,
        figure or abstract — and whether it was reported, derived, imputed or read off a plot. No
        value in this database is high confidence: all are abstract- or full-text-derived and
        marked as such.
      </p>
    </>
  );
}
