'use client';
import { Fragment, useMemo, useState } from 'react';
import Plot from '@/components/Plot';
import { Async, Note, PageHeader, Section, Segmented } from '@/components/ui';
import { useApi } from '@/lib/api';
import { monthYear, num, pval } from '@/lib/format';
import { colors, layout, modelColors } from '@/lib/theme';

const METRICS = [
  { value: 'RMSE', label: 'RMSE', digits: 2, unit: 'points d’indice' },
  { value: 'MAE', label: 'MAE', digits: 2, unit: 'points d’indice' },
  { value: 'MAPE', label: 'MAPE', digits: 2, unit: '%' },
  { value: 'MASE', label: 'MASE', digits: 2, unit: 'sans unité' },
];
const BASELINES = ['naive', 'snaive'];
const ALPHA = 0.05;

function Protocol({ ev }) {
  const p = ev.protocol;
  const sel = p.sarima_selection.best;
  const items = [
    ['Série', `${p.series}, ${monthYear(p.data_start)} à ${monthYear(p.data_end)} (${p.n_obs} mois)`],
    ['Backtest', `${p.n_origins} origines mensuelles, de ${monthYear(p.first_origin)} à ${monthYear(p.last_origin)}, fenêtre d’apprentissage croissante ; chaque modèle est réestimé à chaque origine`],
    ['Horizons', `1 à ${p.max_horizon} mois ; tous les modèles sont évalués sur exactement les mêmes dates`],
    ['Références', 'Naïf (dernière valeur observée) et naïf saisonnier (même mois de l’année précédente)'],
    ['Ordre SARIMA', `(${sel.order.join(',')})(${sel.seasonal_order.join(',')}) choisi par AIC sur les seules données antérieures à la première origine`],
    ['Tests', 'Diebold-Mariano (perte quadratique, correction de Harvey-Leybourne-Newbold), Ljung-Box sur les erreurs à 1 mois'],
  ];
  return (
    <dl className="grid gap-x-8 gap-y-3 text-[15px] sm:grid-cols-[10rem_1fr]">
      {items.map(([k, v]) => (
        <Fragment key={k}>
          <dt className="text-muted">{k}</dt>
          <dd className="text-ink">{v}</dd>
        </Fragment>
      ))}
    </dl>
  );
}

function ScoreTable({ ev, metric }) {
  const m = METRICS.find((x) => x.value === metric);
  const hs = ev.protocol.report_horizons;
  const idx = Object.fromEntries(ev.models.map((k, i) => [k, i]));
  const best = Object.fromEntries(hs.map((h) => [h, Math.min(...ev.models.map((k) => ev.per_model[k].by_horizon[h - 1][metric]))]));
  const bestBaseline = (h) => BASELINES.filter((b) => ev.models.includes(b))
    .reduce((a, b) => (ev.per_model[a].by_horizon[h - 1].RMSE <= ev.per_model[b].by_horizon[h - 1].RMSE ? a : b));

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[560px] text-[15px]">
        <thead>
          <tr className="border-b border-line text-left text-sm text-muted">
            <th className="py-2 pr-3 font-normal">Modèle</th>
            {hs.map((h) => <th key={h} className="py-2 px-3 text-right font-normal">{h} mois</th>)}
            <th className="py-2 pl-3 text-right font-normal">Moyenne 1-12</th>
          </tr>
        </thead>
        <tbody>
          {ev.models.map((k) => {
            const pm = ev.per_model[k];
            const isBase = BASELINES.includes(k);
            return (
              <tr key={k} className={`border-b border-line/60 last:border-0 ${isBase ? 'text-muted' : 'text-ink'}`}>
                <th scope="row" className="py-2.5 pr-3 text-left font-normal">
                  <span className="flex items-center gap-2">
                    <span className="h-2.5 w-2.5 rounded-full" style={{ background: modelColors[k] }} />
                    {pm.label}
                    {isBase && <span className="text-xs text-muted">référence</span>}
                  </span>
                </th>
                {hs.map((h) => {
                  const v = pm.by_horizon[h - 1][metric];
                  const base = bestBaseline(h);
                  const cell = ev.dm[String(h)][idx[k]]?.[idx[base]];
                  const sig = !isBase && cell?.p != null && cell.p < ALPHA && cell.stat < 0;
                  const isBest = Math.abs(v - best[h]) < 1e-12;
                  return (
                    <td key={h} className="py-2.5 px-3 text-right">
                      <span className={isBest ? 'rounded bg-majorelle-soft px-1.5 py-0.5 font-semibold text-majorelle' : ''}>
                        {num(v, m.digits)}
                      </span>
                      {sig && <sup className="ml-0.5 text-majorelle" title="significativement meilleur que la meilleure référence">*</sup>}
                    </td>
                  );
                })}
                <td className="py-2.5 pl-3 text-right text-muted">{metric in pm.avg ? num(pm.avg[metric], m.digits) : '–'}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <Note>
        {m.label} en {m.unit}. Plus bas = meilleur ; meilleure valeur surlignée à chaque horizon. Un astérisque
        marquerait un modèle significativement meilleur (DM, p &lt; 0,05) que la meilleure des deux références :
        {' '}{ev.conclusion.by_horizon.some((f) => f.significant) ? 'voir les cellules marquées.' : 'aucun ne l’est ici.'}
      </Note>
    </div>
  );
}

function HorizonChart({ ev, metric }) {
  const data = useMemo(() => ev.models.map((k) => {
    const bh = ev.per_model[k].by_horizon;
    return {
      x: bh.map((r) => r.h), y: bh.map((r) => r[metric]), type: 'scatter', mode: 'lines+markers', name: ev.per_model[k].label,
      line: { color: modelColors[k], width: BASELINES.includes(k) ? 1.5 : 2.4, dash: BASELINES.includes(k) ? 'dot' : 'solid' },
      marker: { size: 5 }, hovertemplate: `${ev.per_model[k].label} : %{y:.2f}<extra></extra>`,
    };
  }), [ev, metric]);
  const lay = useMemo(() => layout({
    xaxis: { title: { text: 'horizon de prévision (mois)', font: { size: 12 } }, dtick: 1 },
    margin: { b: 72 }, legend: { y: -0.25 },
  }), []);
  return <Plot data={data} layout={lay} height={380} />;
}

function DMTable({ ev, h }) {
  const matrix = ev.dm[String(h)];
  const label = (k) => ev.per_model[k].label;
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[640px] text-sm">
        <thead>
          <tr className="text-muted">
            <th className="py-2 pr-3 text-left font-normal">Ligne comparée à colonne</th>
            {ev.models.map((k) => <th key={k} className="py-2 px-2 text-center font-normal">{label(k)}</th>)}
          </tr>
        </thead>
        <tbody>
          {ev.models.map((row, i) => (
            <tr key={row}>
              <th scope="row" className="py-1 pr-3 text-left font-normal text-ink">{label(row)}</th>
              {ev.models.map((col, j) => {
                const c = matrix[i][j];
                if (!c) return <td key={col} className="p-1"><div className="h-10 rounded bg-paper" /></td>;
                const sig = c.p != null && c.p < ALPHA;
                const better = c.stat != null && c.stat < 0;
                const cls = !sig ? 'bg-paper text-muted' : better ? 'bg-mint-soft text-mint font-semibold' : 'bg-rose-soft text-rose font-semibold';
                return (
                  <td key={col} className="p-1">
                    <div className={`flex h-10 flex-col items-center justify-center rounded leading-tight ${cls}`}
                      title={c.p == null ? 'erreurs identiques' : `${label(row)} ${better ? 'meilleur' : 'moins bon'} que ${label(col)}, p = ${pval(c.p)}`}>
                      <span>{c.p == null ? '=' : pval(c.p)}</span>
                      {sig && <span className="text-[11px] font-normal">{better ? 'meilleur' : 'moins bon'}</span>}
                    </div>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <Note>
        Chaque case donne la p-value du test de Diebold-Mariano entre le modèle de la ligne et celui de la colonne.
        En vert : la ligne est significativement plus précise (p &lt; 0,05) ; en rouge : significativement moins précise ;
        en gris : différence non significative. « = » : prévisions identiques à cet horizon.
      </Note>
    </div>
  );
}

function CoverageChart({ ev }) {
  const labels = ev.models.map((k) => ev.per_model[k].label);
  const pick = (regime) => ev.models.map((k) => ev.per_model[k].regimes[regime].all.coverage95);
  const data = [
    { type: 'bar', name: 'Hors choc', x: labels, y: pick('calm'), marker: { color: colors.majorelle },
      hovertemplate: 'hors choc : %{y:.0f} %<extra></extra>' },
    { type: 'bar', name: 'Choc 2022-2023', x: labels, y: pick('shock'), marker: { color: colors.rose },
      hovertemplate: 'pendant le choc : %{y:.0f} %<extra></extra>' },
  ];
  const lay = layout({
    barmode: 'group', bargap: 0.3, hovermode: 'x unified',
    yaxis: { range: [0, 105], ticksuffix: ' %' },
    shapes: [{ type: 'line', xref: 'paper', x0: 0, x1: 1, y0: 95, y1: 95, line: { color: colors.saffron, dash: 'dash', width: 1.5 } }],
    annotations: [{ xref: 'paper', x: 1, y: 95, xanchor: 'right', yanchor: 'bottom', showarrow: false, text: 'objectif 95 %', font: { size: 11, color: colors.saffron } }],
  });
  return <Plot data={data} layout={lay} height={320} />;
}

export default function Comparison() {
  const ev = useApi('/api/evaluation');
  const [metric, setMetric] = useState('RMSE');
  const [h, setH] = useState(1);

  return (
    <>
      <PageHeader title="Comparaison des modèles" />
      <Async state={ev} height={400}>
        {(e) => (
          <>
            <p className="-mt-4 mb-10 max-w-[60ch] font-condensed text-2xl sm:text-[28px] font-medium leading-snug text-ink">
              {e.conclusion.headline}
            </p>

            <Section title="Protocole d’évaluation" surface={false}>
              <Protocol ev={e} />
            </Section>

            <Section
              title="Précision par horizon"
              description="Erreurs de prévision mesurées sur le backtest."
              actions={<Segmented label="Métrique" value={metric} onChange={setMetric} options={METRICS} />}
            >
              <ScoreTable ev={e} metric={metric} />
            </Section>

            <Section title={`${metric} selon l’horizon de prévision`} description="Les références sont en pointillés.">
              <HorizonChart ev={e} metric={metric} />
            </Section>

            <Section
              title="Les écarts sont-ils significatifs ?"
              description="Test de Diebold-Mariano sur les erreurs appariées, pour chaque paire de modèles."
              actions={(
                <Segmented label="Horizon" value={h} onChange={setH}
                  options={e.protocol.report_horizons.map((x) => ({ value: x, label: `${x} mois` }))} />
              )}
            >
              <DMTable ev={e} h={h} />
            </Section>

            <Section
              title="Fiabilité des intervalles de prévision"
              description="Part des valeurs observées tombées dans l’intervalle à 95 %, tous horizons confondus."
            >
              <CoverageChart ev={e} />
            </Section>

            <Section title="Conclusion" surface={false}>
              <div className="max-w-[72ch] space-y-6 text-[16px] leading-relaxed text-ink">
                <div>
                  <h3 className="mb-2 text-lg font-semibold">Par horizon</h3>
                  <ul className="list-disc space-y-2 pl-5">
                    {e.conclusion.by_horizon.map((f) => <li key={f.horizon}>{f.text}</li>)}
                  </ul>
                </div>
                <div>
                  <h3 className="mb-2 text-lg font-semibold">Intervalles et résidus</h3>
                  <ul className="list-disc space-y-2 pl-5">
                    {e.conclusion.calibration.map((t) => <li key={t}>{t}</li>)}
                    <li>{e.conclusion.diagnostics}</li>
                    {e.conclusion.shock && <li>{e.conclusion.shock}</li>}
                  </ul>
                </div>
                <div>
                  <h3 className="mb-2 text-lg font-semibold">Ce qu’il faut en retenir</h3>
                  <p>
                    Sur une série aussi lisse que l’IPC, la dernière valeur observée est une prévision difficile à
                    battre. Les modèles réduisent un peu l’erreur à 6-12 mois, mais 48 origines ne suffisent pas à
                    rendre ce gain statistiquement significatif, et aucun ne pouvait anticiper le choc de 2022. Pour
                    progresser, il faudrait des variables explicatives (prix de l’énergie, change, taux directeur) ou
                    une combinaison de modèles.
                  </p>
                </div>
                <div>
                  <h3 className="mb-2 text-lg font-semibold">Limites</h3>
                  <ul className="list-disc space-y-2 pl-5 text-muted">
                    {e.conclusion.limitations.map((t) => <li key={t}>{t}</li>)}
                  </ul>
                </div>
              </div>
              <Note>
                Résultats générés le {e.generated_at} par <code className="rounded bg-surface px-1">python -m evaluation.run_backtest</code>{' '}
                (Python {e.protocol.python}, statsmodels {e.protocol.versions.statsmodels}, Prophet {e.protocol.versions.prophet},
                TensorFlow {e.protocol.versions.tensorflow}). Graines aléatoires fixes.
              </Note>
            </Section>
          </>
        )}
      </Async>
    </>
  );
}
