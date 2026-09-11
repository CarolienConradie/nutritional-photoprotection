import { useMemo, useState } from "react";
import { useApi, num } from "../lib/api";
import { Code, Loading, PageHead, Panel, Stat, Table, Tag, Td } from "../components/UI";

type O = {
  records_screened: number; core_candidates: number; trials: number; publications: number;
  participants: number; inflation_avoided: number; outcomes: number; provenance_rows: number;
  controlled_effects: number; geo_datasets: number;
};

type Trial = {
  family_key: string; family_label: string; design: string; n_randomised: number | null;
  country: string | null; publications: number; arms: number; confounded: boolean | null;
  pmids: string | null;
};

export default function Evidence() {
  const { data, error } = useApi<Trial[]>("/api/trials");
  const { data: o } = useApi<O>("/api/overview");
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

      {o && (
        <div className="grid gap-3 mb-4 [grid-template-columns:repeat(auto-fit,minmax(160px,1fr))]">
          <Stat value={num(o.records_screened)} label="PubMed records screened" />
          <Stat value={num(o.core_candidates)} label="core candidate studies" />
          <Stat value={num(o.trials)} label="independent trials" />
          <Stat value={num(o.publications)} label="publications describing them" />
          <Stat value={num(o.participants)} label={<>participants <em>counted per trial</em></>} highlight />
          <Stat value={num(o.inflation_avoided)} label="if counted per publication — the error avoided" />
          <Stat value={num(o.controlled_effects)} label="computable controlled effects" />
          <Stat value={num(o.outcomes)} label="extracted outcomes" />
          <Stat value={num(o.provenance_rows)} label="field-level provenance records" />
          <Stat value={num(o.geo_datasets)} label="molecular datasets registered" />
        </div>
      )}
      {o && (
        <p className="text-[13px] text-[var(--color-muted)] mb-8 max-w-[82ch]">
          Why participants are counted per trial: several publications often report one
          experiment. Two green tea papers share trial registration NCT01032031; three omega-3
          papers share one 79-person cohort. Counting publications would inflate this evidence
          base from <strong>{num(o.participants)}</strong> participants to{" "}
          <strong>{num(o.inflation_avoided)}</strong>. The database attaches participants to the
          trial, so that error cannot be made.
        </p>
      )}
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
              <Td className="whitespace-normal min-w-[24ch] max-w-[30ch] text-[13px]">{t.family_label}</Td>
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

      <h2 className="text-lg font-semibold mt-10 mb-2">What MED is, and what it is not</h2>
      <Panel>
        <p className="text-sm text-[var(--color-muted)] max-w-[80ch]">
          MED is the smallest ultraviolet dose that produces just-visible redness 24 hours later.
          It is the standard experimental measure of sunburn threshold, and it is a{" "}
          <strong>surrogate</strong>. A higher MED means it took more UV to redden the skin. It does
          not establish reduced DNA damage, reduced photoageing or reduced cancer risk — and MED
          measured under one lamp and scoring method is not comparable to another, which is why
          this database refuses to store an erythema outcome without both.
        </p>
      </Panel>
    </>
  );
}
