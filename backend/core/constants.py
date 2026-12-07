"""Reference tables shared by the whole backend."""

CITY_MAP = {
    1: "Agadir",
    2: "Casablanca",
    3: "Fès",
    4: "Kénitra",
    5: "Marrakech",
    6: "Oujda",
    7: "Rabat",
    8: "Tétouan",
    9: "Meknès",
    10: "Tanger",
    11: "Laâyoune",
    12: "Dakhla",
    13: "Guelmim",
    14: "Settat",
    15: "Safi",
    16: "Béni Mellal",
    17: "Al Hoceïma",
    18: "Errachidia",
    99: "National",
}

NATIONAL = "National"
GENERAL = "GENERAL"

# COICOP level-1 divisions (labels as published by the HCP)
COICOP_TO_LIBELLE = {
    "01": "PRODUITS ALIMENTAIRES ET BOISSONS NON ALCOOLISEES",
    "02": "BOISSONS ALCOOLISEES, TABAC ET STUPEFIANTS",
    "03": "ARTICLES D'HABILLEMENT ET CHAUSSURES",
    "04": "LOGEMENT, EAU, GAZ, ELECTRICITE ET AUTRES COMBUSTIBLES",
    "05": "MEUBLES, ARTICLES DE MENAGE ET ENTRETIEN COURANT DU FOYER",
    "06": "SANTE",
    "07": "TRANSPORTS",
    "08": "COMMUNICATIONS",
    "09": "LOISIRS ET CULTURE",
    "10": "ENSEIGNEMENT",
    "11": "RESTAURANTS ET HOTELS",
    "12": "BIENS ET SERVICES DIVERS",
}

# Short labels for charts
COICOP_SHORT = {
    "01": "Alimentation",
    "02": "Alcool & tabac",
    "03": "Habillement",
    "04": "Logement & énergie",
    "05": "Équipement du foyer",
    "06": "Santé",
    "07": "Transports",
    "08": "Communications",
    "09": "Loisirs & culture",
    "10": "Enseignement",
    "11": "Restaurants & hôtels",
    "12": "Biens & services divers",
}

CATEGORIES = [
    {"code": code, "label": COICOP_TO_LIBELLE[code], "short": COICOP_SHORT[code]}
    for code in COICOP_TO_LIBELLE
]

FRENCH_MONTHS = {
    "janvier": 1, "février": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6,
    "juillet": 7, "août": 8, "septembre": 9, "octobre": 10, "novembre": 11,
    "décembre": 12,
}
