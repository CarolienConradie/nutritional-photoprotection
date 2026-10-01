import { useApi, pct } from "../lib/api";
import type { Robustness } from "../lib/stats";
import { approx, designStrata, excludesZero, median, type Effect, type Uncontrolled } from "../lib/stats";
import { Code, Forest, Loading, PageHead, Panel, Table, Tag, Td } from "../components/UI";

export default function MetaAnalysis() {
  const { data: effects, error } = useApi<Effect[]>("/api/effects");
  const { data: unc } = useApi<Uncontrolled[]>("/api/design-gradient");
  const { data: rob } = useApi<Robustness>("/api/robustness");
  if (!effects) return <Loading error={error} />;

  const dupes = new Set(effects.filter(
    (e, _, a) => a.filter((z) => z.family_key === e.family_key).length > 1).map((e) => e.family_key));
  const clean = effects.filter((e) => !approx(e));
  const sig = clean.filter(excludesZero);

  const strata = designStrata(unc ?? []);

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

      <h2 className="text-lg font-semibold mt-10 mb-2">Does the gradient survive dropping a trial?</h2>
      <p className="text-[var(--color-muted)] text-sm mb-3 max-w-[80ch]">
        The gradient was known to survive every <em>addition</em> of data. This asks the opposite:
        drop each trial in turn and recompute the three medians. Dropped by trial family, never by
        publication — companion papers describe one experiment, so removing a paper would leave its
        own arms behind. This is <strong>not</strong> a leave-one-out meta-analysis: there is no
        pooled estimate here to perturb.
      </p>
      {!rob ? <Loading /> : (
        <>
          <Panel>
            <p className="text-sm mb-3">
              {rob.holds_everywhere
                ? <><strong>The ordering holds in all {rob.n_trials_tested} runs.</strong> No single
                    trial carries it{rob.n_incomplete === 0 ? ", and no run emptied a stratum" : ""}.</>
                : <><strong>{rob.n_influential} of {rob.n_trials_tested} trials break the ordering
                    when dropped.</strong> The finding depends on them.</>}
            </p>
            <Table head={["Trial dropped", "Arms lost", ...rob.full.strata.map((s) => s.name), "Ordering"]}>
              {rob.runs.map((r) => (
                <tr key={r.dropped}>
                  <Td><Code>{r.dropped}</Code></Td>
                  <Td num>{r.dropped_arms}</Td>
                  {r.gradient.strata.map((s) => (
                    <Td key={s.name} num>
                      {s.median === null ? <span className="text-[var(--color-muted)]">none</span>
                        : <>{pct(s.median)} <span className="text-[var(--color-muted)]">({s.n_arms})</span></>}
                    </Td>
                  ))}
                  <Td>
                    {!r.gradient.complete ? <Tag tone="neutral">n/a — stratum emptied</Tag>
                      : r.survives ? <Tag tone="good">holds</Tag>
                      : <Tag tone="warn">breaks</Tag>}
                  </Td>
                </tr>
              ))}
            </Table>
          </Panel>
          <p className="text-[var(--color-muted)] text-sm mt-3 max-w-[80ch]">
            <strong>The direction is robust; the magnitude is not.</strong> The single-arm median
            moves between {pct(Math.min(...rob.runs.map((r) => r.gradient.strata[0].median ?? NaN)))} and{" "}
            {pct(Math.max(...rob.runs.map((r) => r.gradient.strata[0].median ?? NaN)))} across these
            runs, because that stratum holds only {rob.full.strata[0].n_arms} arms. The ordering is
            the finding; the individual percentages are not stable estimates.
          </p>
        </>
      )}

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
