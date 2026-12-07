'use client';
import Link from 'next/link';
import { useMemo, useState } from 'react';
import Plot from '@/components/Plot';
import { Async, Note, PageHeader, Section, Segmented } from '@/components/ui';
import { useApi } from '@/lib/api';
import { monthYear, num, pct } from '@/lib/format';
import { colors, layout, modelColors } from '@/lib/theme';

const HORIZONS = [1, 3, 6, 12];
const SHOCK = ['2022-01-01', '2023-12-01'];

const rgba = (hex, a) => {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
};

function band(x, lower, upper, color, alpha, name) {
  return {
    x: [...x, ...[...x].reverse()], y: [...upper, ...[...lower].reverse()],
    type: 'scatter', fill: 'toself', fillcolor: rgba(color, alpha), line: { width: 0 },
    hoverinfo: 'skip', name,
  };
}

function FutureChart({ f }) {
  const color = modelColors[f.model.key];
  const data = useMemo(() => {
    const start = f.history.dates.findIndex((d) => d >= '2019-01-01');
    const hx = f.history.dates.slice(start);
    const hy = f.history.values.slice(start);
    const lastX = hx.at(-1), lastY = hy.at(-1);
    const fx = [lastX, ...f.future.dates];
    const withLast = (arr) => [lastY, ...arr];
    return [
      band(fx, withLast(f.future.lower['95']), withLast(f.future.upper['95']), color, 0.12, 'Intervalle à 95 %'),
      band(fx, withLast(f.future.lower['80']), withLast(f.future.upper['80']), color, 0.22, 'Intervalle à 80 %'),
      { x: hx, y: hy, type: 'scatter', mode: 'lines', name: 'IPC observé', line: { color: colors.ink, width: 2 },
        hovertemplate: 'observé : %{y:.1f}<extra></extra>' },
      { x: fx, y: withLast(f.future.mean), type: 'scatter', mode: 'lines', name: `Prévision ${f.model.label}`,
        line: { color, width: 2.4, dash: 'dash' }, hovertemplate: 'prévu : %{y:.1f}<extra></extra>' },
    ];
  }, [f, color]);
  const lay = useMemo(() => layout({ margin: { b: 20 }, legend: { y: -0.12 } }), []);
  return <Plot data={data} layout={lay} height={420} />;
}

function BacktestChart({ f, h }) {
  const color = modelColors[f.model.key];
  const p = f.backtest[String(h)];
  const data = useMemo(() => [
    band(p.dates, p.lower95, p.upper95, color, 0.14, 'Intervalle à 95 %'),
    { x: p.dates, y: p.actual, type: 'scatter', mode: 'lines', name: 'IPC observé', line: { color: colors.ink, width: 2 },
      hovertemplate: 'observé : %{y:.1f}<extra></extra>' },
    { x: p.dates, y: p.mean, type: 'scatter', mode: 'lines+markers', name: `Prévu ${h} mois avant`,
      line: { color, width: 1.8 }, marker: { size: 4 }, hovertemplate: 'prévu : %{y:.1f}<extra></extra>' },
  ], [p, color, h]);
  const lay = useMemo(() => layout({
    margin: { b: 20 }, legend: { y: -0.12 },
    xaxis: { tickformat: '%m/%Y', hoverformat: '%m/%Y' },
    shapes: [{ type: 'rect', xref: 'x', yref: 'paper', x0: SHOCK[0], x1: SHOCK[1], y0: 0, y1: 1,
      fillcolor: rgba(colors.rose, 0.06), line: { width: 0 }, layer: 'below' }],
    annotations: [{ x: SHOCK[0], y: 1, xref: 'x', yref: 'paper', xanchor: 'left', yanchor: 'top', showarrow: false,
      text: 'Choc inflationniste', font: { size: 11, color: colors.rose } }],
  }), []);
  return <Plot data={data} layout={lay} height={380} />;
}

function Metrics({ f }) {
  const rows = f.metrics.filter((m) => HORIZONS.includes(m.h));
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[520px] text-sm">
        <thead>
          <tr className="border-b border-line text-left text-muted">
            <th className="py-2 pr-3 font-normal">Horizon</th>
            <th className="py-2 px-2 text-right font-normal">RMSE (points)</th>
            <th className="py-2 px-2 text-right font-normal">MAPE</th>
            <th className="py-2 px-2 text-right font-normal">MASE</th>
            <th className="py-2 px-2 text-right font-normal">Couverture 95 %</th>
            <th className="py-2 pl-2 text-right font-normal">Prévisions</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((m) => (
            <tr key={m.h} className="border-b border-line/60 last:border-0">
              <td className="py-2 pr-3 text-ink">{m.h} mois</td>
              <td className="py-2 px-2 text-right">{num(m.RMSE, 2)}</td>
              <td className="py-2 px-2 text-right">{pct(m.MAPE, 2)}</td>
              <td className="py-2 px-2 text-right">{num(m.MASE, 2)}</td>
              <td className="py-2 px-2 text-right">{pct(m.coverage95, 0)}</td>
              <td className="py-2 pl-2 text-right text-muted">{m.n}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function Forecast() {
  const models = useApi('/api/forecast/models');
  const [model, setModel] = useState('sarima');
  const [h, setH] = useState(1);
  const fc = useApi(`/api/forecast/${model}`);

  return (
    <>
      <PageHeader title="Prévisions de l’IPC national">
        Six modèles, des plus simples aux plus complexes. Chacun est réestimé sur toutes les données disponibles pour
        prévoir les 12 prochains mois, avec des intervalles de prévision.
      </PageHeader>

      <Async state={models} height={48}>
        {(list) => (
          <div className="mb-8">
            <Segmented
              label="Modèle"
              value={model}
              onChange={setModel}
              options={list.map((m) => ({ value: m.key, label: m.label }))}
            />
            <p className="mt-2 text-sm text-muted">{list.find((m) => m.key === model)?.spec}</p>
          </div>
        )}
      </Async>

      <Async state={fc} height={420}>
        {(f) => (
          <>
            <Section
              title={`Les 12 prochains mois selon ${f.model.label}`}
              description={`De ${monthYear(f.future.dates[0])} à ${monthYear(f.future.dates.at(-1))}. Prévision centrale en pointillés.`}
            >
              <FutureChart f={f} />
              <Note>
                Indice prévu en {monthYear(f.future.dates.at(-1))} : <strong className="text-ink">{num(f.future.mean.at(-1), 1)}</strong>{' '}
                (intervalle à 95 % : {num(f.future.lower['95'].at(-1), 1)} à {num(f.future.upper['95'].at(-1), 1)}), soit une
                inflation de {pct((f.future.mean.at(-1) / f.history.values.at(-1) - 1) * 100)} sur 12 mois.
              </Note>
            </Section>

            <Section
              title="Ce que le modèle aurait prévu par le passé"
              description="Backtest : à chaque mois de 2021 à 2025, le modèle est réestimé avec les seules données connues à cette date."
              actions={(
                <Segmented
                  label="Horizon"
                  value={h}
                  onChange={setH}
                  options={HORIZONS.map((x) => ({ value: x, label: `${x} mois` }))}
                />
              )}
            >
              <BacktestChart f={f} h={h} />
            </Section>

            <Section title="Précision mesurée sur le backtest">
              <Metrics f={f} />
              <Note>
                RMSE en points d’indice ; MASE inférieur à 1 = meilleur que la prévision saisonnière naïve sur
                l’échantillon d’apprentissage. Couverture : part des valeurs observées tombées dans l’intervalle à 95 %
                (idéalement proche de 95 %).{' '}
                <Link href="/comparison" className="font-medium text-majorelle underline-offset-2 hover:underline">
                  Comparer tous les modèles
                </Link>
              </Note>
            </Section>
          </>
        )}
      </Async>
    </>
  );
}
