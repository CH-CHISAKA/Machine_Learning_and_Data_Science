"""FAO-56 Penman-Monteith reference evapotranspiration (Allen et al. 1998, equation 6), daily.

ET0 is the water a well-watered grass reference loses in a day. Crop water need is then ETc = Kc x ET0. Inputs come
from NASA POWER: daily maximum and minimum temperature (°C), mean relative humidity (%), wind speed at 2 m (m/s),
solar radiation (MJ/m2/day), plus the site's latitude and elevation. Where radiation is missing (NASA POWER has none
before 1984), it is estimated from the temperature range with FAO-56 equation 50 (Hargreaves, kRs = 0.16).
"""

from __future__ import annotations

import numpy as np

SIGMA = 4.903e-9      # Stefan-Boltzmann constant, MJ K-4 m-2 day-1
GSC = 0.0820          # solar constant, MJ m-2 min-1


def sat_vp(t):
    """Saturation vapour pressure, kPa (eq. 11)."""
    return 0.6108 * np.exp(17.27 * t / (t + 237.3))


def extraterrestrial_radiation(lat_deg: float, doy):
    """Ra, MJ m-2 day-1 (eq. 21)."""
    phi = np.radians(lat_deg)
    doy = np.asarray(doy, float)
    dr = 1 + 0.033 * np.cos(2 * np.pi * doy / 365)
    delta = 0.409 * np.sin(2 * np.pi * doy / 365 - 1.39)
    ws = np.arccos(np.clip(-np.tan(phi) * np.tan(delta), -1, 1))
    return 24 * 60 / np.pi * GSC * dr * (ws * np.sin(phi) * np.sin(delta) + np.cos(phi) * np.cos(delta) * np.sin(ws))


def penman_monteith(tmax, tmin, rh_mean, u2, rs, lat_deg: float, elev_m: float, doy):
    """Daily ET0 in mm. Missing radiation (NaN) is estimated with FAO-56 eq. 50."""
    tmax, tmin = np.asarray(tmax, float), np.asarray(tmin, float)
    rh_mean, u2, rs = np.asarray(rh_mean, float), np.asarray(u2, float), np.asarray(rs, float)
    tmean = (tmax + tmin) / 2
    pressure = 101.3 * ((293 - 0.0065 * elev_m) / 293) ** 5.26          # eq. 7
    gamma = 0.000665 * pressure                                         # eq. 8
    es = (sat_vp(tmax) + sat_vp(tmin)) / 2                              # eq. 12
    ea = rh_mean / 100 * es                                             # eq. 19
    slope = 4098 * sat_vp(tmean) / (tmean + 237.3) ** 2                 # eq. 13
    ra = extraterrestrial_radiation(lat_deg, doy)
    rs = np.where(np.isfinite(rs), rs, 0.16 * np.sqrt(np.maximum(tmax - tmin, 0)) * ra)   # eq. 50
    rso = (0.75 + 2e-5 * elev_m) * ra                                   # eq. 37
    rns = 0.77 * rs                                                     # eq. 38
    rnl = SIGMA * ((tmax + 273.16) ** 4 + (tmin + 273.16) ** 4) / 2 * (0.34 - 0.14 * np.sqrt(ea)) \
        * (1.35 * np.clip(rs / rso, 0.3, 1.0) - 0.35)                   # eq. 39
    rn = rns - rnl
    et0 = (0.408 * slope * rn + gamma * 900 / (tmean + 273) * u2 * (es - ea)) / (slope + gamma * (1 + 0.34 * u2))
    return np.maximum(et0, 0.0), rs
