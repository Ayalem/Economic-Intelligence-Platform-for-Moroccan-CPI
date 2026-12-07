'use client';
import { useMemo, useState } from 'react';
import Plot from '@/components/Plot';
import { Async, Note, PageHeader, Section, Segmented, Select } from '@/components/ui';
import { useApi } from '@/lib/api';
import { num, pText, pval } from '@/lib/format';
import { colors, layout } from '@/lib/theme';

const transforms = [
  { value: 'yoy', label: 'Inflation sur 12 mois' },
  { value: 'mom', label: 'Variation mensuelle' },
  { value: 'level', label: 'Niveaux (trompeur)' },
];

const divergent = [
  [0, colors.rose], [0.5, '#FFFFFF'], [1, colors.majorelle],
];

function Heatmap({ m }) {
  const offDiag = m.matrix.flatMap((r, i) => r.filter((_, j) => i !== j));
  const mean = offDiag.reduce((a, b) => a + b, 0) / offDiag.length;
  const data = useMemo(() => [{
    type: 'heatmap', z: m.matrix, x: m.labels, y: m.labels, zmin: -1, zmax: 1, colorscale: divergent,
    text: m.matrix.map((r) => r.map((v) => num(v, 2))), texttemplate: '%{text}', textfont: { size: 10 },
    hovertemplate: '%{y} × %{x} : %{z:.2f}<extra></extra>', xgap: 1, ygap: 1,
    colorbar: { thickness: 10, len: 0.8, outlinewidth: 0, tickfont: { size: 10 } },
  }], [m]);
  const lay = useMemo(() => layout({
    hovermode: 'closest', margin: { l: 150, b: 120, t: 8, r: 8 },
    xaxis: { tickangle: -40, ticks: '', linecolor: 'rgba(0,0,0,0)' },
    yaxis: { autorange: 'reversed', gridcolor: 'rgba(0,0,0,0)' },
  }), []);
  return (
    <>
      <Plot data={data} layout={lay} height={560} />
      <Note>
        Corrélation moyenne entre catégories : <strong className="text-ink">{num(mean, 2)}</strong> sur {m.n_obs} mois
        (depuis {m.start.slice(0, 4)}).{' '}
        {m.transform === 'level'
          ? 'Les indices montent tous avec le temps : leurs niveaux sont presque toujours fortement corrélés, même sans lien économique. C’est une corrélation fallacieuse, montrée ici à titre de comparaison.'
          : 'Ces séries sont des variations de prix : une corrélation élevée traduit des mouvements communs, et non une simple tendance partagée.'}
      </Note>
    </>
  );
}

function PairAnalysis({ a, b }) {
  const state = useApi(a && b && a !== b ? `/api/correlation/pair?a=${a}&b=${b}` : null);
  if (a === b) return <p className="text-sm text-muted">Choisissez deux catégories différentes.</p>;
  return (
    <Async state={state} height={340}>
      {(p) => {
        const ccf = [{
          type: 'bar', x: p.ccf.lags, y: p.ccf.values,
          marker: { color: p.ccf.values.map((v) => (Math.abs(v) > p.ccf.band ? colors.majorelle : '#C9CCDA')) },
          hovertemplate: 'décalage %{x} mois : %{y:.2f}<extra></extra>',
        }];
        const ccfLayout = layout({
          hovermode: 'closest', showlegend: false, bargap: 0.25,
          xaxis: { title: { text: `décalage en mois (positif : ${p.a.label} en avance)`, font: { size: 12 } }, dtick: 2 },
          yaxis: { range: [-1, 1], zeroline: true },
          shapes: [p.ccf.band, -p.ccf.band].map((y) => ({
            type: 'line', xref: 'paper', x0: 0, x1: 1, y0: y, y1: y, line: { color: colors.saffron, dash: 'dot', width: 1.5 },
          })),
          margin: { b: 52 },
        });
        const gRow = (label, rows) => (
          <tr className="border-b border-line/60 last:border-0">
            <th scope="row" className="py-2 pr-4 text-left font-normal text-ink">{label}</th>
            {rows.map((r) => (
              <td key={r.lag} className={`py-2 px-2 text-right ${r.p < 0.05 ? 'font-semibold text-majorelle' : 'text-muted'}`}>{pval(r.p)}</td>
            ))}
          </tr>
        );
        return (
          <div className="grid gap-8 lg:grid-cols-[3fr_2fr]">
            <div>
              <h3 className="mb-1 text-base font-semibold">Corrélation croisée</h3>
              <p className="text-sm text-muted">
                Corrélation simultanée : {num(p.contemporaneous, 2)}. Les barres colorées dépassent le seuil de
                significativité à 95 % (±{num(p.ccf.band, 2)}).
              </p>
              <Plot data={ccf} layout={ccfLayout} height={300} />
            </div>
            <div>
              <h3 className="mb-1 text-base font-semibold">Causalité de Granger</h3>
              <p className="text-sm text-muted">
                p-values du test F selon le nombre de retards. Une valeur inférieure à 0,05 (en couleur) indique que le
                passé de la première série aide à prévoir la seconde.
              </p>
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-line text-muted">
                      <th className="py-2 pr-4 text-left font-normal">Retards (mois)</th>
                      {p.granger.a_to_b.map((r) => <th key={r.lag} className="py-2 px-2 text-right font-normal">{r.lag}</th>)}
                    </tr>
                  </thead>
                  <tbody>
                    {gRow(`${p.a.label} → ${p.b.label}`, p.granger.a_to_b)}
                    {gRow(`${p.b.label} → ${p.a.label}`, p.granger.b_to_a)}
                  </tbody>
                </table>
              </div>
              <Note>
                Analyse sur les variations mensuelles en log ({p.n_obs} mois). Test ADF de stationnarité :
                {pText(p.a.adf_p)} ({p.a.label}), {pText(p.b.adf_p)} ({p.b.label}). Granger mesure une
                antériorité statistique, pas une causalité économique.
              </Note>
            </div>
          </div>
        );
      }}
    </Async>
  );
}

export default function Correlations() {
  const [transform, setTransform] = useState('yoy');
  const matrix = useApi(`/api/correlation/matrix?transform=${transform}`);
  const meta = useApi('/api/meta');
  const [a, setA] = useState('07');
  const [b, setB] = useState('01');
  const options = (meta.data?.categories || []).map((c) => ({ value: c.code, label: c.short }));

  return (
    <>
      <PageHeader title="Corrélations entre catégories">
        Quels postes de dépense évoluent ensemble, et lesquels réagissent avant les autres ? Les calculs portent sur
        des variations de prix et non sur les niveaux d’indice, qui donneraient des corrélations trompeuses.
      </PageHeader>

      <Section
        title="Matrice de corrélation"
        description="Coefficient de Pearson entre les 12 divisions COICOP, au niveau national."
        actions={<Segmented label="Série utilisée" value={transform} onChange={setTransform} options={transforms} />}
      >
        <Async state={matrix} height={560}>{(m) => <Heatmap m={m} />}</Async>
      </Section>

      <Section
        title="Relation entre deux catégories"
        description="Décalages temporels et antériorité, sur les variations mensuelles."
        actions={options.length > 0 && (
          <div className="flex flex-wrap gap-3">
            <Select id="cat-a" label="Première catégorie" value={a} onChange={setA} options={options} />
            <Select id="cat-b" label="Seconde catégorie" value={b} onChange={setB} options={options} />
          </div>
        )}
      >
        <PairAnalysis a={a} b={b} />
      </Section>
    </>
  );
}
