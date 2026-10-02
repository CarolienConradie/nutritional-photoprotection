import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { useApi, num, pct , STATIC_API } from "../lib/api";
import { approx, designStrata, excludesZero, median, type Effect, type Uncontrolled } from "../lib/stats";
import { Loading, PageHead } from "../components/UI";

type O = { records_screened: number; controlled_effects: number };
type Pop = {
  intake: { nutrient_code: string; p50: string }[];
  trial_doses: { nutrient_code: string; family_key: string; dose: string }[];
};
type Mol = { contrasts: Record<string, { significant?: number }> };
type NutrientRow = { nutrient_code: string; trials: number };

/** One finding: a headline number, what it means, and where the evidence for it lives. */
function Finding({ value, title, to, children }:
  { value: ReactNode; title: string; to: string; children: ReactNode }) {
  return (
    <Link to={to} className="group flex flex-col bg-[var(--color-panel)] border border-[var(--color-line)]
                             rounded-lg p-5 hover:border-[var(--color-accent)] transition-colors">
      <div className="text-2xl font-semibold tracking-tight tabular text-[var(--color-accent)]">
        {value ?? "…"}
      </div>
      <h3 className="font-semibold mt-2 leading-snug">{title}</h3>
      <p className="text-sm text-[var(--color-muted)] mt-1.5 leading-relaxed">{children}</p>
      <span className="text-[12.5px] text-[var(--color-accent)] mt-auto pt-3
                       group-hover:underline">See the evidence →</span>
    </Link>
  );
}

export default function Overview() {
  const { data: o, error } = useApi<O>("/api/overview");
  const { data: effects } = useApi<Effect[]>("/api/effects");
  const { data: unc } = useApi<Uncontrolled[]>("/api/design-gradient");
  const { data: pop } = useApi<Pop>("/api/population");
  const { data: mol } = useApi<Mol>("/api/molecular");
  const { data: nutrients } = useApi<NutrientRow[]>("/api/nutrients");
  if (!o) return <Loading error={error} />;

  // 1. Design gradient
  const strata = unc ? designStrata(unc) : null;
  const uncontrolled = strata && median(strata["single-arm, uncontrolled"]);
  const activeArms = strata && median(strata["active arm of controlled trial"]);
  // Placebo arms only: the control stratum also holds active comparators (a snack food, in
  // one trial), and the sentence below says "placebo".
  const placebo = (unc ?? []).filter((u) => u.arm_role === "placebo_control").map((u) => u.effect.value);
  const placeboSwing = placebo.length ? Math.max(...placebo.map(Math.abs)) : null;

  // 2. How little is computable
  const clean = effects?.filter((e) => !approx(e)) ?? [];
  const sig = clean.filter(excludesZero).length;
  const allPositive = effects?.length ? effects.every((e) => +e.value > 0) : false;

  // 3. Omega-3 doses against ordinary intake. EPA and DHA are summed per trial, because that is
  //    the exposure the EPA+DHA intake percentile describes.
  const perTrial = new Map<string, number>();
  for (const d of pop?.trial_doses ?? []) {
    if (d.nutrient_code === "EPA" || d.nutrient_code === "DHA")
      perTrial.set(d.family_key, (perTrial.get(d.family_key) ?? 0) + +d.dose);
  }
  const doses = [...perTrial.values()];
  const typical = pop ? +(pop.intake.find((i) => i.nutrient_code === "EPA_DHA")?.p50 ?? 0) : 0;
  const maxMultiple = doses.length && typical > 0 ? Math.round(Math.max(...doses) / typical) : null;
  const laTested = nutrients ? nutrients.some((n) => n.nutrient_code === "LA") : null;

  // 4. Vitamin D in skin
  const uvGenes = mol?.contrasts.C1_uv_effect?.significant;
  const vdGenes = mol?.contrasts.C2_vitamin_d_effect?.significant;

  return (
    <>
      <PageHead
        title="Can what you eat change how your skin responds to UV?"
        lede={<>This project collects every human trial that tested a nutrient against sunburn,
          measured as the <strong>minimal erythema dose (MED)</strong>: the smallest UV dose that
          visibly reddens skin. Every figure here comes from the evidence database —{" "}
          {STATIC_API
            ? "exported to this page at build time, with the date and commit shown above."
            : "queried live, with nothing hard-coded in this interface."}</>}
        note={<><strong>Not medical advice.</strong> A higher burn threshold does not mean less
          UV damage — one included trial reported <em>increased</em> damage to skin lipids
          alongside a raised threshold. Nothing here supports diet as a substitute for sun
          protection.</>}
      />

      <h2 className="text-lg font-semibold mb-3">What the evidence shows</h2>
      {/* Two columns, not auto-fit: four findings at 1400px auto-fit into 3 + 1 and strand the
          last one on its own row. */}
      <div className="grid gap-4 md:grid-cols-2">
        <Finding to="/synthesis" title="The better the study, the smaller the benefit"
          value={uncontrolled != null && activeArms != null
            ? `${pct(uncontrolled)} → ${pct(activeArms)}` : null}>
          Studies with no control group report a median {uncontrolled != null ? pct(uncontrolled) : "…"}{" "}
          rise in burn threshold. In randomised trials the supplement groups gain{" "}
          {activeArms != null ? pct(activeArms) : "…"}
          {placeboSwing != null && <> — and placebo groups move by up to {placeboSwing.toFixed(0)}%
            with no supplement at all</>}.
        </Finding>

        <Finding to="/synthesis" title="Very few results survive a fair comparison"
          value={`${num(o.controlled_effects)} of ${num(o.records_screened)}`}>
          After screening {num(o.records_screened)} papers, only {num(o.controlled_effects)}{" "}
          comparisons against a proper control group can be calculated.
          {/* sig counts only estimates that do not lean on an approximated SD -- the same
              basis the synthesis page and the Phase 4 report use. */}
          {effects && <> {allPositive ? "All point the same way, but only " : "Only "}
            {sig} {sig === 1 ? "is" : "are"} statistically clear.</>}
        </Finding>

        <Finding to="/population" title="Omega-3 trials test pills, not diets"
          value={maxMultiple != null ? `up to ${maxMultiple}×` : null}>
          {doses.length > 0 && typical > 0 ? <>The trials gave {Math.min(...doses).toFixed(1)}–
            {Math.max(...doses).toFixed(1)} g of EPA+DHA a day; a typical person eats{" "}
            {typical.toFixed(3)} g.</> : "Loading trial doses…"}
          {laTested === false && <> Linoleic acid, the omega-6 behind the "seed oils cause
            sunburn" claim, has never been tested against sunburn in a human trial.</>}
        </Finding>

        <Finding to="/molecular" title={vdGenes === 0
            ? "Oral vitamin D left no trace in the skin"
            : "Oral vitamin D's effect on skin genes"}
          value={uvGenes != null && vdGenes != null ? `${num(uvGenes)} vs ${num(vdGenes)}` : null}>
          In the only human dataset of its kind, UV changed {uvGenes != null ? num(uvGenes) : "…"}{" "}
          gene readouts in skin. Oral vitamin D changed {vdGenes != null ? num(vdGenes) : "…"}
          {vdGenes === 0 && <> — not even the gene that normally confirms vitamin D has reached
            a tissue</>}.
        </Finding>
      </div>

      <p className="text-sm text-[var(--color-muted)] mt-6 max-w-[80ch]">
        How far can any of this be trusted? Each conclusion is{" "}
        <Link className="text-[var(--color-accent)] underline" to="/conclusions">graded for
          strength of evidence</Link>, and every trial behind it is listed on the{" "}
        <Link className="text-[var(--color-accent)] underline" to="/evidence">Evidence</Link> page.
      </p>
    </>
  );
}
