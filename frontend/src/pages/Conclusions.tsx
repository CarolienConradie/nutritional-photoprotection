import { useApi } from "../lib/api";
import { Code, Loading, PageHead, Panel } from "../components/UI";

type Grade = { question: string; grade: string; basis: string; downgrades: string };

const TONE: Record<string, string> = {
  "Strong": "text-[var(--color-accent)]",
  "Moderate": "text-[var(--color-accent)]",
  "Limited": "text-[var(--color-muted)]",
  "Very limited": "text-[var(--color-warn)]",
  "Conflicting": "text-[var(--color-warn)]",
  "Insufficient evidence": "text-[var(--color-warn)]",
};

export default function Conclusions() {
  const { data, error } = useApi<{ grades: Grade[]; framework: string }>("/api/grades");
  // Check the field, not just the envelope: an object that arrives without `grades` used to
  // pass a `!data` guard and then crash on .map().
  if (!data?.grades) return <Loading error={error} />;
  return (
    <>
      <PageHead title="Conclusions"
        lede={<>Every conclusion this project states carries a grade, generated from the database
          against published criteria so a grade cannot drift from its evidence.{" "}
          <em>Insufficient evidence</em> means the trials have not been done — it is not evidence
          of no effect.</>}
        note={<>No grade here is a clinical recommendation. Minimal erythema dose is a surrogate:
          it is not skin cancer risk, and reduced erythema is not reduced DNA damage.</>} />

      <Panel>
        {data.grades.map((g, i) => (
          <div key={i} className="py-4 border-b border-[var(--color-line)] last:border-0">
            <div className="flex gap-4 items-baseline flex-wrap">
              <span className={`font-semibold text-[13px] min-w-[150px] ${TONE[g.grade] ?? ""}`}>
                {g.grade}
              </span>
              <span className="flex-1 min-w-[260px]">{g.question}</span>
            </div>
            <p className="text-[13px] text-[var(--color-muted)] mt-2 max-w-[84ch]">{g.basis}</p>
            <p className="text-[13px] text-[var(--color-muted)] italic mt-1 max-w-[84ch]">
              Downgraded for: {g.downgrades}
            </p>
          </div>
        ))}
      </Panel>

      <h2 className="text-lg font-semibold mt-10 mb-2">What we do not know</h2>
      <Panel>
        <ul className="text-sm text-[var(--color-muted)] space-y-2.5 max-w-[84ch] list-disc pl-5">
          <li><strong>Whether dietary linoleic acid affects UV sensitivity.</strong> No human trial
            has manipulated it and measured erythema. The question is open, not answered.</li>
          <li><strong>Whether omega-3 raises MED in a controlled comparison.</strong> Not one
            fatty-acid trial in this database yields a computable between-arm effect. The most
            informative trial's comparator values are not in the abstract and its full text is
            paywalled.</li>
          <li><strong>Whether nutrients act below the erythema threshold.</strong>{" "}
            <Code>kendall_2019</Code> found lipid-mediator changes with no erythema change, so
            effects can exist that MED cannot see. One dataset cannot settle this.</li>
          <li><strong>Whether any of this matters for skin cancer.</strong> Nothing here measures
            it. MED is a surrogate for sunburn, and sunburn is not the outcome that matters
            clinically.</li>
        </ul>
      </Panel>

      <h2 className="text-lg font-semibold mt-10 mb-2">Limitations of this project</h2>
      <Panel>
        <ul className="text-sm text-[var(--color-muted)] space-y-2.5 max-w-[84ch] list-disc pl-5">
          <li>Search was PubMed-only. Embase, Web of Science, CENTRAL and trial registries were not
            searched, so unpublished and grey literature is entirely absent — itself a
            publication-bias concern.</li>
          <li>Roughly half the core candidates remain unextracted, mostly because publishers block
            automated retrieval even for openly licensed articles.</li>
          <li>No extracted value is high confidence. Every figure is abstract- or
            full-text-derived, and several depend on approximations that are flagged wherever they
            are used.</li>
          <li>Molecular analysis uses conservative Welch tests rather than the empirical-Bayes
            moderated tests standard in the field, and rests on a single nutrient in a single
            41-sample dataset.</li>
          <li>Risk of bias was assessed structurally (design, blinding, control) rather than by a
            second independent rater, so no inter-rater agreement can be reported.</li>
        </ul>
      </Panel>

      <p className="text-[13px] text-[var(--color-muted)] mt-6 max-w-[84ch]">
        Grading criteria: <Code>{data.framework}</Code>. The full reasoning behind every grade,
        including the two rules that override the arithmetic — the source publication's own
        analysis takes precedence over any recomputation here, and "insufficient evidence" is
        reported as a finding rather than softened — is in that document.
      </p>
    </>
  );
}
