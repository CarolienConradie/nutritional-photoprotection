import { useApi, pct } from "../lib/api";
import { Code, Forest, Loading, PageHead, Panel, Table, Tag, Td } from "../components/UI";

type Row = {
  family_key: string; arm_key: string; arm_role: string; design: string;
  nutrients: string | null; classes: string | null; pct_change: string | null;
};

const FATTY = new Set(["omega3_pufa", "omega6_pufa", "mufa", "pufa", "saturated_fat", "fat"]);

export default function Nutrients({ kind }: { kind: "fatty" | "antioxidant" }) {
  const { data, error } = useApi<Row[]>("/api/nutrient-outcomes");
  if (!data) return <Loading error={error} />;

  const match = (r: Row) => {
    const cls = (r.classes ?? "").split(",").filter(Boolean);
    const isFatty = cls.some((c) => FATTY.has(c));
    return kind === "fatty" ? isFatty : cls.length > 0 && !isFatty;
  };
  const rows = data.filter(match);

  const copy = kind === "fatty" ? {
    title: "Fatty acids",
    lede: <>Omega-3 (EPA, DHA, ALA), omega-6 (linoleic, arachidonic) and other fatty-acid
      interventions. This is where the project's original hypotheses sit — and where the
      evidence runs out fastest.</>,
    note: <><strong>No human trial has ever manipulated dietary linoleic acid and measured
      erythema.</strong> A dedicated search returned zero. The database therefore contains no
      linoleic-acid intervention, and the "seed oils cause sunburn" hypothesis is not testable
      with existing human data. That is a finding, not a gap to be filled by widening inclusion.</>,
  } : {
    title: "Antioxidants and botanicals",
    lede: <>Carotenoids, polyphenols, vitamins C and E, and botanical extracts. This is the
      better-evidenced half of the corpus: every computable controlled effect in the project
      comes from here.</>,
    note: <>Several of these interventions combine many active ingredients — one formula
      contained ten. Where more than one active is present, no effect can be attributed to any
      single nutrient, and the arm is flagged accordingly.</>,
  };

  return (
    <>
      <PageHead title={copy.title} lede={copy.lede} note={copy.note} />
      {rows.length === 0 ? (
        <Panel><p className="text-sm text-[var(--color-muted)]">
          No arms with an extractable erythema outcome in this class.
        </p></Panel>
      ) : (
        <>
          <Panel><Forest xLabel="MED change from baseline (%) — descriptive, no confidence intervals"
            rows={rows.filter((r) => r.pct_change !== null).map((r) => ({
              label: `${r.family_key}: ${r.arm_key}`,
              sub: r.design.startsWith("rct") ? "controlled" : "uncontrolled",
              value: +(r.pct_change as string),
              muted: r.arm_role === "placebo_control",
            }))} /></Panel>
          <Panel className="mt-3">
            <Table head={["Trial", "Arm", "Nutrients", "Design", "MED change"]}>
              {rows.map((r, i) => (
                <tr key={i}>
                  <Td><Code>{r.family_key}</Code></Td>
                  <Td>{r.arm_key}{" "}
                    {r.arm_role === "placebo_control" && <Tag tone="null">control</Tag>}</Td>
                  <Td className="text-[12.5px]">{r.nutrients ?? "—"}
                    {(r.nutrients ?? "").split("+").length > 1 &&
                      <> <Tag tone="null">multi</Tag></>}</Td>
                  <Td>{r.design.startsWith("rct") ? <Tag tone="good">controlled</Tag>
                    : <Tag tone="null">uncontrolled</Tag>}</Td>
                  <Td num>{r.pct_change === null ? "—" : pct(+r.pct_change)}</Td>
                </tr>
              ))}
            </Table>
          </Panel>
        </>
      )}
      <p className="text-[13px] text-[var(--color-muted)] mt-3 max-w-[82ch]">
        Percent changes are within-arm and carry no confidence intervals: the variance of a paired
        change needs the pre/post correlation, which no trial in this dataset reports. Control arms
        are shown because they move too — sometimes substantially, and in both directions.
      </p>
    </>
  );
}
