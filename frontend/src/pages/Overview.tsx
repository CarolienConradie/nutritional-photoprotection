import { Link } from "react-router-dom";
import { useApi, num } from "../lib/api";
import { Loading, PageHead, Panel, Stat } from "../components/UI";

type O = {
  records_screened: number; core_candidates: number; trials: number; publications: number;
  participants: number; inflation_avoided: number; outcomes: number; provenance_rows: number;
  controlled_effects: number; geo_datasets: number;
};

export default function Overview() {
  const { data, error } = useApi<O>("/api/overview");
  if (!data) return <Loading error={error} />;
  return (
    <>
      <PageHead
        title="Can what you eat change how your skin responds to UV?"
        lede={<>This project asks whether dietary fatty acids and antioxidants affect human
          resistance to UV-induced erythema, measured as <strong>minimal erythema dose (MED)</strong>{" "}
          — the smallest UV dose producing visible redness. It does not assume an answer. Every
          figure here is a live query against the evidence database.</>}
        note={<><strong>Not medical advice.</strong> Reduced erythema does not mean absence of
          UV-induced cellular or DNA damage — one included trial reported <em>increased</em>{" "}
          epidermal lipid peroxidation alongside a raised threshold. Nothing here supports
          treating diet as a substitute for established UV protection.</>}
      />
      <div className="grid gap-3 [grid-template-columns:repeat(auto-fit,minmax(160px,1fr))]">
        <Stat value={num(data.records_screened)} label="PubMed records screened" />
        <Stat value={num(data.core_candidates)} label="core candidate studies" />
        <Stat value={num(data.trials)} label="independent trials" />
        <Stat value={num(data.publications)} label="publications describing them" />
        <Stat value={num(data.participants)} label={<>participants <em>counted per trial</em></>} highlight />
        <Stat value={num(data.inflation_avoided)} label="if counted per publication — the error avoided" />
        <Stat value={num(data.controlled_effects)} label="computable controlled effects" />
        <Stat value={num(data.outcomes)} label="extracted outcomes" />
        <Stat value={num(data.provenance_rows)} label="field-level provenance records" />
        <Stat value={num(data.geo_datasets)} label="molecular datasets registered" />
      </div>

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

      <h2 className="text-lg font-semibold mt-10 mb-2">Why the participant count is highlighted</h2>
      <Panel>
        <p className="text-sm text-[var(--color-muted)] max-w-[80ch]">
          Several publications often report one experiment. Two green tea papers share trial
          registration NCT01032031; three omega-3 papers share one 79-person cohort. Counting
          publications instead of trials would inflate this evidence base from{" "}
          <strong>{num(data.participants)}</strong> participants to{" "}
          <strong>{num(data.inflation_avoided)}</strong>. The database groups publications under a
          trial and attaches participants to the trial, so that error cannot be made.{" "}
          <Link className="text-[var(--color-accent)] underline" to="/evidence">See the trials →</Link>
        </p>
      </Panel>
    </>
  );
}
