'use client';
import { useMemo, useState } from 'react';
import Plot from '@/components/Plot';
import { Async, PageHeader, Section, Segmented } from '@/components/ui';
import { useApi } from '@/lib/api';
import { monthYear, pct, signedPct } from '@/lib/format';
import { colors, layout, palette } from '@/lib/theme';

const yoy = (values) => values.map((v, i) => (i < 12 || v == null || values[i - 12] == null ? null : (v / values[i - 12] - 1) * 100));

function SeriesChart({ payload, measure, highlight }) {
  const data = useMemo(() => payload.series.map((s, i) => {
    const isRef = s.key === highlight;
    const y = measure === 'yoy' ? yoy(s.values) : s.values;
    return {
      x: payload.dates, y, name: s.name, type: 'scatter', mode: 'lines',
      line: { color: isRef ? colors.ink : palette[i % palette.length], width: isRef ? 2.6 : 1.3 },
      opacity: isRef ? 1 : 0.75,
      hovertemplate: `${s.name} : %{y:.1f}${measure === 'yoy' ? ' %' : ''}<extra></extra>`,
    };
  }), [payload, measure, highlight]);

  const lay = useMemo(() => layout({
    hovermode: 'closest',
    yaxis: { ticksuffix: measure === 'yoy' ? ' %' : '', zeroline: measure === 'yoy' },
    xaxis: measure === 'yoy' ? { range: [payload.dates[12], payload.dates.at(-1)] } : {},
    legend: { y: -0.15 },
    margin: { b: 20 },
  }), [measure, payload]);

  return <Plot data={data} layout={lay} height={440} />;
}

function Ranking({ rows, label }) {
  return (
    <table className="w-full text-[15px]">
      <caption className="sr-only">{label}</caption>
      <thead>
        <tr className="border-b border-line text-left text-sm text-muted">
          <th className="py-2 pr-3 font-normal">{label}</th>
          <th className="py-2 px-3 text-right font-normal">Sur 12 mois</th>
          <th className="py-2 pl-3 text-right font-normal">Depuis 2017</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.key} className="border-b border-line/60 last:border-0">
            <td className="py-2 pr-3 text-ink">{r.name}</td>
            <td className={`py-2 px-3 text-right font-medium ${r.inflation >= 0 ? 'text-rose' : 'text-mint'}`}>{signedPct(r.inflation)}</td>
            <td className="py-2 pl-3 text-right text-muted">{signedPct(r.cumulative)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

const measures = [
  { value: 'yoy', label: 'Inflation sur 12 mois' },
  { value: 'level', label: 'Indice (2017 = 100)' },
];

export default function Dashboard() {
  const kpis = useApi('/api/eda/kpis');
  const cities = useApi('/api/eda/series/cities');
  const cats = useApi('/api/eda/series/categories');
  const [cityMeasure, setCityMeasure] = useState('yoy');
  const [catMeasure, setCatMeasure] = useState('yoy');
  const latest = kpis.data ? monthYear(kpis.data.latest_date) : '';

  return (
    <>
      <PageHeader title="Villes et catégories">
        L’inflation nationale cache de fortes différences selon la ville et le type de dépense. Cliquez sur une
        légende pour masquer une série, double-cliquez pour l’isoler.
      </PageHeader>

      <div className="grid gap-8 lg:grid-cols-2">
        <Section title="Villes où les prix augmentent le plus" description={`Inflation sur 12 mois en ${latest}.`}>
          <Async state={kpis} height={220}>{(k) => <Ranking rows={k.top_cities} label="Ville" />}</Async>
        </Section>
        <Section title="Postes de dépense les plus inflationnistes" description={`Niveau national, ${latest}.`}>
          <Async state={kpis} height={220}>{(k) => <Ranking rows={k.top_categories} label="Catégorie" />}</Async>
        </Section>
      </div>

      <Section
        title="Évolution par ville"
        description="La moyenne nationale est en trait épais."
        actions={<Segmented label="Mesure" value={cityMeasure} onChange={setCityMeasure} options={measures} />}
      >
        <Async state={cities} height={440}>
          {(d) => <SeriesChart payload={d} measure={cityMeasure} highlight="National" />}
        </Async>
      </Section>

      <Section
        title="Évolution par catégorie (COICOP)"
        description="Les 12 divisions de la consommation, au niveau national."
        actions={<Segmented label="Mesure" value={catMeasure} onChange={setCatMeasure} options={measures} />}
      >
        <Async state={cats} height={440}>{(d) => <SeriesChart payload={d} measure={catMeasure} />}</Async>
      </Section>
    </>
  );
}
