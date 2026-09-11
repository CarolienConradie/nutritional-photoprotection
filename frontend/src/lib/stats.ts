/** Summary statistics shared by every page that shows them.
 *
 * Kept in one place on purpose: the design-gradient median was once computed separately on
 * the synthesis page and disagreed with the Phase 4 report, including on the sign of the
 * control-arm change. Anything that restates a number from the analysis goes through here.
 */

export type Effect = {
  family_key: string; value: string; ci_low: string; ci_high: string;
  n_comparison: number; n_reference: number; active_arm: string; comparator_arm: string;
  assumptions: Record<string, unknown> | null;
};

export type Uncontrolled = {
  family_key: string; arm_key: string; arm_role: string; design: string;
  effect: { value: number };
};

/** Must agree with summarise() in src/meta_analysis/effect_sizes.py, which averages the two
 *  middle values for an even count. */
export function median(a: number[]): number {
  if (!a.length) return NaN;
  const s = [...a].sort((x, y) => x - y);
  const mid = Math.floor(s.length / 2);
  return s.length % 2 ? s[mid] : (s[mid - 1] + s[mid]) / 2;
}

export const approx = (e: Effect) => Boolean(e.assumptions?.sd_approximated);
export const excludesZero = (e: Effect) => !(+e.ci_low <= 0 && 0 <= +e.ci_high);

export const STRATA = [
  "single-arm, uncontrolled",
  "active arm of controlled trial",
  "control arm of controlled trial",
] as const;
export type Stratum = (typeof STRATA)[number];

/** Within-arm MED changes grouped by how well the study was controlled. */
export function designStrata(unc: Uncontrolled[]): Record<Stratum, number[]> {
  const out = Object.fromEntries(STRATA.map((k) => [k, [] as number[]])) as Record<Stratum, number[]>;
  for (const u of unc) {
    const k: Stratum = u.arm_role === "single_arm_baseline" ? "single-arm, uncontrolled"
      : u.arm_role === "active_intervention" ? "active arm of controlled trial"
      : "control arm of controlled trial";
    out[k].push(u.effect.value);
  }
  return out;
}
