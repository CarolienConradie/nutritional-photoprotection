import { useEffect, useState } from "react";
import { useApi, num, STATIC_API } from "../lib/api";
import { Loading, PageHead, Panel, Table, Td } from "../components/UI";

type Food = { description: string; food_category: string | null; amount_per_100g: string; unit: string };
type Combined = { description: string; food_category: string | null;
                  epa_dha_g_per_100g: string; grams_for_4g_dose: string | null };

const NUTRIENTS = [
  ["EPA", "EPA (20:5 n-3)"], ["DHA", "DHA (22:6 n-3)"], ["ALA", "ALA (18:3 n-3)"],
  ["LA", "Linoleic acid (18:2 n-6)"], ["AA", "Arachidonic acid"], ["SFA", "Saturated fat"],
  ["MUFA", "Monounsaturated"], ["PUFA", "Polyunsaturated"], ["VIT_C", "Vitamin C"],
  ["VIT_E", "Vitamin E"], ["BETA_CAROTENE", "Beta-carotene"], ["LYCOPENE", "Lycopene"],
  ["LUTEIN", "Lutein + zeaxanthin"], ["SELENIUM", "Selenium"],
] as const;

export default function Foods() {
  const [nutrient, setNutrient] = useState("EPA");
  const [search, setSearch] = useState("");
  // The query hits an ILIKE '%...%' scan over every food, and useApi clears its data on each
  // new path, so refetching per keystroke both hammers the database and blanks the table
  // under the reader's cursor. Settle first, then ask.
  const [query, setQuery] = useState("");
  useEffect(() => {
    const t = setTimeout(() => setQuery(search), 250);
    return () => clearTimeout(t);
  }, [search]);
  // A static build has one file per nutrient and no query string to send, so the name
  // filter and the row cap are applied here instead of by the database. The live API keeps
  // doing both server-side, over all 7,730 foods rather than the exported slice.
  const qs = STATIC_API
    ? `/api/foods?nutrient=${nutrient}`
    : `/api/foods?nutrient=${nutrient}&limit=25${query ? `&search=${encodeURIComponent(query)}` : ""}`;
  const { data: fetched, error } = useApi<Food[]>(qs);
  const { data: combined } = useApi<Combined[]>("/api/foods/combined?limit=12");
  const { data: pop } = useApi<{ trial_doses: { nutrient_code: string; family_key: string; dose: number | string }[] }>("/api/population");
  // EPA and DHA summed per trial, as on the Overview and Population pages.
  const perTrial = new Map<string, number>();
  for (const d of pop?.trial_doses ?? []) {
    if (d.nutrient_code === "EPA" || d.nutrient_code === "DHA")
      perTrial.set(d.family_key, (perTrial.get(d.family_key) ?? 0) + +d.dose);
  }
  const doses = [...perTrial.values()];
  const doseRange = doses.length
    ? `${num(Math.min(...doses), 1)}–${num(Math.max(...doses), 1)}`
    : null;

  const data = !fetched ? fetched : !STATIC_API ? fetched : fetched
    .filter((f) => !query || f.description.toLowerCase().includes(query.toLowerCase()))
    .slice(0, 25);

  return (
    <>
      <PageHead title="Food explorer"
        lede={<>Nutrient composition per 100 g from USDA FoodData Central (SR Legacy). This is
          descriptive reference data: it shows what foods contain, not what they do.</>}
        note={<>No food here is labelled good or bad. A food being high in a nutrient says nothing
          about whether that nutrient affects UV response — that question is answered, or not
          answered, by the trials.</>} />

      <div className="flex gap-3 mb-4 flex-wrap items-center">
        <select value={nutrient} onChange={(e) => setNutrient(e.target.value)}
          className="bg-[var(--color-panel)] border border-[var(--color-line)] rounded-md px-3 py-1.5 text-sm">
          {NUTRIENTS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
        <input value={search} onChange={(e) => setSearch(e.target.value)}
          placeholder="Filter foods by name…"
          className="bg-[var(--color-panel)] border border-[var(--color-line)] rounded-md px-3 py-1.5 text-sm min-w-[220px]" />
      </div>

      {!data ? <Loading error={error} /> : (
        <Panel>
          <Table head={["Food", "Category", `Per 100 g`]}>
            {data.map((f, i) => (
              <tr key={i}>
                <Td className="whitespace-normal min-w-[26ch] max-w-[44ch]">{f.description}</Td>
                <Td className="text-[var(--color-muted)] text-[12.5px]">{f.food_category ?? "—"}</Td>
                <Td num>{num(+f.amount_per_100g, 2)} {f.unit.replace("/100g", "")}</Td>
              </tr>))}
          </Table>
        </Panel>
      )}

      {combined && (
        <>
          <h2 className="text-lg font-semibold mt-10 mb-2">
            How much food matches a clinical trial dose?
          </h2>
          <p className="text-[var(--color-muted)] text-sm mb-3 max-w-[80ch]">
            {doseRange && <>The omega-3 trials gave {doseRange} g of EPA+DHA a day. </>}
            This is how much of each food, eaten <em>every day</em>, would supply 4 g of EPA+DHA,
            the highest dose used.
          </p>
          <Panel>
            <Table head={["Food", "EPA+DHA per 100 g", "Daily portion for a 4 g dose"]}>
              {combined.map((f, i) => (
                <tr key={i}>
                  <Td className="whitespace-normal min-w-[26ch] max-w-[44ch]">{f.description}</Td>
                  <Td num>{num(+f.epa_dha_g_per_100g, 2)} g</Td>
                  <Td num>{f.grams_for_4g_dose ? `${num(+f.grams_for_4g_dose)} g` : "—"}</Td>
                </tr>))}
            </Table>
          </Panel>
        </>
      )}
    </>
  );
}
