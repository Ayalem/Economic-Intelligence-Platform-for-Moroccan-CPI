'use client';
import Link from 'next/link';
import { useMemo } from 'react';
import Plot from '@/components/Plot';
import { Async, Loading } from '@/components/ui';
import { useApi } from '@/lib/api';
import { monthYear, num, pct, pp } from '@/lib/format';
import { colors, layout } from '@/lib/theme';

function InflationChart({ series, kpis }) {
  const data = useMemo(() => [
    {
      x: series.dates, y: series.inflation, type: 'scatter', mode: 'lines', name: 'Inflation sur 12 mois',
      line: { color: colors.majorelle, width: 2.2 }, fill: 'tozeroy', fillcolor: 'rgba(79,70,200,0.08)',
      hovertemplate: '%{y:.1f} %<extra></extra>',
    },
    {
      x: [kpis.latest_date], y: [kpis.inflation_yoy], type: 'scatter', mode: 'markers', hoverinfo: 'skip',
      marker: { color: colors.saffron, size: 10, line: { color: '#fff', width: 2 } }, showlegend: false,
    },
  ], [series, kpis]);

  const lay = useMemo(() => layout({
    showlegend: false,
    margin: { t: 24, b: 36, l: 44 },
    yaxis: { ticksuffix: ' %', zeroline: true },
    hovermode: 'x',
    shapes: [{
      type: 'rect', xref: 'x', yref: 'paper', x0: series.dates[0], x1: series.rebased_until, y0: 0, y1: 1,
      fillcolor: 'rgba(27,33,64,0.035)', line: { width: 0 }, layer: 'below',
    }],
    annotations: [
      {
        x: kpis.peak_inflation.date, y: kpis.peak_inflation.value, text: `Pic : ${num(kpis.peak_inflation.value)} %`,
        showarrow: true, arrowhead: 0, arrowcolor: colors.muted, ax: -60, ay: -8,
        font: { size: 12, color: colors.ink }, bgcolor: '#fff',
      },
      {
        x: series.dates[0], y: 1, xref: 'x', yref: 'paper', xanchor: 'left', yanchor: 'top', showarrow: false,
        text: 'Série rétropolée (base 2006)', font: { size: 11, color: colors.muted },
      },
    ],
  }), [series, kpis]);

  return <Plot data={data} layout={lay} height={380} />;
}

const facts = (k) => [
  { value: pct(k.annual_inflation.value), label: `Inflation moyenne en ${k.annual_inflation.year}`, sub: `contre ${pct(k.annual_inflation.previous)} en ${k.annual_inflation.year - 1}` },
  { value: pct(k.peak_inflation.value), label: 'Pic depuis 2018', sub: monthYear(k.peak_inflation.date) },
  { value: pct(k.cumulative_since_2017), label: 'Hausse des prix depuis 2017', sub: `indice ${num(k.latest_index)} (2017 = 100)` },
  { value: pct(k.mean_inflation_since_2018), label: 'Inflation moyenne 2018-2025', sub: 'sur 12 mois glissants' },
];

const sections = [
  { href: '/dashboard', title: 'Villes et catégories', text: 'Où et sur quels postes de dépense les prix augmentent le plus, pour 18 villes et 12 divisions COICOP.' },
  { href: '/correlations', title: 'Corrélations', text: 'Quels postes évoluent ensemble, et si l’un précède l’autre (corrélation croisée, causalité de Granger).' },
  { href: '/clustering', title: 'Clustering', text: 'Des groupes de catégories et de villes au profil d’inflation comparable.' },
  { href: '/forecast', title: 'Prévisions', text: 'L’IPC national des 12 prochains mois selon six modèles, avec leurs intervalles de prévision.' },
  { href: '/comparison', title: 'Comparaison des modèles', text: 'Quel modèle prévoit le mieux, à quel horizon, et si l’écart est statistiquement significatif.' },
  { href: '/analyses', title: 'Énergie et inflation', text: 'D’où vient le choc de 2022-2023, comment l’énergie se diffuse aux prix alimentaires, et ce qu’en tirer pour les politiques publiques.' },
];

export default function Home() {
  const kpis = useApi('/api/eda/kpis');
  const series = useApi('/api/eda/inflation');

  return (
    <>
      <Async state={kpis} height={140}>
        {(k) => (
          <header className="max-w-[30ch] sm:max-w-[34ch]">
            <p className="text-[15px] text-muted">Indice des prix à la consommation, Maroc</p>
            <h1 className="mt-2 text-4xl sm:text-5xl lg:text-6xl font-bold leading-[1.05] text-ink">
              Les prix ont augmenté de {num(k.inflation_yoy)} % en un an
            </h1>
            <p className="mt-4 text-[17px] text-muted">
              Glissement annuel de {monthYear(k.latest_date)}, {pp(k.inflation_change_pp)} par rapport à l’an dernier.
              Variation sur un mois : {pct(k.monthly_change)}.
            </p>
          </header>
        )}
      </Async>

      <div className="mt-8 rounded-lg border border-line bg-surface p-3 sm:p-5">
        <div className="mb-1 flex flex-wrap items-baseline justify-between gap-2 px-1">
          <h2 className="text-lg font-semibold">Inflation sur 12 mois depuis 2008</h2>
          <span className="text-[13px] text-muted">en %, IPC national général</span>
        </div>
        {kpis.data && series.data ? <InflationChart series={series.data} kpis={kpis.data} /> : <Loading height={380} />}
      </div>

      {kpis.data && (
        <dl className="mt-8 grid grid-cols-2 gap-x-8 gap-y-6 border-y border-line py-6 lg:grid-cols-4">
          {facts(kpis.data).map((f) => (
            <div key={f.label}>
              <dt className="text-sm text-muted">{f.label}</dt>
              <dd className="mt-1 font-condensed text-3xl font-semibold text-ink">{f.value}</dd>
              <dd className="text-[13px] text-muted">{f.sub}</dd>
            </div>
          ))}
        </dl>
      )}

      <section className="mt-12">
        <h2 className="text-xl font-semibold">Explorer</h2>
        <ul className="mt-4 divide-y divide-line border-y border-line">
          {sections.map((s) => (
            <li key={s.href}>
              <Link href={s.href} className="group grid gap-1 py-4 sm:grid-cols-[16rem_1fr] sm:gap-6">
                <span className="font-medium text-ink group-hover:text-majorelle">{s.title}</span>
                <span className="text-[15px] text-muted">{s.text}</span>
              </Link>
            </li>
          ))}
        </ul>
        <p className="mt-6 max-w-[72ch] text-[13px] leading-relaxed text-muted">
          Source : Haut-Commissariat au Plan (HCP). L’IPC base 2017 couvre 2017-2025 ; la période 2007-2016 est
          raccordée à partir de l’ancienne base 2006, par la moyenne de l’année de chevauchement 2017.
        </p>
      </section>
    </>
  );
}
