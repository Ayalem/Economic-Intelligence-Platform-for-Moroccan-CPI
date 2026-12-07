"""Clustering of COICOP divisions or cities by inflation behaviour.

Each entity is described by interpretable features computed on its
year-over-year inflation (rather than on raw index levels, which mostly
encode the base year). The number of clusters is chosen by silhouette score
and KMeans uses a fixed seed so results are reproducible.
"""
from functools import lru_cache

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

import config
from core import data
from core.constants import COICOP_SHORT, COICOP_TO_LIBELLE, NATIONAL

FEATURES = {
    "mean_inflation": "Inflation moyenne (%)",
    "volatility": "Volatilité (écart-type, pp)",
    "peak_inflation": "Pic d'inflation (%)",
    "recent_inflation": "Inflation sur les 12 derniers mois (%)",
    "cumulative": "Hausse cumulée depuis 2017 (%)",
}


def features(wide: pd.DataFrame) -> pd.DataFrame:
    infl = data.yoy(wide).dropna()
    return pd.DataFrame({
        "mean_inflation": infl.mean(),
        "volatility": infl.std(),
        "peak_inflation": infl.max(),
        "recent_inflation": infl.iloc[-12:].mean(),
        "cumulative": wide.iloc[-1] - 100,
    })


def _entities(kind):
    if kind == "categories":
        return data.national_categories(), COICOP_SHORT, COICOP_TO_LIBELLE
    if kind == "cities":
        return data.city_general().drop(columns=[NATIONAL]), {}, {}
    raise ValueError(f"type inconnu : {kind}")


@lru_cache(maxsize=4)
def cluster(kind="categories", k_range=(2, 6)):
    wide, short, full = _entities(kind)
    feats = features(wide)
    X = StandardScaler().fit_transform(feats.to_numpy())

    scores, fits = {}, {}
    for k in range(k_range[0], min(k_range[1], len(feats) - 1) + 1):
        km = KMeans(n_clusters=k, n_init=50, random_state=config.RANDOM_SEED).fit(X)
        scores[k] = float(silhouette_score(X, km.labels_))
        fits[k] = km
    best_k = max(scores, key=scores.get)
    labels = fits[best_k].labels_

    # relabel clusters by mean inflation so cluster 1 is always the lowest
    order = feats.assign(c=labels).groupby("c")["mean_inflation"].mean().sort_values().index
    remap = {old: new + 1 for new, old in enumerate(order)}
    labels = np.array([remap[l] for l in labels])

    pca = PCA(n_components=2, random_state=config.RANDOM_SEED)
    pcs = pca.fit_transform(X)

    points = [
        {"key": key, "name": short.get(key, key), "full_name": full.get(key, key),
         "cluster": int(c), "pc1": float(p[0]), "pc2": float(p[1]),
         **{f: round(float(feats.loc[key, f]), 2) for f in FEATURES}}
        for key, c, p in zip(feats.index, labels, pcs)
    ]
    summary = []
    for c in sorted(set(labels)):
        members = feats.index[labels == c]
        summary.append({
            "cluster": int(c),
            "size": int(len(members)),
            "members": [short.get(m, m) for m in members],
            "means": {f: round(float(feats.loc[members, f].mean()), 2) for f in FEATURES},
        })
    return {
        "kind": kind,
        "features": FEATURES,
        "k": best_k,
        "silhouette": scores,
        "explained_variance": [float(v) for v in pca.explained_variance_ratio_],
        "loadings": {f: [float(pca.components_[0][i]), float(pca.components_[1][i])]
                     for i, f in enumerate(FEATURES)},
        "points": points,
        "clusters": summary,
    }
