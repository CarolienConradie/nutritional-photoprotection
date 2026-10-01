import { useApi, num } from "../lib/api";
import { Code, Loading, PageHead, Panel, Stat, Table, Tag, Td } from "../components/UI";

type Gene = { gene_symbol: string; log_fold_change: string; adjusted_p_value: string };
type Mol = {
  samples: number | null;
  contrasts: Record<string, { significant?: number; n_a?: number; n_b?: number;
                              min_adjusted_p?: number }>;
  enrichment_up: { pathway: string; genes_in_pathway?: number; hits_in_pathway?: number;
                   odds_ratio?: number | null; p_value?: number; adjusted_p_value?: number;
                   skipped: boolean }[];
  top_up: Gene[]; top_down: Gene[];
  positive_control: { gene: string; probe_id: string | null;
                      c1_log2_fold_change?: number; c1_adjusted_p?: number;
                      c2_log2_fold_change?: number; c2_adjusted_p?: number }[];
};
type Rep = {
  signature_genes: number;
  replications: { dataset: string; contrast: string; n_a: number; n_b: number;
                  shared_genes: number; concordance_pct: number; spearman_rho: number;
                  insufficient?: boolean }[];
};

export default function Molecular() {
  const { data, error } = useApi<Mol>("/api/molecular");
  const { data: rep } = useApi<Rep>("/api/replication");
  if (!data) return <Loading error={error} />;
  const uv = data.contrasts.C1_uv_effect ?? {};
  const vd = data.contrasts.C2_vitamin_d_effect ?? {};
  const dose = data.contrasts.C3_dose_response ?? {};
  const reps = (rep?.replications ?? []).filter((r) => !r.insufficient);
  const control = data.positive_control ?? [];
  const cyp = control.find((g) => g.gene === "CYP24A1");

  return (
    <>
      <PageHead title="Molecular biology"
        lede={<><Code>GSE86406</Code> — "Oral vitamin D for the attenuation of sunburn" — is the
          only human in-vivo dataset that links an <strong>orally ingested nutrient</strong> to the
          UV response of skin. Biopsies came from the 3× MED site at 48 hours, anchoring it to the
          same erythema scale as the clinical synthesis.</>}
        note={<>Molecular results provide mechanistic context. They are stored separately from the
          clinical evidence and are never pooled with MED effect estimates.</>} />

      <div className="grid gap-3 [grid-template-columns:repeat(auto-fit,minmax(180px,1fr))]">
        <Stat value={num(uv.significant)} label={<>probes changed by <strong>UV</strong> (FDR&lt;0.05)</>} highlight />
        <Stat value={num(vd.significant)} label={<>probes changed by <strong>oral vitamin D</strong></>} />
        <Stat value={num(dose.significant)} label="probes with a vitamin D dose-response" />
        <Stat value={num(data.samples)} label="samples, 3× MED site at 48 h" />
      </div>

      <h2 className="text-lg font-semibold mt-10 mb-2">The positive control fails</h2>
      <Panel>
        <p className="text-sm text-[var(--color-muted)] max-w-[82ch]">
          <Code>CYP24A1</Code> is the most reliably vitamin-D-inducible gene in the genome — the
          canonical readout that circulating vitamin D has reached a tissue and engaged its
          receptor.{cyp?.c2_adjusted_p !== undefined && <>{" "}Here it moves{" "}
            <strong>{cyp.c2_log2_fold_change!.toFixed(2)} log2 (FDR{" "}
            {cyp.c2_adjusted_p.toFixed(2)})</strong>: no induction.</>}{" "}
          <Code>VDR</Code> is flat. The trial's own published findings — reduced TNF-α and iNOS
          by targeted protein assay — are not reproduced in the array data. Both methods can be
          right about different things; a whole-transcriptome array is less sensitive than a
          targeted assay. But the absence of <Code>CYP24A1</Code> induction is harder to explain
          away than a subtle inflammatory endpoint.
        </p>
        {control.length > 0 && (
          <div className="mt-4 overflow-x-auto">
            <Table head={["Gene", "C1 UV log2FC", "C1 FDR", "C2 vitamin D log2FC", "C2 FDR"]}>
              {control.map((g) => (
                <tr key={g.gene}>
                  <Td><Code>{g.gene}</Code></Td>
                  {g.probe_id === null ? (
                    <Td className="text-[var(--color-muted)]" num>not on array</Td>
                  ) : (
                    <>
                      <Td num>{g.c1_log2_fold_change!.toFixed(2)}</Td>
                      <Td num>{g.c1_adjusted_p!.toFixed(3)}</Td>
                      <Td num>{g.c2_log2_fold_change!.toFixed(2)}</Td>
                      <Td num>{g.c2_adjusted_p!.toFixed(3)}</Td>
                    </>
                  )}
                </tr>
              ))}
            </Table>
          </div>
        )}
      </Panel>

      <h2 className="text-lg font-semibold mt-10 mb-2">What UV does</h2>
      <div className="grid gap-4 [grid-template-columns:repeat(auto-fit,minmax(300px,1fr))]">
        <Panel>
          <h3 className="text-[11px] uppercase tracking-wider text-[var(--color-muted)] mb-2">Up after UV</h3>
          <Table head={["Gene", "log2 FC", "FDR"]}>
            {data.top_up.map((g) => (
              <tr key={g.gene_symbol}>
                <Td><Code>{g.gene_symbol}</Code></Td>
                <Td num>{(+g.log_fold_change).toFixed(2)}</Td>
                <Td num>{(+g.adjusted_p_value).toExponential(1)}</Td>
              </tr>))}
          </Table>
        </Panel>
        <Panel>
          <h3 className="text-[11px] uppercase tracking-wider text-[var(--color-muted)] mb-2">Down after UV</h3>
          <Table head={["Gene", "log2 FC", "FDR"]}>
            {data.top_down.map((g) => (
              <tr key={g.gene_symbol}>
                <Td><Code>{g.gene_symbol}</Code></Td>
                <Td num>{(+g.log_fold_change).toFixed(2)}</Td>
                <Td num>{(+g.adjusted_p_value).toExponential(1)}</Td>
              </tr>))}
          </Table>
        </Panel>
      </div>

      <h2 className="text-lg font-semibold mt-10 mb-2">Pathways up-regulated by UV</h2>
      <Panel>
        <Table head={["Pathway", "On array", "Hits", "Odds ratio", "FDR"]}>
          {data.enrichment_up.filter((e) => !e.skipped).slice(0, 6).map((e) => (
            <tr key={e.pathway}>
              <Td>{e.pathway}</Td><Td num>{e.genes_in_pathway}</Td><Td num>{e.hits_in_pathway}</Td>
              <Td num>{e.odds_ratio ?? "—"}</Td>
              <Td num>{e.adjusted_p_value?.toFixed(3) ?? "—"}</Td>
            </tr>))}
        </Table>
        <p className="text-[13px] text-[var(--color-muted)] mt-3 max-w-[82ch]">
          These are hand-curated gene sets, not MSigDB or GO — they answer "is this named mechanism
          moving?", not "what is the top pathway genome-wide". Note that COX/prostaglandin and DNA
          damage repair both appear: those are the exact arms the clinical fatty-acid literature
          measured directly. <strong>The pathways are real. What is missing is evidence that oral
          nutrients move them.</strong>
        </p>
      </Panel>

      {reps.length > 0 && (
        <>
          <h2 className="text-lg font-semibold mt-10 mb-2">Does the UV signature replicate?</h2>
          <Panel>
            <Table head={["Dataset", "Contrast", "n", "Genes", "Same direction", "ρ", ""]}>
              {reps.map((r, i) => {
                const chance = r.concordance_pct < 58;
                return (
                  <tr key={i}>
                    <Td><Code>{r.dataset}</Code></Td>
                    <Td className="whitespace-normal min-w-[20ch] max-w-[28ch] text-[13px]">
                      {r.contrast.split(": ")[1]}</Td>
                    <Td num>{r.n_a} v {r.n_b}</Td>
                    <Td num>{r.shared_genes}</Td>
                    <Td num className={chance ? "" : "text-[var(--color-accent)] font-semibold"}>
                      {r.concordance_pct}%</Td>
                    <Td num>{r.spearman_rho}</Td>
                    <Td>{chance ? <Tag tone="null">at chance</Tag>
                      : r.concordance_pct > 70 ? <Tag tone="good">replicates</Tag>
                        : <Tag>partial</Tag>}</Td>
                  </tr>);
              })}
            </Table>
            <p className="text-[13px] text-[var(--color-muted)] mt-3 max-w-[82ch]">
              The {rep?.signature_genes}-gene UV signature reproduces at an erythemal UVB dose in
              two independent cohorts on two other platforms — and <strong>collapses to chance when
              the same dose is delivered through sunscreen</strong>, or when the dose is
              sub-erythemal. A signature that appears with UVB, vanishes under sunscreen and
              vanishes below the erythema threshold is behaving like UV biology, not a batch
              effect. That makes the vitamin D null more informative: the assay demonstrably
              detects a real effect in the same tissue.
            </p>
          </Panel>
        </>
      )}
    </>
  );
}
