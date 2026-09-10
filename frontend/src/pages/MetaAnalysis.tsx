import { useApi, pct } from "../lib/api";
import { Code, Forest, Loading, PageHead, Panel, Table, Tag, Td } from "../components/UI";

type Effect = {
  family_key: string; value: string; ci_low: string; ci_high: string;
  n_comparison: number; n_reference: number; active_arm: string; comparator_arm: string;
  assumptions: Record<string, unknown> | null;
};
type Uncontrolled = {
  family_key: string; arm_key: string; arm_role: string; design: string;
  effect: { value: number };
};

const approx = (e: Effect) => Boolean(e.assumptions?.sd_approximated);
const excludesZero = (e: Effect) => !(+e.ci_low <= 0 && 0 <= +e.ci_high);

export default function MetaAnalysis() {
  const { data: effects, error } = useApi<Effect[]>("/api/effects");
  const { data: unc } = useApi<Uncontrolled[]>("/api/design-gradient");
  if (!effects) return <Loading error={error} />;

  const dupes = new Set(effects.filter(
    (e, _, a) => a.filter((z) => z.family_key === e.family_key).length > 1).map((e) => e.family_key));
  const clean = effects.filter((e) => !approx(e));
  const sig = clean.filter(excludesZero);

  const strata: Record<string, number[]> = {
    "single-arm, uncontrolled": [], "active arm of controlled trial": [],
    "control arm of controlled trial": [],
  };
  (unc ?? []).forEach((u) => {
    const k = u.arm_role === "single_arm_baseline" ? "single-arm, uncontrolled"
      : u.arm_role === "active_intervention" ? "active arm of controlled trial"
      : "control arm of controlled trial";
    strata[k]?.push(u.effect.value);
  });
  // Must agree with summarise() in src/meta_analysis/effect_sizes.py, which averages the two
  // middle values for an even count. Taking the upper one instead would make this table
  // disagree with the Phase 4 report for any stratum with an even number of arms.
  const median = (a: number[]) => {
    if (!a.length) return NaN;
    const s = [...a].sort((x, y) => x - y);
    const mid = Math.floor(s.length / 2);
    return s.length % 2 ? s[mid] : (s[mid - 1] + s[mid]) / 2;
  };

  return (
    <>
      <PageHead title="Synthesis"
        lede={<>A stratified descriptive synthesis, <strong>not</strong> a pooled random-effects
          meta-analysis. Only {effects.length} between-arm effects are computable; pooling the
          rest — uncontrolled before/after changes — would blend regression to the mean and
          repeated-phototest adaptation into something presented as a treatment effect.</>} />

      <h2 className="text-lg font-semibold mb-2">Every controlled between-arm effect</h2>
      <Panel><Forest xLabel="Hedges' g — higher MED on the active arm to the right"
        rows={[...effects].sort((a, b) => +a.value - +b.value).map((e) => ({
          label: dupes.has(e.family_key) ? `${e.family_key}: ${e.active_arm}` : e.family_key,
          sub: `n=${e.n_comparison} v ${e.n_reference}`,
          value: +e.value, lo: +e.ci_low, hi: +e.ci_high,
          muted: approx(e), dashed: approx(e),
        }))} /></Panel>

      <Panel className="mt-3">
        <Table head={["Trial", "Arm", "n", "Hedges' g (95% CI)", "Status"]}>
          {effects.map((e, i) => (
            <tr key={i}>
              <Td><Code>{e.family_key}</Code></Td>
              <Td>{e.active_arm} vs {e.comparator_arm}</Td>
              <Td num>{e.n_comparison} v {e.n_reference}</Td>
              <Td num>{(+e.value).toFixed(2)} ({(+e.ci_low).toFixed(2)} to {(+e.ci_high).toFixed(2)})</Td>
              <Td>{approx(e) ? <Tag tone="warn">approximated SD</Tag>
                : excludesZero(e) ? <Tag tone="good">excludes zero</Tag>
                : <Tag tone="null">spans zero</Tag>}</Td>
            </tr>
          ))}
        </Table>
      </Panel>
      <p className="text-[13px] text-[var(--color-muted)] mt-3 max-w-[82ch]">
        <strong>{sig.length} of {clean.length}</strong> estimates that do not rely on an
        approximated standard deviation exclude zero. All {effects.length} point the same
        direction, but most are imprecise, and each significant result carries a design caveat: a
        baseline skin-type imbalance in <Code>almond_2021</Code>, open-label assessment in{" "}
        <Code>pomegranate_2019</Code>. The dashed estimate depends on converting a median and
        interquartile range into a mean and SD; for <Code>greentea_2015</Code> that conversion
        contradicts the trial's own nonparametric test, and the trial's analysis takes precedence.
      </p>

      <h2 className="text-lg font-semibold mt-10 mb-2">The design gradient</h2>
      <p className="text-[var(--color-muted)] text-sm mb-3 max-w-[80ch]">
        Reported MED gain by how well the study was controlled. This is the finding that survived
        every addition of new data — and the one a machine-learning model independently
        rediscovered in Phase 6.
      </p>
      <Panel>
        <Table head={["Design stratum", "Arms", "Median MED change", "Range"]}>
          {Object.entries(strata).filter(([, v]) => v.length).map(([k, v]) => (
            <tr key={k}>
              <Td>{k}</Td><Td num>{v.length}</Td>
              <Td num className="font-semibold">{pct(median(v))}</Td>
              <Td num>{pct(Math.min(...v))} to {pct(Math.max(...v))}</Td>
            </tr>
          ))}
        </Table>
      </Panel>

      <h2 className="text-lg font-semibold mt-10 mb-2">Publication bias</h2>
      <Panel><p className="text-sm text-[var(--color-muted)] max-w-[80ch]">
        <strong>Not assessed.</strong> Funnel plots and Egger's test need roughly ten independent
        estimates; {effects.length} are available. Running one would imply a check that had not
        really been made. The design gradient above is the relevant warning, and it points the
        same way small-study bias would.
      </p></Panel>
    </>
  );
}
