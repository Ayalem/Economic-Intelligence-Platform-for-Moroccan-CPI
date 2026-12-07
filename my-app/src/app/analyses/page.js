'use client';
import { useMemo, useState } from 'react';
import Plot from '@/components/Plot';
import { Async, Note, PageHeader, Section, Segmented } from '@/components/ui';
import { useApi } from '@/lib/api';
import { num, pval } from '@/lib/format';
import { colors, layout } from '@/lib/theme';

const BLOCK_COLORS = {
  'Alimentation': colors.saffron,
  'Énergie (carburants, électricité, gaz)': colors.rose,
  'Transport hors carburants': '#3F8FC4',
  'Logement hors énergie': colors.mint,
  'Autres biens et services': '#B3B7C7',
};

const rgba = (hex, a) => {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
};

function Findings({ findings }) {
  return (
    <ol className="divide-y divide-line border-y border-line">
      {findings.map((f, i) => (
        <li key={f.id} className="grid gap-2 py-6 sm:grid-cols-[3rem_1fr]">
          <span className="font-condensed text-2xl font-semibold text-majorelle" aria-hidden>{i + 1}</span>
          <div className="max-w-[75ch]">
            <h3 className="text-lg font-semibold text-ink">{f.title}</h3>
            <p className="mt-1 text-[15px] leading-relaxed text-ink">{f.text}</p>
            <p className="mt-2 text-[15px] leading-relaxed text-muted">
              <span className="font-medium text-ink">Pour les politiques publiques : </span>{f.implication}
            </p>
          </div>
        </li>
      ))}
    </ol>
  );
}

function Contributions({ c }) {
  const data = useMemo(() => {
    const blocks = Object.keys(c.blocks).filter((k) => k !== 'Inflation totale');
    return [
      ...blocks.map((k) => ({
        type: 'bar', name: k, x: c.dates, y: c.blocks[k], marker: { color: BLOCK_COLORS[k] },
        hovertemplate: `${k} : %{y:.2f} pt<extra></extra>`,
      })),
      { type: 'scatter', mode: 'lines', name: 'Inflation totale', x: c.dates, y: c.blocks['Inflation totale'],
        line: { color: colors.ink, width: 2 }, hovertemplate: 'Inflation totale : %{y:.1f} %<extra></extra>' },
    ];
  }, [c]);
  const lay = useMemo(() => layout({ barmode: 'relative', bargap: 0.1, yaxis: { ticksuffix: ' pt' }, legend: { y: -0.15 }, margin: { b: 30 } }), []);
  return <Plot data={data} layout={lay} height={420} />;
}

const CHANNELS = [
  { value: 'brent', label: 'Brent → carburants' },
  { value: '0117', label: 'Carburants → légumes' },
  { value: '0115', label: 'Carburants → huiles' },
  { value: '01', label: 'Carburants → alimentation' },
  { value: '0111', label: 'Carburants → pain' },
  { value: 'food', label: 'Prix mondiaux → alimentation' },
];

function PassThrough({ p, channel }) {
  const r = channel === 'brent' ? p.brent_fuel : channel === 'food' ? p.world_food : p.fuel_to[channel];
  const color = channel === 'brent' ? colors.rose : channel === 'food' ? colors.saffron : colors.majorelle;
  const data = [
    { x: [...r.lags, ...[...r.lags].reverse()], y: [...r.hi, ...[...r.lo].reverse()], type: 'scatter', fill: 'toself',
      fillcolor: rgba(color, 0.15), line: { width: 0 }, hoverinfo: 'skip', name: 'Intervalle à 95 %' },
    { x: r.lags, y: r.cum, type: 'scatter', mode: 'lines+markers', name: 'Effet cumulé', line: { color, width: 2.4 },
      hovertemplate: 'après %{x} mois : %{y:.2f} %<extra></extra>' },
  ];
  const lay = layout({
    hovermode: 'closest', showlegend: false,
    xaxis: { title: { text: 'mois après la hausse', font: { size: 12 } }, dtick: 1 },
    yaxis: { zeroline: true, title: { text: '% pour une hausse de 1 %', font: { size: 12 } } },
    margin: { b: 48 },
  });
  return (
    <>
      <Plot data={data} layout={lay} height={340} />
      <Note>
        Effet cumulé sur {r.y.toLowerCase()} d’une hausse durable de 1 % de {r.x.toLowerCase()}
        {r.control ? `, à ${r.control.toLowerCase()} constants` : ''} : <strong className="text-ink">{num(r.final, 2)} %</strong>{' '}
        (intervalle à 95 % : {num(r.lo.at(-1), 2)} à {num(r.hi.at(-1), 2)} ; {r.n} mois). Régression à retards échelonnés sur
        les variations mensuelles désaisonnalisées, erreurs-types robustes (Newey-West).
      </Note>
    </>
  );
}

function SpilloverTable({ rows }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[680px] text-sm">
        <thead>
          <tr className="border-b border-line text-left text-muted">
            <th className="py-2 pr-3 font-normal">Source → cible</th>
            <th className="py-2 px-2 text-right font-normal">Corrélation croisée max.</th>
            <th className="py-2 px-2 text-right font-normal">Décalage</th>
            <th className="py-2 px-2 text-right font-normal">Granger p</th>
            <th className="py-2 px-2 text-right font-normal">p corrigée (FDR)</th>
            <th className="py-2 pl-2 text-right font-normal">Sens inverse p</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => {
            const sig = r.granger_q < 0.05;
            return (
              <tr key={`${r.source}${r.target}`} className="border-b border-line/60 last:border-0">
                <td className="py-2 pr-3 text-ink">{r.source} → {r.target}</td>
                <td className={`py-2 px-2 text-right ${Math.abs(r.ccf) > r.ccf_band ? 'text-ink' : 'text-muted'}`}>{num(r.ccf, 2)}</td>
                <td className="py-2 px-2 text-right text-muted">{r.ccf_lag} mois</td>
                <td className="py-2 px-2 text-right text-muted">{pval(r.granger_p)}</td>
                <td className={`py-2 px-2 text-right ${sig ? 'font-semibold text-majorelle' : 'text-muted'}`}>{pval(r.granger_q)}</td>
                <td className="py-2 pl-2 text-right text-muted">{pval(r.reverse_p)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function Administered({ ind, cf }) {
  const [view, setView] = useState('prices');
  const prices = [
    { code: '0722', color: colors.rose }, { code: '0452', color: colors.saffron }, { code: '0451', color: colors.majorelle },
  ].map(({ code, color }) => ({
    x: ind.dates, y: ind[code], type: 'scatter', mode: 'lines', name: ind.labels[code], line: { color, width: 2, shape: 'hv' },
    hovertemplate: `${ind.labels[code]} : %{y:.1f}<extra></extra>`,
  }));
  const scen = [
    { x: cf.dates, y: cf.actual, type: 'scatter', mode: 'lines', name: 'Inflation observée', line: { color: colors.ink, width: 2 },
      hovertemplate: 'observée : %{y:.1f} %<extra></extra>' },
    { x: cf.dates, y: cf.scenario, type: 'scatter', mode: 'lines', name: 'Si électricité et gaz avaient suivi les carburants',
      line: { color: colors.rose, width: 2, dash: 'dash' }, hovertemplate: 'scénario : %{y:.1f} %<extra></extra>' },
  ];
  const lay = layout({ legend: { y: -0.15 }, margin: { b: 20 }, yaxis: view === 'prices' ? {} : { ticksuffix: ' %' } });
  return (
    <>
      <div className="mb-3">
        <Segmented label="Vue" value={view} onChange={setView}
          options={[{ value: 'prices', label: 'Indices de prix (2017 = 100)' }, { value: 'scenario', label: 'Scénario sans prix administrés' }]} />
      </div>
      <Plot data={view === 'prices' ? prices : scen} layout={lay} height={380} />
    </>
  );
}

function CoreChart({ core, monetary }) {
  const series = [
    ['headline', 'Inflation totale', colors.ink, 2.4, 'solid'],
    ['food', 'Alimentation', colors.saffron, 1.5, 'solid'],
    ['energy', 'Énergie', colors.rose, 1.5, 'solid'],
    ['core', 'Sous-jacente (hors alimentation et énergie)', colors.majorelle, 2.4, 'solid'],
  ];
  const data = [
    ...series.map(([k, name, color, width, dash]) => ({
      x: core.dates, y: core[k], type: 'scatter', mode: 'lines', name, line: { color, width, dash },
      hovertemplate: `${name} : %{y:.1f} %<extra></extra>`,
    })),
    { x: monetary.dates, y: monetary.policy_rate, type: 'scatter', mode: 'lines', name: 'Taux directeur BAM',
      line: { color: colors.mint, width: 2, shape: 'hv', dash: 'dot' }, hovertemplate: 'taux directeur : %{y:.2f} %<extra></extra>' },
  ];
  const lay = layout({ yaxis: { ticksuffix: ' %' }, legend: { y: -0.15 }, margin: { b: 20 } });
  return <Plot data={data} layout={lay} height={400} />;
}

function Cities({ c }) {
  const rows = c.rows;
  const data = [{
    type: 'scatter', mode: 'markers+text', x: rows.map((r) => r.food_weight), y: rows.map((r) => r.mean_inflation_shock),
    text: rows.map((r) => r.city), textposition: 'top center', textfont: { size: 11, color: colors.ink },
    marker: { size: 11, color: rows.map((r) => r.peak_inflation), colorscale: [[0, '#F3D9A4'], [1, colors.rose]],
      line: { color: '#fff', width: 1 }, colorbar: { title: { text: 'Pic %', font: { size: 11 } }, thickness: 10, outlinewidth: 0 } },
    customdata: rows.map((r) => [r.peak_inflation, r.peak_date.slice(0, 7)]),
    hovertemplate: '<b>%{text}</b><br>alimentation %{x:.0f} % du panier<br>inflation moyenne 2022-23 %{y:.1f} %<br>pic %{customdata[0]:.1f} %<extra></extra>',
  }];
  const lay = layout({
    hovermode: 'closest', showlegend: false, margin: { b: 52 },
    xaxis: { title: { text: 'poids de l’alimentation dans le panier de la ville (%)', font: { size: 12 } } },
    yaxis: { ticksuffix: ' %', title: { text: 'inflation moyenne 2022-2023', font: { size: 12 } } },
  });
  return <Plot data={data} layout={lay} height={440} />;
}

export default function Analyses() {
  const state = useApi('/api/research');
  const [channel, setChannel] = useState('0117');

  return (
    <>
      <PageHeader title="Énergie, alimentation et inflation">
        Ce que les prix de 2017 à 2025 enseignent pour la politique économique : d’où est venu le choc de 2022-2023,
        comment l’énergie se diffuse aux autres prix, et ce qu’ont changé les prix administrés.
      </PageHeader>

      <Async state={state} height={400}>
        {(r) => (
          <>
            <Section title="Principaux constats" surface={false}>
              <Findings findings={r.findings} />
            </Section>

            <Section
              title="D’où vient l’inflation ?"
              description="Contribution de chaque groupe de produits à l’inflation sur 12 mois, en points. La somme des barres donne l’inflation totale."
            >
              <Contributions c={r.contributions} />
            </Section>

            <Section
              title="Comment un choc se transmet"
              description="Effet cumulé, mois après mois, d’une hausse durable de 1 % du prix source."
              actions={<Segmented label="Canal" value={channel} onChange={setChannel} options={CHANNELS} />}
            >
              <PassThrough p={r.passthrough} channel={channel} />
            </Section>

            <Section
              title="L’énergie précède-t-elle les autres prix ?"
              description="Corrélation croisée et test de causalité de Granger sur les variations mensuelles désaisonnalisées."
            >
              <SpilloverTable rows={r.spillovers} />
              <Note>
                Granger : le passé de la source améliore-t-il la prévision de la cible ? Nombre de retards choisi par AIC.
                La p-value corrigée contrôle le taux de fausses découvertes sur les 16 tests (Benjamini-Hochberg) ; en
                couleur, les liens qui restent significatifs. La colonne « sens inverse » teste la causalité dans l’autre direction.
              </Note>
            </Section>

            <Section
              title="Prix libres, prix administrés"
              description="Les carburants suivent le marché ; l’électricité et le gaz butane sont fixés par l’État."
            >
              <Administered ind={r.indices} cf={r.counterfactual} />
              <Note>
                Le scénario remplace l’indice de l’énergie du logement (électricité, gaz, combustibles :{' '}
                {num(r.counterfactual.weight_045 * 100, 1)} % du panier) par un indice qui évolue comme les carburants depuis
                janvier 2021. C’est un ordre de grandeur de la protection apportée par la compensation, pas une prévision.
              </Note>
            </Section>

            <Section
              title="Inflation sous-jacente et politique monétaire"
              description="Inflation sur 12 mois par composante, et taux directeur de Bank Al-Maghrib."
            >
              <CoreChart core={r.core} monetary={r.monetary} />
            </Section>

            <Section
              title="Un choc inégal selon les villes"
              description={`Chaque point est une ville. Corrélation de rang : ${num(r.cities.spearman, 2)} (p ${r.cities.spearman_p < 0.001 ? '< 0,001' : `= ${num(r.cities.spearman_p, 3)}`}).`}
            >
              <Cities c={r.cities} />
              <Note>
                Le poids de l’alimentation est estimé pour chaque ville à partir de ses propres indices, par la même méthode
                que les pondérations nationales.
              </Note>
            </Section>

            <Section title="Indicateurs à suivre" description="Signaux avancés identifiés par l’analyse." surface={false}>
              <table className="w-full max-w-[860px] text-[15px]">
                <thead>
                  <tr className="border-b border-line text-left text-sm text-muted">
                    <th className="py-2 pr-3 font-normal">Indicateur</th>
                    <th className="py-2 px-3 font-normal">Annonce</th>
                    <th className="py-2 pl-3 font-normal">Avec une avance de</th>
                  </tr>
                </thead>
                <tbody>
                  {r.indicators.map((i) => (
                    <tr key={i.name} className="border-b border-line/60 last:border-0">
                      <td className="py-2 pr-3 text-ink">{i.name}</td>
                      <td className="py-2 px-3 text-muted">{i.signal}</td>
                      <td className="py-2 pl-3 text-muted">{i.horizon}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Section>

            <Section title="Méthode, limites et sources" surface={false}>
              <div className="grid gap-8 lg:grid-cols-2 text-[14px] leading-relaxed">
                <div>
                  <h3 className="mb-2 font-semibold text-ink">Limites</h3>
                  <ul className="list-disc space-y-1.5 pl-5 text-muted">{r.limits.map((l) => <li key={l}>{l}</li>)}</ul>
                </div>
                <div>
                  <h3 className="mb-2 font-semibold text-ink">Sources</h3>
                  <ul className="list-disc space-y-1.5 pl-5 text-muted">{r.sources.map((s) => <li key={s}>{s}</li>)}</ul>
                  <p className="mt-3 text-muted">
                    Analyse détaillée et reproductible : <code className="rounded bg-surface px-1">notebooks/analyse_energie_inflation.ipynb</code>.
                  </p>
                </div>
              </div>
            </Section>
          </>
        )}
      </Async>
    </>
  );
}
