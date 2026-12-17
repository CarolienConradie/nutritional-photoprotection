import { useApi, num } from "../lib/api";
import { Code, Loading, PageHead, Panel, Stat, Table, Td } from "../components/UI";

type Intake = {
  nutrient_code: string; display_name: string; nutrient_class: string; unit: string;
  n_respondents: number; mean: string; p50: string; p75: string; p95: string; p99: string;
  survey: string;
};
type Dose = { nutrient_code: string; family_key: string; dose: string; unit: string };

export default function Population() {
  const { data, error } = useApi<{ intake: Intake[]; trial_doses: Dose[] }>("/api/population");
  if (!data) return <Loading error={error} />;

  // EPA_DHA is derived per respondent before percentiles are taken. Summing the separate
  // percentiles of EPA and DHA would not give the percentile of their sum, and for intakes
  // driven by whether someone ate fish that day the difference is material.
  const combined = data.intake.find((i) => i.nutrient_code === "EPA_DHA");
  const la = data.intake.find((i) => i.nutrient_code === "LA");
  const medEpaDha = combined && +combined.p50 > 0 ? +combined.p50 : null;
  const p95EpaDha = combined ? +combined.p95 : null;
  // EPA and DHA summed per trial, as on the Overview, so the dose and the intake percentile
  // describe the same exposure. Read from the data: a typed 4.0 here once stood in for a range.
  const perTrial = new Map<string, number>();
  for (const d of data.trial_doses) {
    if (d.nutrient_code === "EPA" || d.nutrient_code === "DHA")
      perTrial.set(d.family_key, (perTrial.get(d.family_key) ?? 0) + +d.dose);
  }
  const doses = [...perTrial.values()];
  const LOW = doses.length ? Math.min(...doses) : null;
  const TRIAL = doses.length ? Math.max(...doses) : null;

  return (
    <>
      <PageHead title="Population context"
        lede={<>How unusual are the nutrient exposures used in these trials? NHANES 2021–2023
          day-one dietary recalls place them on the distribution of ordinary eating.</>}
        note={<>Single 24-hour recall understates habitual intake of episodically eaten foods such
          as oily fish, so the upper percentiles for EPA and DHA should be read as a lower bound.</>} />

      {medEpaDha !== null && p95EpaDha !== null && TRIAL !== null && (
        <div className="grid gap-3 [grid-template-columns:repeat(auto-fit,minmax(180px,1fr))]">
          <Stat value={`${medEpaDha.toFixed(3)} g`} label="median EPA+DHA intake per day" />
          <Stat value={`${p95EpaDha!.toFixed(3)} g`} label="95th percentile EPA+DHA per day" />
          <Stat value={`${num(TRIAL, 1)} g`} label="highest trial dose of EPA+DHA per day" highlight />
          <Stat value={`${Math.round(TRIAL / medEpaDha)}×`}
            label="the highest dose, as a multiple of median intake" highlight />
        </div>
      )}

      <Panel className="mt-4">
        <p className="text-sm text-[var(--color-muted)] max-w-[82ch]">
          {LOW !== null && TRIAL !== null
            ? <>The omega-3 trials gave {num(LOW, 1)}–{num(TRIAL, 1)} g of EPA+DHA a day. The
              highest is roughly{" "}</>
            : <>The omega-3 trials used roughly{" "}</>}
          <strong>{medEpaDha && TRIAL ? `${Math.round(TRIAL / medEpaDha)}×` : "many times"} the median
          habitual EPA+DHA intake</strong>{combined && TRIAL !== null && +combined.p99 < TRIAL
            ? <>, and more than the 99th percentile of the population</>
            : null}. Whatever those trials measured, they were measuring a{" "}
          <strong>pharmacological dose, not a diet</strong>. Any conclusion drawn from them
          describes a supplement regimen. By contrast linoleic acid — the nutrient the popular
          hypothesis is about — has a median intake of{" "}
          <strong>{la ? num(+la.p50, 1) : "—"} g/day</strong>, and no trial has ever manipulated it.
        </p>
      </Panel>

      <h2 className="text-lg font-semibold mt-10 mb-2">Intake distributions</h2>
      <Panel>
        <Table head={["Nutrient", "Class", "Unit", "Median", "75th", "95th", "99th", "n"]}>
          {data.intake.map((i) => (
            <tr key={i.nutrient_code}>
              <Td><Code>{i.nutrient_code}</Code> <span className="text-[var(--color-muted)]">
                {i.display_name}</span></Td>
              <Td className="text-[12.5px] text-[var(--color-muted)]">{i.nutrient_class}</Td>
              <Td className="text-[12px] text-[var(--color-muted)]">{i.unit}</Td>
              <Td num>{num(+i.p50, 3)}</Td><Td num>{num(+i.p75, 3)}</Td>
              <Td num>{num(+i.p95, 3)}</Td><Td num>{num(+i.p99, 3)}</Td>
              <Td num>{num(i.n_respondents)}</Td>
            </tr>))}
        </Table>
        <p className="text-[12.5px] text-[var(--color-muted)] mt-3">
          {data.intake[0]?.survey}
        </p>
      </Panel>

      {data.trial_doses.length > 0 && (
        <>
          <h2 className="text-lg font-semibold mt-10 mb-2">Doses actually used in the trials</h2>
          <Panel>
            <Table head={["Nutrient", "Trial", "Daily dose"]}>
              {data.trial_doses.map((d, i) => (
                <tr key={i}>
                  <Td><Code>{d.nutrient_code}</Code></Td>
                  <Td><Code>{d.family_key}</Code></Td>
                  <Td num>{num(+d.dose, 3)} {d.unit}</Td>
                </tr>))}
            </Table>
            <p className="text-[13px] text-[var(--color-muted)] mt-3 max-w-[80ch]">
              Only doses that were reported numerically and could be standardised appear here.
              Many trials did not state a per-component dose at all, which is itself part of why
              dose-response questions cannot be answered from this literature.
            </p>
          </Panel>
        </>
      )}
    </>
  );
}
