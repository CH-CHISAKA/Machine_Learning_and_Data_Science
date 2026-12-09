"""Countries and the 18 farming sites (three per country) whose daily ERA5 weather the project uses."""

from __future__ import annotations

COUNTRIES = {               # project name: (FAOSTAT area name, ISO3)
    "Kenya": ("Kenya", "KEN"),
    "Uganda": ("Uganda", "UGA"),
    "Tanzania": ("United Republic of Tanzania", "TZA"),
    "Rwanda": ("Rwanda", "RWA"),
    "Ethiopia": ("Ethiopia", "ETH"),
    "Burundi": ("Burundi", "BDI"),
}

# Main rainy season used for the climate features of each country's annual yield. Negative months belong to the
# previous calendar year (Tanzania's unimodal south is sown in November and harvested by May).
MAIN_SEASON = {
    "Kenya": (3, 4, 5, 6, 7, 8),          # long rains
    "Uganda": (3, 4, 5, 6, 7),            # first season
    "Tanzania": (-11, -12, 1, 2, 3, 4),   # msimu (unimodal)
    "Rwanda": (2, 3, 4, 5, 6),            # season B
    "Ethiopia": (6, 7, 8, 9, 10),         # meher
    "Burundi": (2, 3, 4, 5, 6),           # season B
}

SITES = {  # key: (name, country, latitude, longitude)
    "nakuru": ("Nakuru", "Kenya", -0.30, 36.07),
    "kitale": ("Kitale", "Kenya", 1.02, 35.00),
    "kiambu": ("Kiambu", "Kenya", -1.17, 36.83),
    "mbale": ("Mbale", "Uganda", 1.08, 34.18),
    "masaka": ("Masaka", "Uganda", -0.33, 31.73),
    "lira": ("Lira", "Uganda", 2.25, 32.90),
    "mbeya": ("Mbeya", "Tanzania", -8.90, 33.46),
    "arusha": ("Arusha", "Tanzania", -3.37, 36.68),
    "morogoro": ("Morogoro", "Tanzania", -6.82, 37.66),
    "musanze": ("Musanze", "Rwanda", -1.50, 29.63),
    "huye": ("Huye", "Rwanda", -2.60, 29.74),
    "kayonza": ("Kayonza", "Rwanda", -1.90, 30.50),
    "bahir_dar": ("Bahir Dar", "Ethiopia", 11.59, 37.39),
    "hawassa": ("Hawassa", "Ethiopia", 7.06, 38.48),
    "jimma": ("Jimma", "Ethiopia", 7.67, 36.83),
    "gitega": ("Gitega", "Burundi", -3.43, 29.93),
    "ngozi": ("Ngozi", "Burundi", -2.91, 29.83),
    "bujumbura": ("Bujumbura", "Burundi", -3.38, 29.36),
}

DEFAULT_SITE = "kiambu"


def site_name(key: str) -> str:
    return SITES[key][0]


def sites_in(country: str) -> list[str]:
    return [k for k, v in SITES.items() if v[1] == country]
