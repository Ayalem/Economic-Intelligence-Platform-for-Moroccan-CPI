'use client';
import { useMemo, useState } from 'react';
import Plot from '@/components/Plot';
import { Async, Note, PageHeader, Section, Segmented } from '@/components/ui';
import { useApi } from '@/lib/api';
import { num } from '@/lib/format';
import { colors, layout } from '@/lib/theme';

const clusterColors = [colors.mint, colors.saffron, colors.rose, colors.majorelle, '#3F8FC4', '#8D5BC1'];

function Scatter({ c }) {
  const data = useMemo(() => c.clusters.map((cl) => {
    const pts = c.points.filter((p) => p.cluster === cl.cluster);
    return {
      type: 'scatter', mode: 'markers+text', name: `Groupe ${cl.cluster}`,
      x: pts.map((p) => p.pc1), y: pts.map((p) => p.pc2), text: pts.map((p) => p.name),
      textposition: 'top center', textfont: { size: 11, color: colors.ink },
      marker: { size: 12, color: clusterColors[(cl.cluster - 1) % clusterColors.length], line: { color: '#fff', width: 1.5 } },
      customdata: pts.map((p) => [p.mean_inflation, p.volatility, p.full_name]),
      hovertemplate: '<b>%{customdata[2]}</b><br>inflation moyenne %{customdata[0]:.1f} %<br>volatilité %{customdata[1]:.1f} pt<extra></extra>',
    };
  }), [c]);
  const [v1, v2] = c.explained_variance;
  const lay = useMemo(() => layout({
    hovermode: 'closest',
    xaxis: { title: { text: `Composante 1 (${num(v1 * 100, 0)} % de la variance)`, font: { size: 12 } }, zeroline: true, zerolinecolor: colors.line },
    yaxis: { title: { text: `Composante 2 (${num(v2 * 100, 0)} %)`, font: { size: 12 } } },
    margin: { b: 64 }, legend: { y: -0.2 },
  }), [v1, v2]);
  return <Plot data={data} layout={lay} height={460} />;
}

function Silhouette({ c }) {
  const ks = Object.keys(c.silhouette).map(Number);
  const data = [{
    type: 'bar', x: ks, y: ks.map((k) => c.silhouette[k]),
    marker: { color: ks.map((k) => (k === c.k ? colors.majorelle : '#C9CCDA')) },
    hovertemplate: 'k = %{x} : %{y:.2f}<extra></extra>',
  }];
  const lay = layout({
    hovermode: 'closest', showlegend: false, bargap: 0.35,
    xaxis: { title: { text: 'nombre de groupes (k)', font: { size: 12 } }, dtick: 1 },
    yaxis: { range: [0, 1] }, margin: { b: 48 },
  });
  return <Plot data={data} layout={lay} height={220} />;
}

function Profiles({ c }) {
  const feats = Object.entries(c.features);
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[640px] text-sm">
        <thead>
          <tr className="border-b border-line text-left text-muted">
            <th className="py-2 pr-3 font-normal">Groupe</th>
            {feats.map(([k, label]) => <th key={k} className="py-2 px-2 text-right font-normal">{label}</th>)}
          </tr>
        </thead>
        <tbody>
          {c.clusters.map((cl) => (
            <tr key={cl.cluster} className="border-b border-line/60 align-top last:border-0">
              <td className="py-3 pr-3">
                <span className="flex items-center gap-2 font-medium text-ink">
                  <span className="h-2.5 w-2.5 rounded-full" style={{ background: clusterColors[(cl.cluster - 1) % clusterColors.length] }} />
                  Groupe {cl.cluster} <span className="font-normal text-muted">({cl.size})</span>
                </span>
                <span className="mt-1 block max-w-[34ch] text-[13px] leading-snug text-muted">{cl.members.join(', ')}</span>
              </td>
              {feats.map(([k]) => <td key={k} className="py-3 px-2 text-right text-ink">{num(cl.means[k], 1)}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function Clustering() {
  const [kind, setKind] = useState('categories');
  const state = useApi(`/api/clustering/${kind}`);
  const noun = kind === 'categories' ? 'catégories' : 'villes';

  return (
    <>
      <PageHeader title="Clustering">
        Regrouper les {noun} dont l’inflation s’est comportée de façon similaire depuis 2018 : niveau moyen,
        volatilité, pic, tendance récente et hausse cumulée.
      </PageHeader>

      <div className="mb-6">
        <Segmented
          label="Objet du clustering"
          value={kind}
          onChange={setKind}
          options={[{ value: 'categories', label: 'Catégories' }, { value: 'cities', label: 'Villes' }]}
        />
      </div>

      <Async state={state} height={460}>
        {(c) => (
          <>
            <Section
              title={`${c.k} groupes de ${noun}`}
              description="Projection sur les deux premières composantes principales (ACP) des indicateurs standardisés."
            >
              <Scatter c={c} />
            </Section>

            <Section title="Profil moyen de chaque groupe" description="Moyenne des indicateurs, en % ou en points de pourcentage.">
              <Profiles c={c} />
            </Section>

            <Section
              title="Choix du nombre de groupes"
              description="Score de silhouette de KMeans pour chaque k : plus il est élevé, plus les groupes sont nets et séparés."
            >
              <Silhouette c={c} />
              <Note>
                k = {c.k} maximise la silhouette ({num(c.silhouette[c.k], 2)}). Au-dessous de 0,5 environ, la structure
                en groupes reste modérée : ces regroupements résument des tendances, pas des frontières nettes. KMeans
                est lancé avec une graine fixe pour des résultats reproductibles.
              </Note>
            </Section>
          </>
        )}
      </Async>
    </>
  );
}
