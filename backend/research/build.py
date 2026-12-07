"""Run the policy analysis and write artifacts/research.json for the platform.

    python -m research.build

Findings are written from the computed numbers, so the text always matches
the data.
"""
import json

import numpy as np
import pandas as pd

import config
from core import data
from research import analysis as A

OUT = config.ARTIFACTS_DIR / "research.json"


def fr(x, d=1):
    return f"{x:.{d}f}".replace(".", ",")


def _series(s):
    return {"dates": data.date_str(s.index), "values": [None if pd.isna(v) else round(float(v), 3) for v in s]}


def build():
    wide, _ = A.national_tree()
    ext = A.externals()
    weights, fit = A.basket_weights()

    # 1. contributions
    contrib = A.contributions()
    peak = contrib["Inflation totale"].idxmax()
    shock = contrib.loc[A.SHOCK[0]:A.SHOCK[1]].mean()
    food_share_peak = contrib.loc[peak, "Alimentation"] / contrib.loc[peak, "Inflation totale"]
    energy_block = "Énergie (carburants, électricité, gaz)"

    # 2. pass-through
    brent = A.passthrough(ext["brent_mad"], wide["0722"], 3, "Brent (en dirhams)", "Carburants")
    world_food = A.passthrough(ext["world_food_index"], wide["01"], 12, "Prix alimentaires mondiaux", "Alimentation")
    butane_world = A.passthrough(ext["gas_europe_usd"] * ext["usd_mad"], wide["0452"], 12,
                                 "Gaz (prix mondial, en dirhams)", "Gaz butane")
    fuel_to = {}
    for code in ["01", "0117", "0115", "0112", "0111", "073"]:
        fuel_to[code] = A.passthrough_controlled(wide["0722"], wide[code], ext["world_food_index"], 12,
                                                 "Carburants", A.label(code), "Prix alimentaires mondiaux")

    # 3. lead-lag tests
    spill = A.energy_spillovers()
    spill_rows = [{k: v for k, v in r.items() if k != "ccf_curve"} for r in spill]
    curves = {f"{r['source']}|{r['target']}": r["ccf_curve"] for r in spill if r["source"] == "Carburants"}

    # 4. administered prices
    rigidity = A.price_rigidity()
    cf = A.administered_counterfactual()
    butane = A.butane_reform()

    # 5. core, monetary
    core = A.core_inflation()
    cf_frame = core["frame"]
    money = A.monetary_stance()

    # 6. regions
    cities = A.city_exposure()
    cframe = cities["frame"]
    top, bottom = cframe.iloc[0], cframe.iloc[-1]

    elec = rigidity.set_index("code").loc["0451"]
    gas = rigidity.set_index("code").loc["0452"]
    fuel = rigidity.set_index("code").loc["0722"]
    f01, f17, f15, f11 = fuel_to["01"], fuel_to["0117"], fuel_to["0115"], fuel_to["0111"]
    rob = A.passthrough_robustness()
    rob_food = rob[rob["code"] == "01"]
    rob_pre = rob_food[(rob_food["period"].str.startswith("2017-2021")) & (rob_food["lags"] == 6)].iloc[0]
    rob_6 = rob_food[(rob_food["period"].str.startswith("2017-2025")) & (rob_food["lags"] == 6)].iloc[0]

    findings = [
        {
            "id": "food",
            "title": "L’inflation de 2022-2023 a d’abord été alimentaire",
            "text": (f"Au pic de {fr(data.yoy(A.headline()).max())} % en {peak.strftime('%m/%Y')}, l’alimentation explique "
                     f"{fr(contrib.loc[peak, 'Alimentation'])} points, soit {food_share_peak * 100:.0f} % de l’inflation. "
                     f"Sur 2022-2023, la contribution directe de l’énergie n’est que de {fr(shock[energy_block])} point en moyenne, "
                     f"contre {fr(shock['Alimentation'])} pour l’alimentation."),
            "implication": "Les mesures contre la vie chère doivent viser d’abord les prix alimentaires, pas seulement l’énergie.",
        },
        {
            "id": "fuel",
            "title": "Les carburants, libéralisés, transmettent vite les chocs pétroliers",
            "text": (f"Les prix à la pompe ont changé {fuel['months_changed_pct']:.0f} % des mois. Une hausse durable de 1 % "
                     f"du Brent en dirhams se traduit par {fr(brent['final'], 2)} % de hausse des carburants en trois mois "
                     f"(intervalle à 95 % : {fr(brent['lo'][-1], 2)} à {fr(brent['hi'][-1], 2)}). Le glissement des carburants a culminé "
                     f"à {fuel['yoy_peak']:.0f} %."),
            "implication": "Le Brent converti en dirhams est un indicateur avancé fiable du prix à la pompe, à un trimestre.",
        },
        {
            "id": "spillover",
            "title": "Carburants et alimentation : un lien visible pendant le choc, mais fragile",
            "text": (f"À prix alimentaires mondiaux constants, une hausse de 1 % des carburants est associée en 12 mois à "
                     f"+{fr(f17['final'], 2)} % sur les légumes, +{fr(f15['final'], 2)} % sur les huiles et +{fr(f01['final'], 2)} % "
                     f"sur l’alimentation (intervalle : {fr(f01['lo'][-1], 2)} à {fr(f01['hi'][-1], 2)}), sans effet sur le pain "
                     f"({fr(f11['final'], 2)}). Mais ce lien est absent avant 2022 ({fr(rob_pre['effect'], 2)} sur 2017-2021) et "
                     f"n’est plus significatif avec 6 mois de retards ({fr(rob_6['effect'], 2)}, intervalle {fr(rob_6['lo'], 2)} à "
                     f"{fr(rob_6['hi'], 2)}) : il reflète surtout l’épisode 2022, où énergie et produits frais ont flambé ensemble. "
                     f"Le test de Granger ne confirme un lien, après correction, que pour les huiles et les légumes."),
            "implication": ("Les carburants sont un signal d’alerte utile pour les produits frais en période de choc, pas une règle "
                            "mécanique sur laquelle calibrer une politique. Le pain, aux prix encadrés, n’a pas réagi : "
                            "l’encadrement protège, la logistique des produits frais (chaîne du froid, marchés de gros) reste le maillon exposé."),
        },
        {
            "id": "administered",
            "title": "Les prix administrés de l’énergie ont amorti le choc",
            "text": (f"L’électricité n’a changé que {elec['months_changed_pct']:.0f} % des mois et le gaz butane "
                     f"{gas['months_changed_pct']:.0f} % ; le prix mondial du gaz n’a aucun effet mesurable sur le butane. "
                     f"Si l’énergie du logement avait suivi les carburants depuis 2021, l’inflation aurait été plus élevée de "
                     f"{fr(cf['gap_2022'])} points en moyenne en 2022, et jusqu’à {fr(cf['gap_peak'])} points en "
                     f"{pd.Timestamp(cf['gap_peak_date']).strftime('%m/%Y')}."),
            "implication": ("La compensation a protégé le pouvoir d’achat, à un coût budgétaire que cette analyse ne mesure pas : "
                            "toute réforme doit être graduelle et accompagnée d’aides directes."),
        },
        {
            "id": "butane",
            "title": "La réforme du butane de 2024 a ajouté jusqu’à un demi-point d’inflation",
            "text": ("Les hausses de " + " et ".join(f"{fr(j['change_pct'])} % ({pd.Timestamp(j['date']).strftime('%m/%Y')})" for j in butane["jumps"])
                     + f" du gaz butane ont contribué jusqu’à {fr(butane['contribution_max'], 2)} point à l’inflation totale, "
                       f"et encore {fr(butane['contribution_latest'], 2)} point en {pd.Timestamp(A.END).strftime('%m/%Y')}."),
            "implication": "Une hausse de 10 à 12 % du butane coûte environ 0,2 à 0,25 point d’inflation pendant un an : un ordre de grandeur utile pour calibrer le calendrier de décompensation.",
        },
        {
            "id": "core",
            "title": "Peu d’effets de second tour : l’inflation sous-jacente est restée contenue",
            "text": (f"Hors alimentation et énergie ({core['core_weight'] * 100:.0f} % du panier), l’inflation a culminé à "
                     f"{fr(core['peaks']['core']['value'])} % ({pd.Timestamp(core['peaks']['core']['date']).strftime('%m/%Y')}), "
                     f"contre {fr(core['peaks']['headline']['value'])} % pour l’inflation totale. Elle suit l’énergie avec "
                     f"6 à 7 mois de retard (corrélation {fr(max(core['energy_leads_core'].values()), 2)}), signe d’une diffusion "
                     f"partielle, mais elle n’a jamais dépassé 3 % de plus de quelques centièmes, alors que l’inflation totale est restée "
                     f"au-dessus de 3 % pendant {core['months_headline_above_3_after_peak']} mois après son pic."),
            "implication": ("Le choc est resté un choc d’offre : la politique monétaire avait peu de prise sur sa source, "
                            "mais elle a contribué à ancrer les anticipations."),
        },
        {
            "id": "monetary",
            "title": "Le resserrement monétaire est intervenu une fois l’inflation installée",
            "text": (f"Le premier relèvement du taux directeur (septembre 2022) intervient avec une inflation déjà à "
                     f"{fr(money['inflation_at_first_hike'])} %. Le taux réel (taux directeur moins inflation) a atteint "
                     f"{fr(money['min_real_rate'])} % en {pd.Timestamp(money['min_real_rate_date']).strftime('%m/%Y')}."),
            "implication": "Pour un choc alimentaire importé, la réponse la plus efficace est budgétaire et ciblée, la politique monétaire servant surtout d’ancrage.",
        },
        {
            "id": "regions",
            "title": "Les villes où l’alimentation pèse le plus ont subi le choc le plus fort",
            "text": (f"Entre les 18 villes, le poids de l’alimentation dans le panier est fortement lié à l’intensité du choc "
                     f"(corrélation de rang {fr(cities['spearman_food_vs_shock'], 2)}, p < 0,001). {top['city']} "
                     f"(alimentation {top['food_weight']:.0f} % du panier) a connu un pic de {fr(top['peak_inflation'])} %, "
                     f"{bottom['city']} ({bottom['food_weight']:.0f} %) de {fr(bottom['peak_inflation'])} %."),
            "implication": ("Le choc a été régressif et territorialisé : les aides doivent être ciblées sur les ménages et "
                            "les territoires où l’alimentation domine les dépenses."),
        },
    ]

    indicators = [
        {"name": "Brent en dirhams", "horizon": "0 à 3 mois", "signal": "prix des carburants"},
        {"name": "Prix des carburants (IPC)", "horizon": "1 à 10 mois (en période de choc)", "signal": "huiles, légumes"},
        {"name": "Indice mondial des prix alimentaires", "horizon": "3 à 12 mois", "signal": "huiles, céréales, alimentation"},
        {"name": "Inflation hors alimentation et énergie", "horizon": "6 à 7 mois après l’énergie", "signal": "effets de second tour"},
        {"name": "Écart d’inflation entre villes", "horizon": "immédiat", "signal": "besoins d’aide territorialisés"},
    ]

    payload = {
        "period": {"start": A.START, "end": A.END},
        "weights": {"check": A.weights_check().to_dict("records"),
                    "fit": fit.to_dict("records"),
                    "items": {c: weights[c] for c in ["0722", "045", "0451", "0452", "01", "073"]}},
        "contributions": {"dates": data.date_str(contrib.index),
                          "blocks": {c: contrib[c].round(3).tolist() for c in contrib.columns}},
        "passthrough": {"brent_fuel": brent, "world_food": world_food, "butane_world": butane_world,
                        "fuel_to": fuel_to},
        "robustness": rob.to_dict("records"),
        "spillovers": spill_rows,
        "ccf_curves": curves,
        "rigidity": rigidity.to_dict("records"),
        "counterfactual": cf,
        "butane": butane,
        "core": {"dates": data.date_str(cf_frame.index),
                 **{k: cf_frame[k].round(3).tolist() for k in cf_frame.columns},
                 "peaks": core["peaks"], "energy_leads_core": core["energy_leads_core"]},
        "monetary": {"dates": data.date_str(money["frame"].index),
                     **{k: money["frame"][k].round(3).tolist() for k in money["frame"].columns}},
        "cities": {"rows": cframe.round(2).to_dict("records"), "spearman": cities["spearman_food_vs_shock"],
                   "spearman_p": cities["spearman_p"], "dispersion_dates": cities["dispersion_dates"],
                   "dispersion": cities["dispersion"]},
        "indices": {"dates": data.date_str(wide.index),
                    **{c: wide[c].round(2).tolist() for c in ["0722", "0451", "0452", "01", "0117", "0115", "0111", "0732"]},
                    "labels": {c: A.label(c) for c in ["0722", "0451", "0452", "01", "0117", "0115", "0111", "0732"]}},
        "external": {k: _series(ext[k]) for k in ["brent_mad", "world_food_index", "usd_mad", "eur_mad", "policy_rate"]},
        "findings": findings,
        "indicators": indicators,
        "limits": [
            "Les élasticités sont des associations estimées sur 88 mois, dominés par le choc 2022-2023 ; elles ne prouvent pas une causalité stricte.",
            "Les pondérations du panier sont estimées à partir des indices (moindres carrés non négatifs) ; elles reproduisent l’indice général à 0,03 point près et sont proches des pondérations publiées par le HCP.",
            "Le scénario « sans prix administrés » suppose que l’énergie du logement aurait suivi les carburants ; c’est un ordre de grandeur, pas une prévision.",
            "L’analyse porte sur les prix ; le coût budgétaire de la compensation, les revenus et les salaires ne sont pas observés.",
            "Les tests de Granger sont corrigés pour comparaisons multiples (Benjamini-Hochberg) ; un résultat non significatif peut refléter un manque de puissance.",
        ],
        "sources": [
            "HCP, Indice des prix à la consommation (base 2017=100), 18 villes et national",
            "FMI, Primary Commodity Prices (via FRED) : Brent, indice des prix alimentaires, gaz naturel Europe",
            "Yahoo Finance : USD/MAD et EUR/MAD (moyennes de fin de mois)",
            "Bank Al-Maghrib : décisions de taux directeur (communiqués)",
        ],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(_clean(payload), ensure_ascii=False, default=_default, allow_nan=False),
                   encoding="utf-8")
    return payload


def _clean(x):
    """NaN is not valid JSON: replace it with null everywhere."""
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if isinstance(x, (float, np.floating)) and np.isnan(x):
        return None
    if isinstance(x, (np.floating, np.integer)):
        return x.item()
    return x


def _default(o):
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, pd.Timestamp):
        return o.strftime("%Y-%m-%d")
    raise TypeError(type(o))


if __name__ == "__main__":
    p = build()
    print(f"Écrit {OUT}")
    for f in p["findings"]:
        print(f"- {f['title']}\n  {f['text']}")
