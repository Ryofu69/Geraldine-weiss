import os
import re
import warnings
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import requests
import streamlit as st
import yfinance as yf

warnings.filterwarnings("ignore")

st.set_page_config(
    page_title="Gráfico Weiss · Estilo TradingView",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed",
)

ARCHIVO_WATCHLIST = "watchlist.txt"
DEFAULT_WATCHLIST = [
    "JNJ", "PG", "KO", "PEP", "CL", "WMT", "MCD", "MKC", "HSY", "MDLZ",
    "HRL", "GIS", "SYY", "TGT", "LOW", "NKE", "ABT", "ABBV", "BDX", "MDT",
    "MRK", "BMY", "PFE", "UNH", "LMAT", "ACN", "ADP", "INTU", "CSCO", "FDS",
    "SPGI", "TROW", "HIG", "HRB", "CAT", "EMR", "GPC", "APD", "DCI", "BMI", "UPS",
    "CMCSA", "VZ", "MO", "PM", "CVX", "XOM", "O", "VICI", "VIS.MC", "IBE.MC",
    "ITX.MC", "LOG.MC", "EBRO.MC", "VID.MC", "CCEP.MC", "MAP.MC", "COL.MC",
    "AENA.MC", "CIE.MC", "FER.MC", "REP.MC", "ENG.MC", "RED.MC", "ELE.MC",
    "MC.PA", "WKL.AS", "AD.AS", "ULVR.L", "DGE.L", "BATS.L", "RKT.L",
    "LGEN.L", "GAW.L", "AZN.L", "NOV.DE",
]

# ==============================================================================
# ESTILOS VISUALES ESTILO TRADINGVIEW DARK (#131722)
# ==============================================================================
st.markdown(
    """
    <style>
    .stApp {
        background-color: #131722;
        color: #d1d4dc;
    }
    .block-container {
        padding-top: 3.1rem;
        padding-bottom: 1.2rem;
        padding-left: 1.1rem;
        padding-right: 1.1rem;
        max-width: 100% !important;
    }
    .tv-topbar {
        background: #1e222d;
        border: 1px solid #2a2e39;
        border-radius: 8px;
        padding: 8px 14px;
        margin-bottom: 8px;
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
    }
    .tv-symbol-title {
        font-size: 1.05rem;
        font-weight: 700;
        color: #f0f3fa;
    }
    .tv-ohlc-line {
        font-size: 0.80rem;
        color: #9ca3af;
        font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    }
    .tv-panel {
        background: #1e222d;
        border: 1px solid #2a2e39;
        border-radius: 8px;
        padding: 12px 14px;
        margin-bottom: 10px;
    }
    .tv-panel-header {
        font-size: 0.84rem;
        font-weight: 700;
        color: #d1d4dc;
        letter-spacing: 0.02em;
        margin-bottom: 8px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        border-bottom: 1px solid #2a2e39;
        padding-bottom: 6px;
    }
    .tv-price-big {
        font-size: 1.65rem;
        font-weight: 800;
        color: #f0f3fa;
        line-height: 1.1;
    }
    .tv-row {
        display: flex;
        justify-content: space-between;
        align-items: center;
        font-size: 0.82rem;
        padding: 4px 0;
        border-bottom: 1px solid rgba(255, 255, 255, 0.04);
    }
    .tv-row:last-child { border-bottom: none; }
    .tv-row-lbl { color: #868993; }
    .tv-row-val { color: #e2e8f0; font-weight: 600; font-variant-numeric: tabular-nums; }
    .tv-pill {
        display: inline-block;
        padding: 2px 8px;
        border-radius: 4px;
        font-size: 0.74rem;
        font-weight: 700;
        letter-spacing: 0.02em;
    }
    .tv-ind-strip {
        font-size: 0.79rem;
        color: #9ca3af;
        margin-bottom: 4px;
        padding: 2px 6px;
        display: flex;
        flex-wrap: wrap;
        gap: 14px;
        align-items: center;
    }
    .tv-perf-grid {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 7px;
        margin-top: 4px;
        margin-bottom: 10px;
    }
    .tv-perf-card {
        border-radius: 7px;
        padding: 9px 6px;
        text-align: center;
        border: 1px solid rgba(255, 255, 255, 0.04);
    }
    .tv-perf-pos {
        background: rgba(8, 153, 129, 0.14);
    }
    .tv-perf-neg {
        background: rgba(242, 54, 69, 0.15);
    }
    .tv-perf-neu {
        background: rgba(134, 137, 147, 0.12);
    }
    .tv-perf-val {
        font-size: 0.96rem;
        font-weight: 700;
        font-variant-numeric: tabular-nums;
        line-height: 1.2;
    }
    .tv-perf-lbl {
        font-size: 0.73rem;
        color: #b2b5be;
        margin-top: 3px;
        font-weight: 500;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ==============================================================================
# UTILIDADES DE FORMATEO Y WATCHLIST
# ==============================================================================
def f_num(val, dec=2, sufijo="", signo_pos=False):
    if val is None or pd.isna(val):
        return "N/D"
    try:
        v = float(val)
        if not np.isfinite(v):
            return "N/D"
        pref = "+" if (signo_pos and v > 0) else ""
        s = f"{v:,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")
        return f"{pref}{s}{sufijo}"
    except Exception:
        return str(val)


def _pascua_gregoriana(anio: int) -> date:
    """Domingo de Pascua (algoritmo de Meeus/Jones/Butcher) para cualquier año."""
    a = anio % 19
    b = anio // 100
    c = anio % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    dia = ((h + l - 7 * m + 114) % 31) + 1
    return date(anio, mes, dia)


def _nth_weekday(anio: int, mes: int, weekday: int, n: int) -> date:
    """n-ésimo día de la semana del mes (weekday: 0=Lun .. 6=Dom; n=-1 para el último)."""
    if n > 0:
        d1 = date(anio, mes, 1)
        off = (weekday - d1.weekday()) % 7
        return d1 + timedelta(days=off + 7 * (n - 1))
    ult = date(anio, mes + 1, 1) - timedelta(days=1) if mes < 12 else date(anio, 12, 31)
    off = (ult.weekday() - weekday) % 7
    return ult - timedelta(days=off)


def _observado_us(d: date) -> date:
    if d.weekday() == 5:  # Sábado -> Viernes
        return d - timedelta(days=1)
    if d.weekday() == 6:  # Domingo -> Lunes
        return d + timedelta(days=1)
    return d


def _festivos_bolsa(region: str, anio: int) -> dict[date, str]:
    """Devuelve {fecha: nombre_festivo} para las principales bolsas (US, UK, EU, DE)."""
    pascua = _pascua_gregoriana(anio)
    viernes_santo = pascua - timedelta(days=2)
    lunes_pascua = pascua + timedelta(days=1)

    if region == "US":
        return {
            _observado_us(date(anio, 1, 1)): "Año Nuevo",
            _nth_weekday(anio, 1, 0, 3): "Martin Luther King Jr.",
            _nth_weekday(anio, 2, 0, 3): "Presidents' Day",
            viernes_santo: "Viernes Santo",
            _nth_weekday(anio, 5, 0, -1): "Memorial Day",
            _observado_us(date(anio, 6, 19)): "Juneteenth",
            _observado_us(date(anio, 7, 4)): "Independence Day",
            _nth_weekday(anio, 9, 0, 1): "Labor Day",
            _nth_weekday(anio, 11, 3, 4): "Thanksgiving",
            _observado_us(date(anio, 12, 25)): "Navidad",
        }
    if region == "UK":
        # En Reino Unido, si Navidad (25) o Boxing Day (26) caen en fin de semana se trasladan a lunes/martes
        d_ny = date(anio, 1, 1)
        if d_ny.weekday() == 5: d_ny = date(anio, 1, 3)
        elif d_ny.weekday() == 6: d_ny = date(anio, 1, 2)

        d_xmas = date(anio, 12, 25)
        d_box = date(anio, 12, 26)
        if d_xmas.weekday() == 5:    # 25 sáb, 26 dom -> 27 lun, 28 mar
            obs_xmas, obs_box = date(anio, 12, 27), date(anio, 12, 28)
        elif d_xmas.weekday() == 6:  # 25 dom, 26 lun -> 27 mar, 26 lun
            obs_xmas, obs_box = date(anio, 12, 27), date(anio, 12, 26)
        elif d_box.weekday() == 5:   # 25 vie, 26 sáb -> 25 vie, 28 lun
            obs_xmas, obs_box = date(anio, 12, 25), date(anio, 12, 28)
        else:
            obs_xmas, obs_box = d_xmas, d_box

        return {
            d_ny: "Año Nuevo",
            viernes_santo: "Viernes Santo",
            lunes_pascua: "Lunes de Pascua",
            _nth_weekday(anio, 5, 0, 1): "Early May Bank Holiday",
            _nth_weekday(anio, 5, 0, -1): "Spring Bank Holiday",
            _nth_weekday(anio, 8, 0, -1): "Summer Bank Holiday",
            obs_xmas: "Navidad",
            obs_box: "Boxing Day",
        }

    # Eurozona (Madrid .MC, Ámsterdam .AS, París .PA, Xetra .DE)
    f_eu = {
        date(anio, 1, 1): "Año Nuevo",
        viernes_santo: "Viernes Santo",
        lunes_pascua: "Lunes de Pascua",
        date(anio, 5, 1): "Día del Trabajo",
        date(anio, 12, 25): "Navidad",
        date(anio, 12, 26): "San Esteban",
    }
    if region == "DE":
        f_eu[date(anio, 12, 24)] = "Nochebuena"
        f_eu[date(anio, 12, 31)] = "Nochevieja"
    return f_eu


def estado_mercado_ticker(ticker: str, market_state_yf: str | None = None) -> dict:
    """Devuelve estado del mercado en vivo estilo TradingView (Abierto, Pre/Post, Cerrado o Festivo)."""
    tk = str(ticker or "").strip().upper()
    if tk.endswith(".MC"):
        region, tz_name, open_m, close_m, nom_bolsa = "EU", "Europe/Madrid", 9 * 60, 17 * 60 + 30, "Bolsa de Madrid"
    elif tk.endswith(".L"):
        region, tz_name, open_m, close_m, nom_bolsa = "UK", "Europe/London", 8 * 60, 16 * 60 + 30, "Bolsa de Londres"
    elif tk.endswith(".DE"):
        region, tz_name, open_m, close_m, nom_bolsa = "DE", "Europe/Berlin", 9 * 60, 17 * 60 + 30, "Xetra"
    elif tk.endswith(".PA"):
        region, tz_name, open_m, close_m, nom_bolsa = "EU", "Europe/Paris", 9 * 60, 17 * 60 + 30, "Euronext París"
    elif tk.endswith(".AS"):
        region, tz_name, open_m, close_m, nom_bolsa = "EU", "Europe/Amsterdam", 9 * 60, 17 * 60 + 30, "Euronext Ámsterdam"
    else:
        region, tz_name, open_m, close_m, nom_bolsa = "US", "America/New_York", 9 * 60 + 30, 16 * 60, "NYSE / NASDAQ"

    ahora_loc = datetime.now(ZoneInfo(tz_name))
    hoy_loc = ahora_loc.date()
    mins = ahora_loc.hour * 60 + ahora_loc.minute

    # 1) Fin de semana
    if ahora_loc.weekday() >= 5:
        return {"codigo": "CLOSED", "icono": "⚫", "texto": "Mercado cerrado", "color": "#868993", "bg": "rgba(134,137,147,0.16)", "mercado": nom_bolsa}

    # 2) Festivo bursátil en día laborable
    festivos = _festivos_bolsa(region, hoy_loc.year)
    if hoy_loc in festivos:
        nom_f = festivos[hoy_loc]
        return {"codigo": "HOLIDAY", "icono": "🟣", "texto": f"Festivo · {nom_f}", "color": "#c084fc", "bg": "rgba(192,132,252,0.18)", "mercado": nom_bolsa}

    # 3) Horario regular / pre-mercado / post-mercado
    if open_m <= mins < close_m:
        return {"codigo": "OPEN", "icono": "🟢", "texto": "Mercado abierto", "color": "#21c354", "bg": "rgba(33,195,84,0.18)", "mercado": nom_bolsa}

    if region == "US":
        if 4 * 60 <= mins < open_m:
            return {"codigo": "PRE", "icono": "🟠", "texto": "Pre-mercado", "color": "#ff9800", "bg": "rgba(255,152,0,0.18)", "mercado": nom_bolsa}
        if close_m <= mins < 20 * 60:
            return {"codigo": "POST", "icono": "🟠", "texto": "Post-mercado", "color": "#ff9800", "bg": "rgba(255,152,0,0.18)", "mercado": nom_bolsa}

    # Respaldo de estado en vivo de Yahoo si lo indica como PRE/POST/REGULAR
    st_yf = str(market_state_yf or "").upper()
    if st_yf == "REGULAR":
        return {"codigo": "OPEN", "icono": "🟢", "texto": "Mercado abierto", "color": "#21c354", "bg": "rgba(33,195,84,0.18)", "mercado": nom_bolsa}
    if st_yf in ("PRE", "PREPRE"):
        return {"codigo": "PRE", "icono": "🟠", "texto": "Pre-mercado", "color": "#ff9800", "bg": "rgba(255,152,0,0.18)", "mercado": nom_bolsa}
    if st_yf in ("POST", "POSTPOST"):
        return {"codigo": "POST", "icono": "🟠", "texto": "Post-mercado", "color": "#ff9800", "bg": "rgba(255,152,0,0.18)", "mercado": nom_bolsa}

    return {"codigo": "CLOSED", "icono": "⚫", "texto": "Mercado cerrado", "color": "#868993", "bg": "rgba(134,137,147,0.16)", "mercado": nom_bolsa}


def pais_por_ticker(ticker: str) -> str:
    """Devuelve el país / bolsa de origen del ticker según su sufijo."""
    tk = str(ticker or "").strip().upper()
    if tk.endswith(".MC"):
        return "🇪🇸 España"
    if tk.endswith(".L"):
        return "🇬🇧 Reino Unido"
    if tk.endswith(".DE"):
        return "🇩🇪 Alemania"
    if tk.endswith(".PA"):
        return "🇫🇷 Francia"
    if tk.endswith(".AS"):
        return "🇳🇱 Países Bajos"
    if tk.endswith(".SW"):
        return "🇨🇭 Suiza"
    if tk.endswith(".MI"):
        return "🇮🇹 Italia"
    if tk.endswith(".TO"):
        return "🇨🇦 Canadá"
    if tk.endswith(".CO"):
        return "🇩🇰 Dinamarca"
    return "🇺🇸 EE. UU."


def cargar_lista_seguimiento():
    if os.path.exists(ARCHIVO_WATCHLIST):
        try:
            with open(ARCHIVO_WATCHLIST, "r", encoding="utf-8") as fh:
                raw = fh.read().strip()
            if raw:
                tks = [x.strip().upper() for x in raw.replace("\n", ",").split(",") if x.strip()]
                if tks:
                    return list(dict.fromkeys(tks))
        except Exception:
            pass
    return list(DEFAULT_WATCHLIST)


def guardar_lista_seguimiento(tickers: list):
    try:
        with open(ARCHIVO_WATCHLIST, "w", encoding="utf-8") as fh:
            fh.write(", ".join(tickers))
        return True
    except Exception:
        return False


# ==============================================================================
# CACHÉ RÁPIDA DE DATOS (COTIZACIONES EN LOTE + HISTÓRICO DETALLADO)
# ==============================================================================
@st.cache_data(ttl=600, show_spinner=False)
def cargar_cotizaciones_watchlist(tickers_tuple: tuple, años_weiss: int = 12):
    """
    Descarga en lote cotizaciones y dividendos para toda la lista de seguimiento
    y clasifica cada símbolo en su zona de Geraldine Weiss (P95, P90, Media, P05).
    """
    if not tickers_tuple:
        return pd.DataFrame()
    tickers = list(tickers_tuple)
    rows = []
    try:
        data = yf.download(
            tickers=tickers,
            period=f"{max(años_weiss, 5)}y",
            interval="1d",
            actions=True,
            group_by="ticker",
            auto_adjust=False,
            progress=False,
            threads=True,
        )
    except Exception:
        return pd.DataFrame()

    año_actual = datetime.now(ZoneInfo("Europe/Madrid")).year
    hoy_ts = pd.Timestamp.now().normalize()
    corte = hoy_ts - pd.DateOffset(years=años_weiss)
    es_unico = len(tickers) == 1

    for tk in tickers:
        try:
            if es_unico:
                sub = data.copy()
            else:
                if tk not in data.columns.get_level_values(0):
                    continue
                sub = data[tk].copy()

            closes = sub["Close"].dropna()
            if closes.empty:
                continue

            if closes.index.tz is not None:
                closes.index = closes.index.tz_localize(None)
            closes.index = closes.index.normalize()

            es_uk = tk.endswith(".L")
            ult_raw = float(closes.iloc[-1])
            prev_raw = float(closes.iloc[-2]) if len(closes) >= 2 else ult_raw

            # Normalización UK peniques -> libras si cotiza en GBp (> 50 suele ser peniques en .L)
            closes_calc = closes / 100.0 if (es_uk and closes.median() > 50.0) else closes
            ult_calc = float(closes_calc.iloc[-1])
            cbo = ult_raw - prev_raw
            pct = (cbo / prev_raw * 100.0) if prev_raw > 0 else 0.0

            zona = "ND"
            orden_zona = 4
            if "Dividends" in sub.columns:
                divs_s = sub["Dividends"].dropna()
                if divs_s.index.tz is not None:
                    divs_s.index = divs_s.index.tz_localize(None)
                divs_s.index = divs_s.index.normalize()
                divs_s = divs_s[divs_s > 0]
                if not divs_s.empty:
                    if es_uk and closes.median() > 50.0 and divs_s.median() > (closes_calc.median() * 0.25):
                        divs_s = divs_s / 100.0
                    divs_bandas, fwd_div, _ = procesar_dividendos_weiss(
                        divs_s, tk, año_actual, ult_calc, es_uk and closes.median() > 50.0, 0.0
                    )
                    if not divs_bandas.empty and fwd_div > 0:
                        df_w = pd.DataFrame({"Close": closes_calc})
                        df_w["Year"] = df_w.index.year
                        df_w["Div"] = df_w["Year"].map(divs_bandas)
                        df_w.loc[df_w["Year"] == año_actual, "Div"] = fwd_div
                        df_w["Div"] = df_w["Div"].bfill().ffill()
                        df_w = df_w[df_w.index >= corte]
                        y_ser = ((df_w["Div"] / df_w["Close"]) * 100.0).replace([np.inf, -np.inf], np.nan).dropna()
                        y_ser = y_ser[y_ser > 0]
                        if len(y_ser) >= 60:
                            y_p95 = float(y_ser.quantile(0.95))
                            y_p90 = float(y_ser.quantile(0.90))
                            y_p05 = float(y_ser.quantile(0.05))
                            y_act = (fwd_div / ult_calc) * 100.0 if ult_calc > 0 else 0.0
                            if y_act >= y_p95:
                                zona, orden_zona = "P95", 0
                            elif y_act >= y_p90:
                                zona, orden_zona = "P90", 1
                            elif y_act <= y_p05:
                                zona, orden_zona = "P05", 3
                            else:
                                zona, orden_zona = "MEDIA", 2

            rows.append(
                {
                    "Ticker": tk,
                    "Última": ult_raw,
                    "Cbo": cbo,
                    "Cambio%": pct,
                    "_zona": zona,
                    "_orden": orden_zona,
                }
            )
        except Exception:
            continue

    return pd.DataFrame(rows)


@st.cache_data(ttl=300, show_spinner=False)
def cargar_datos_grafico_tv(ticker_symbol: str):
    t = yf.Ticker(ticker_symbol)
    info = {}
    for _intento in range(2):
        try:
            info = t.info or {}
            if info and ("payoutRatio" in info or "trailingEps" in info or "sector" in info):
                break
        except Exception:
            info = {}

    hist = t.history(period="max", auto_adjust=False)
    divs = pd.Series(dtype=float)
    try:
        divs = t.dividends
    except Exception:
        pass

    precio_vivo = None
    try:
        precio_vivo = float(t.fast_info.last_price)
    except Exception:
        pass

    return info, hist, divs, precio_vivo


def procesar_dividendos_weiss(dividendos: pd.Series, ticker_symbol: str, año_actual: int, precio_actual: float, es_uk: bool, fd_info: float):
    es_europea = any(
        ticker_symbol.endswith(suf)
        for suf in [".MC", ".PA", ".DE", ".AS", ".MI", ".LS", ".SW", ".BR", ".HE", ".CO", ".ST"]
    )
    divs_clean = dividendos[dividendos > 0].sort_index().copy()
    if divs_clean.empty:
        return pd.Series(dtype=float), 0.0, 4

    if len(divs_clean) > 2:
        fechas, valores = divs_clean.index, divs_clean.values
        keep = []
        i = 0
        while i < len(valores):
            if i < len(valores) - 1:
                delta_d = (fechas[i + 1] - fechas[i]).days
                diff_rel = abs(valores[i + 1] - valores[i]) / max(valores[i + 1], valores[i])
                if (es_europea and delta_d <= 12) or (delta_d <= 5 and diff_rel <= 0.05):
                    keep.append(i + 1 if valores[i + 1] >= valores[i] else i)
                    i += 2
                    continue
            keep.append(i)
            i += 1
        divs_clean = divs_clean.iloc[keep]

    divs_por_año = divs_clean.groupby(divs_clean.index.year).sum()
    conteo = divs_clean.index.year.value_counts()
    conteo_cl = conteo[(conteo.index < año_actual) & (conteo.index >= año_actual - 5)]
    if conteo_cl.empty:
        conteo_cl = conteo[conteo.index < año_actual]
    med_p = float(conteo_cl.median()) if not conteo_cl.empty else 4.0
    pagos_año = 12 if med_p >= 10 else (4 if med_p >= 3 else (2 if med_p >= 1.5 else 1))

    divs_bandas = divs_por_año.copy()
    años_cerrados = divs_bandas[divs_bandas.index < año_actual]
    if es_europea and len(años_cerrados) >= 5:
        med_5 = float(años_cerrados.tail(6).median())
        for y in años_cerrados.index:
            if med_5 > 0 and divs_bandas.loc[y] > med_5 * 1.45:
                vecinos = [divs_bandas.loc[v] for v in [y - 1, y - 2, y + 1] if v in años_cerrados.index and divs_bandas.loc[v] <= med_5 * 1.45]
                if vecinos:
                    divs_bandas.loc[y] = float(np.max(vecinos)) * 1.05
    elif not es_europea and pagos_año in (2, 4, 12):
        c_an = divs_clean.groupby(divs_clean.index.year).count()
        for y in años_cerrados.index:
            c = int(c_an.loc[y])
            if c > 0 and c != pagos_año and abs(c - pagos_año) == 1:
                divs_bandas.loc[y] = (divs_por_año.loc[y] / c) * pagos_año

    if es_uk and fd_info > precio_actual * 0.25:
        fd_info /= 100.0

    ult_cerrado = float(años_cerrados.iloc[-1]) if not años_cerrados.empty else 0.0
    ult_bandas = float(divs_bandas[divs_bandas.index < año_actual].iloc[-1]) if not años_cerrados.empty else 0.0
    div_ttm = float(divs_clean[divs_clean.index > (divs_clean.index[-1] - pd.DateOffset(days=370))].sum())

    if es_europea or pagos_año in (1, 2):
        ref = max(div_ttm, ult_bandas)
        if fd_info <= 0 or fd_info < ref * 0.65:
            fwd_div = ref
        elif ult_bandas > 0 and fd_info > ult_bandas * 1.45:
            fwd_div = ult_bandas
        else:
            fwd_div = fd_info
    else:
        ult_anual = float(divs_clean.iloc[-1]) * pagos_año
        if fd_info <= 0 or abs(ult_anual - fd_info) / max(1.0, ult_anual) > 0.25:
            fwd_div = max(ult_anual, ult_cerrado)
        else:
            fwd_div = fd_info

    return divs_bandas, fwd_div, pagos_año


# ==============================================================================
# ESTADO GLOBAL COMPARTIDO CON EL ANALIZADOR
# ==============================================================================
st.session_state.setdefault("ticker_activo", "MKC")
st.session_state.setdefault("años_activo", 12)
st.session_state.setdefault("tv_last_wl_selected", None)

watchlist_tickers = cargar_lista_seguimiento()
ticker_activo = st.session_state["ticker_activo"]

# ==============================================================================
# BARRA SUPERIOR ESTILO TRADINGVIEW (BUSCADOR LIBRE + CONTROLES)
# ==============================================================================
tb1, tb2, tb4, tb5, tb6, tb7 = st.columns([2.4, 0.75, 1.0, 1.0, 0.65, 0.55])

with tb1:
    with st.form("tv_ticker_form", border=False):
        ft1, ft2 = st.columns([2.5, 1.0])
        with ft1:
            tk_in = st.text_input(
                "🔍 Buscar cualquier ticker",
                value=ticker_activo,
                label_visibility="collapsed",
                placeholder="🔍 Buscar ticker (ej: MSFT, SAN.MC, ASML.AS...)",
            )
        with ft2:
            if st.form_submit_button("🔍 Ver", type="primary", use_container_width=True) and tk_in.strip():
                nuevo_tk = tk_in.strip().upper()
                st.session_state["ticker_activo"] = nuevo_tk
                st.rerun()

with tb2:
    intervalo = st.selectbox("Intervalo", ["1D", "1S", "1M"], index=0, label_visibility="collapsed", help="Temporalidad de las barras")

rango_vista = st.session_state.get("tv_rango_bar") or "1A"

with tb4:
    años_weiss = st.selectbox(
        "Ventana Weiss",
        [5, 10, 12, 15, 20],
        index=[5, 10, 12, 15, 20].index(st.session_state["años_activo"]) if st.session_state["años_activo"] in [5, 10, 12, 15, 20] else 2,
        format_func=lambda x: f"Weiss {x}A",
        label_visibility="collapsed",
        help="Ventana histórica para calcular los canales de Geraldine Weiss",
    )
    st.session_state["años_activo"] = años_weiss

with tb5:
    estilo_graf = st.selectbox("Estilo", ["Barras OHLC", "Velas", "Línea"], index=0, label_visibility="collapsed")

with tb6:
    escala_log = st.toggle("Log", value=False)

with tb7:
    if st.button("🔄", use_container_width=True, help="Actualizar cotizaciones en vivo"):
        cargar_datos_grafico_tv.clear()
        cargar_cotizaciones_watchlist.clear()
        st.rerun()

# Fila de indicadores activables (como el menú Indicadores de TradingView)
ind1, ind2, ind3, ind4, ind5, ind6 = st.columns([1.25, 1.1, 0.95, 0.85, 0.85, 1.0])
with ind1:
    show_weiss = st.checkbox("🟢🟡🔴 Bandas Weiss", value=True)
with ind2:
    show_p90 = st.checkbox("🔵 Acumulación P90", value=True)
with ind3:
    show_sma1000 = st.checkbox("📈 SMA 1000", value=True)
with ind4:
    show_sma200 = st.checkbox("📉 SMA 200", value=False)
with ind5:
    show_vol = st.checkbox("📊 Volumen", value=False)
with ind6:
    show_slider = st.checkbox("🎚️ Deslizador", value=False, help="Barra inferior para desplazarte rápido por los años en el móvil")

# ==============================================================================
# LAYOUT PRINCIPAL: 77% GRÁFICO TRADINGVIEW | 23% WATCHLIST + PANEL DIVIDENDOS
# ==============================================================================
col_chart, col_right = st.columns([3.35, 1.05], gap="small")

# --- DESCARGA DATOS DEL TICKER ACTIVO ---
ticker_activo = st.session_state["ticker_activo"]
with st.spinner(f"Cargando gráfico de {ticker_activo}..."):
    info, hist_raw, divs_raw, precio_vivo = cargar_datos_grafico_tv(ticker_activo)

# ==============================================================================
# COLUMNA DERECHA: LISTA DE SEGUIMIENTO + FICHA DIVIDENDOS (ESTILO TRADINGVIEW)
# ==============================================================================
with col_right:
    st.markdown(
        '<div class="tv-panel-header"><span>📋 Lista de seguimiento</span><span style="font-size:0.74rem; color:#868993;">Clic para abrir</span></div>'
        '<div style="font-size:0.70rem; color:#9ca3af; margin:-4px 0 4px 0; line-height:1.45;">'
        '<span style="color:#21c354; font-weight:700;">Compra (P95)</span> · '
        '<span style="color:#29b6f6; font-weight:700;">P90</span> · '
        '<span style="color:#faca2b; font-weight:700;">Media</span> · '
        '<span style="color:#ef5350; font-weight:700;">Cara (P05)</span><br>'
        '🟢 Abierto · 🟠 Pre/Post · ⚫ Cerrado · 🟣 Festivo'
        '</div>',
        unsafe_allow_html=True,
    )

    # Filtros de lista: País, Orden (Original / Zona Weiss / País) y Solo bolsa abierta
    wf1, wf2 = st.columns([1.2, 1.0])
    paises_en_wl = sorted(set(pais_por_ticker(t) for t in watchlist_tickers))
    with wf1:
        conteo_paises = {p: sum(1 for t in watchlist_tickers if pais_por_ticker(t) == p) for p in paises_en_wl}
        opc_paises = ["🌍 Todos los países"] + [f"{p} ({conteo_paises[p]})" for p in paises_en_wl]
        pais_sel_lbl = st.selectbox("País", opc_paises, index=0, label_visibility="collapsed", key="tv_filtro_pais")
    with wf2:
        orden_wl = st.selectbox(
            "Orden",
            ["Orden: Lista", "Orden: Weiss", "Orden: País"],
            index=0,
            label_visibility="collapsed",
            key="tv_orden_wl",
        )

    solo_abierta = st.checkbox("🟢 Solo bolsa abierta", value=False, key="tv_solo_abierta")

    # Botón rápido para añadir el ticker actual a la lista si no está en watchlist.txt
    if ticker_activo not in watchlist_tickers:
        if st.button(f"➕ Añadir {ticker_activo} a mi lista", use_container_width=True, key="tv_add_curr"):
            nueva_wl = watchlist_tickers + [ticker_activo]
            if guardar_lista_seguimiento(nueva_wl):
                cargar_cotizaciones_watchlist.clear()
                st.rerun()

    df_wl = cargar_cotizaciones_watchlist(tuple(watchlist_tickers), años_weiss)
    if not df_wl.empty:
        df_wl = df_wl.copy()
        df_wl["_pais"] = df_wl["Ticker"].apply(pais_por_ticker)
        df_wl["_mkt_cod"] = df_wl["Ticker"].apply(lambda t: estado_mercado_ticker(t)["codigo"])
        df_wl["_mkt_ico"] = df_wl["Ticker"].apply(lambda t: estado_mercado_ticker(t)["icono"])

        # Filtrar por país
        if pais_sel_lbl != "🌍 Todos los países":
            pais_target = pais_sel_lbl.rsplit(" (", 1)[0]
            df_wl = df_wl[df_wl["_pais"] == pais_target]

        # Filtrar solo bolsas abiertas ahora mismo
        if solo_abierta:
            df_wl = df_wl[df_wl["_mkt_cod"] == "OPEN"]

        # Ordenar según selección
        if orden_wl == "Orden: Weiss":
            df_wl = df_wl.sort_values(by=["_orden", "Ticker"], ascending=[True, True])
        elif orden_wl == "Orden: País":
            df_wl = df_wl.sort_values(by=["_pais", "_orden", "Ticker"], ascending=[True, True, True])
        df_wl = df_wl.reset_index(drop=True)

        if df_wl.empty:
            if solo_abierta:
                st.info("No hay empresas con la bolsa abierta ahora mismo para este filtro.")
            else:
                st.info("No hay empresas en este filtro.")
        else:
            mapa_estilo_zona = {
                "P95": "color: #21c354; font-weight: 800; background-color: #131722;",
                "P90": "color: #29b6f6; font-weight: 800; background-color: #131722;",
                "MEDIA": "color: #faca2b; font-weight: 700; background-color: #131722;",
                "P05": "color: #ef5350; font-weight: 800; background-color: #131722;",
                "ND": "color: #9ca3af; font-weight: 600; background-color: #131722;",
            }

            df_wl_disp = pd.DataFrame(
                {
                    "Símbolo": [f"{r['Ticker']} {r['_mkt_ico']}" for _, r in df_wl.iterrows()],
                    "Última": df_wl["Última"].apply(lambda x: f_num(x, 2)),
                    "Cbo": df_wl["Cbo"].apply(lambda x: f_num(x, 2, signo_pos=True)),
                    "Cambio%": df_wl["Cambio%"].apply(lambda x: f_num(x, 2, "%", signo_pos=True)),
                }
            )
            zonas_lista = df_wl["_zona"].tolist()

            def _estilizar_fila_wl(row):
                idx_r = row.name
                z = zonas_lista[idx_r] if idx_r < len(zonas_lista) else "ND"
                st_sym = mapa_estilo_zona.get(z, "color: #d1d4dc; background-color: #131722;")
                st_base = "color: #d1d4dc; background-color: #131722;"

                def _st_cbo(val_s):
                    s = str(val_s)
                    if s.startswith("+"):
                        return "color: #26a69a; font-weight: 600; background-color: #131722;"
                    if s.startswith("-"):
                        return "color: #ef5350; font-weight: 600; background-color: #131722;"
                    return st_base

                return [st_sym, st_base, _st_cbo(row["Cbo"]), _st_cbo(row["Cambio%"])]

            styled_wl = (
                df_wl_disp.style
                .apply(_estilizar_fila_wl, axis=1)
                .set_properties(**{"border-color": "#2a2e39"})
            )

            sel_ev = st.dataframe(
                styled_wl,
                use_container_width=True,
                hide_index=True,
                height=330,
                on_select="rerun",
                selection_mode="single-row",
                key="tv_watchlist_table",
            )
            if sel_ev and sel_ev.selection and sel_ev.selection.rows:
                chosen_tk = df_wl.iloc[sel_ev.selection.rows[0]]["Ticker"]
                if chosen_tk != st.session_state.get("tv_last_wl_selected"):
                    st.session_state["tv_last_wl_selected"] = chosen_tk
                    if chosen_tk != st.session_state["ticker_activo"]:
                        st.session_state["ticker_activo"] = chosen_tk
                        st.rerun()
            else:
                st.session_state["tv_last_wl_selected"] = None
    else:
        st.caption("No se pudieron cargar las cotizaciones de la lista.")

    with st.expander("✏️ Editar lista", expanded=False):
        wl_txt = st.text_area("Tickers (coma):", value=", ".join(watchlist_tickers), height=70, label_visibility="collapsed")
        if st.button("Guardar", use_container_width=True):
            nuevos = [x.strip().upper() for x in wl_txt.replace("\n", ",").split(",") if x.strip()]
            if nuevos and guardar_lista_seguimiento(list(dict.fromkeys(nuevos))):
                cargar_cotizaciones_watchlist.clear()
                st.rerun()

# ==============================================================================
# PROCESAMIENTO DEL ACTIVO + RENDERIZADO DEL GRÁFICO PRINCIPAL Y FICHA DERECHA
# ==============================================================================
if hist_raw is None or hist_raw.empty:
    with col_chart:
        st.error(f"❌ No se encontraron datos de mercado para **{ticker_activo}**.")
    st.stop()

def _safe(k, default=0.0):
    v = info.get(k)
    if v is None:
        return default
    try:
        fv = float(v)
        return fv if np.isfinite(fv) else default
    except Exception:
        return default

curr_raw = info.get("currency", "USD") or "USD"
es_uk = curr_raw in ("GBp", "GBX") or (ticker_activo.endswith(".L") and curr_raw == "")
currency = "GBP" if es_uk else curr_raw
sym = "€" if currency == "EUR" else ("£" if currency == "GBP" else "$")

hist_full = hist_raw.copy()
hist_full.index = hist_full.index.tz_localize(None).normalize()

if precio_vivo and precio_vivo > 0:
    hist_full.iloc[-1, hist_full.columns.get_loc("Close")] = precio_vivo
    if "High" in hist_full.columns and precio_vivo > hist_full["High"].iloc[-1]:
        hist_full.iloc[-1, hist_full.columns.get_loc("High")] = precio_vivo
    if "Low" in hist_full.columns and precio_vivo < hist_full["Low"].iloc[-1]:
        hist_full.iloc[-1, hist_full.columns.get_loc("Low")] = precio_vivo

divs = divs_raw.copy() if divs_raw is not None else pd.Series(dtype=float)
if not divs.empty:
    divs.index = divs.index.tz_localize(None).normalize()
    divs = divs.groupby(divs.index).sum()

if es_uk:
    for col in ["Open", "High", "Low", "Close"]:
        if col in hist_full.columns:
            hist_full[col] = hist_full[col] / 100.0
    if not divs.empty and divs.median() > (hist_full["Close"].median() * 0.25):
        divs = divs / 100.0

ahora_mad = datetime.now(ZoneInfo("Europe/Madrid"))
año_actual = ahora_mad.year
hoy_ts = pd.Timestamp.now().normalize()

precio_actual = float(hist_full["Close"].dropna().iloc[-1])
precio_prev = float(hist_full["Close"].dropna().iloc[-2]) if len(hist_full["Close"].dropna()) >= 2 else precio_actual
cambio_dia = precio_actual - precio_prev
cambio_pct = (cambio_dia / precio_prev * 100.0) if precio_prev > 0 else 0.0

# Medias móviles sobre el historial diario completo
hist_full["SMA_200"] = hist_full["Close"].rolling(200).mean()
hist_full["SMA_1000"] = hist_full["Close"].rolling(1000).mean()

# Bandas de Geraldine Weiss (1 escalón anual)
fd_info = _safe("dividendRate", _safe("trailingAnnualDividendRate", 0.0))
divs_bandas, forward_div, pagos_año = procesar_dividendos_weiss(divs, ticker_activo, año_actual, precio_actual, es_uk, fd_info)

tiene_weiss = (not divs_bandas.empty) and (forward_div > 0)
yield_infra = yield_p90 = yield_medio = yield_sobre = yield_actual = 0.0
precio_infra = precio_p90 = precio_justo = precio_sobre = 0.0

if tiene_weiss:
    hist_full["Year"] = hist_full.index.year
    hist_full["Div_Anual"] = hist_full["Year"].map(divs_bandas)
    hist_full.loc[hist_full["Year"] == año_actual, "Div_Anual"] = forward_div
    hist_full["Div_Anual"] = hist_full["Div_Anual"].bfill().ffill()
    hist_full["Yield_Diario"] = (hist_full["Div_Anual"] / hist_full["Close"]) * 100.0

    corte_weiss = hoy_ts - pd.DateOffset(years=años_weiss)
    y_ventana = hist_full.loc[hist_full.index >= corte_weiss, "Yield_Diario"].replace([np.inf, -np.inf], np.nan).dropna()
    y_ventana = y_ventana[y_ventana > 0]

    if not y_ventana.empty:
        yield_infra = float(y_ventana.quantile(0.95))
        yield_p90 = float(y_ventana.quantile(0.90))
        yield_medio = float(y_ventana.mean())
        yield_sobre = float(y_ventana.quantile(0.05))
        yield_actual = (forward_div / precio_actual) * 100.0 if precio_actual > 0 else 0.0

        hist_full["Weiss_Infra"] = (hist_full["Div_Anual"] / yield_infra) * 100.0
        hist_full["Weiss_P90"] = (hist_full["Div_Anual"] / yield_p90) * 100.0
        hist_full["Weiss_Justo"] = (hist_full["Div_Anual"] / yield_medio) * 100.0
        hist_full["Weiss_Sobre"] = (hist_full["Div_Anual"] / yield_sobre) * 100.0

        precio_infra = (forward_div / yield_infra) * 100.0 if yield_infra > 0 else 0.0
        precio_p90 = (forward_div / yield_p90) * 100.0 if yield_p90 > 0 else 0.0
        precio_justo = (forward_div / yield_medio) * 100.0 if yield_medio > 0 else 0.0
        precio_sobre = (forward_div / yield_sobre) * 100.0 if yield_sobre > 0 else 0.0
    else:
        tiene_weiss = False

# Mantener TODA la historia cargada en el gráfico (para poder desplazarse por todos los años)
# y aplicar el zoom inicial sobre la ventana elegida (5D, 1M, 3M, 6M, YTD, 1A, 5A, Todos)
df_view = hist_full.copy()

if intervalo in ("1S", "1M"):
    regla = "W-FRI" if intervalo == "1S" else "ME"
    agg_dict = {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum", "SMA_200": "last", "SMA_1000": "last"}
    if tiene_weiss:
        agg_dict.update({"Weiss_Infra": "last", "Weiss_P90": "last", "Weiss_Justo": "last", "Weiss_Sobre": "last"})
    df_plot = df_view.resample(regla).agg({k: v for k, v in agg_dict.items() if k in df_view.columns}).dropna(subset=["Close"])
else:
    df_plot = df_view.dropna(subset=["Close"]).copy()

# Ventana de zoom inicial (sin recortar los datos antiguos del gráfico)
ultima_f = df_plot.index.max()
primera_f = df_plot.index.min()
if rango_vista == "5D":
    fecha_zoom_ini = df_plot.index[-5] if len(df_plot) >= 5 else primera_f
    margen_der_d = 1
elif rango_vista == "1M":
    fecha_zoom_ini = max(primera_f, ultima_f - pd.DateOffset(months=1))
    margen_der_d = 3
elif rango_vista == "3M":
    fecha_zoom_ini = max(primera_f, ultima_f - pd.DateOffset(months=3))
    margen_der_d = 6
elif rango_vista == "6M":
    fecha_zoom_ini = max(primera_f, ultima_f - pd.DateOffset(months=6))
    margen_der_d = 9
elif rango_vista == "YTD":
    fecha_zoom_ini = max(primera_f, pd.Timestamp(year=año_actual, month=1, day=1))
    margen_der_d = 10
elif rango_vista == "1A":
    fecha_zoom_ini = max(primera_f, ultima_f - pd.DateOffset(years=1))
    margen_der_d = 12
elif rango_vista == "5A":
    fecha_zoom_ini = max(primera_f, ultima_f - pd.DateOffset(years=5))
    margen_der_d = 28
elif rango_vista == "12A":
    fecha_zoom_ini = max(primera_f, ultima_f - pd.DateOffset(years=12))
    margen_der_d = 38
else:  # "Todos"
    fecha_zoom_ini = primera_f
    margen_der_d = 45

fecha_zoom_fin = ultima_f + pd.Timedelta(days=margen_der_d)
df_zoom = df_plot[df_plot.index >= fecha_zoom_ini]
if df_zoom.empty:
    df_zoom = df_plot

# Estado de mercado del ticker activo (Abierto / Pre-Post / Cerrado / Festivo)
est_mkt = estado_mercado_ticker(ticker_activo, info.get("marketState"))

# ==============================================================================
# RENDERIZADO DEL GRÁFICO PRINCIPAL (ESTILO TRADINGVIEW)
# ==============================================================================
with col_chart:
    nombre_emp = info.get("longName") or info.get("shortName") or ticker_activo
    exchange = info.get("exchange") or ""
    col_cbo = "#26a69a" if cambio_dia >= 0 else "#ef5350"
    ult_row = df_plot.iloc[-1]
    ult_sma1000 = float(ult_row["SMA_1000"]) if ("SMA_1000" in df_plot.columns and pd.notna(ult_row["SMA_1000"])) else None
    ult_sma200 = float(ult_row["SMA_200"]) if ("SMA_200" in df_plot.columns and pd.notna(ult_row["SMA_200"])) else None

    st.markdown(
        f"""
        <div class="tv-topbar notranslate" translate="no">
            <div style="display:flex; align-items:center; flex-wrap:wrap; gap:8px;">
                <span class="tv-symbol-title">{nombre_emp}</span>
                <span style="color:#868993; font-size:0.86rem;">· {intervalo} · {exchange}</span>
                <span class="tv-pill" style="background:{est_mkt['bg']}; color:{est_mkt['color']}; font-size:0.72rem;">{est_mkt['icono']} {est_mkt['texto']}</span>
                <span style="color:{col_cbo}; font-weight:700; font-size:0.95rem;">
                    {f_num(precio_actual, 2)} {currency} ({f_num(cambio_dia, 2, signo_pos=True)} / {f_num(cambio_pct, 2, '%', True)})
                </span>
            </div>
            <div class="tv-ohlc-line">
                O <span style="color:{col_cbo};">{f_num(ult_row['Open'], 2)}</span> &nbsp;
                H <span style="color:{col_cbo};">{f_num(ult_row['High'], 2)}</span> &nbsp;
                L <span style="color:{col_cbo};">{f_num(ult_row['Low'], 2)}</span> &nbsp;
                C <span style="color:{col_cbo};">{f_num(ult_row['Close'], 2)}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Tira de leyenda de indicadores (exactamente como las líneas superiores de TradingView)
    ind_parts = []
    if show_sma1000 and ult_sma1000:
        ind_parts.append(f"<span>SMA 1000 <strong style='color:#faca2b;'>{f_num(ult_sma1000, 2)}</strong></span>")
    if show_sma200 and ult_sma200:
        ind_parts.append(f"<span>SMA 200 <strong style='color:#b388ff;'>{f_num(ult_sma200, 2)}</strong></span>")
    if show_weiss and tiene_weiss:
        p90_strip = f"<strong style='color:#29b6f6;'>P90 {f_num(precio_p90, 2)}</strong> ({f_num(yield_p90, 2, '%')}) · " if (show_p90 and precio_p90 > 0) else ""
        ind_parts.append(
            f"<span>Canales Geraldine Weiss ({años_weiss}A · 1 Escalón/Año): "
            f"<strong style='color:#21c354;'>Infra {f_num(precio_infra, 2)}</strong> ({f_num(yield_infra, 2, '%')}) · "
            f"{p90_strip}"
            f"<strong style='color:#cbd5e1;'>Justo {f_num(precio_justo, 2)}</strong> ({f_num(yield_medio, 2, '%')}) · "
            f"<strong style='color:#ef5350;'>Sobre {f_num(precio_sobre, 2)}</strong> ({f_num(yield_sobre, 2, '%')})</span>"
        )
    if ind_parts:
        st.markdown(f"<div class='tv-ind-strip notranslate' translate='no'>{' &nbsp;|&nbsp; '.join(ind_parts)}</div>", unsafe_allow_html=True)

    # Construcción de la figura Plotly estilo TradingView
    if show_vol and "Volume" in df_plot.columns:
        fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.02, row_heights=[0.82, 0.18])
        r_p = 1
    else:
        fig = go.Figure()
        r_p = None

    def _add(trace, row=None):
        if r_p is not None:
            fig.add_trace(trace, row=row or 1, col=1)
        else:
            fig.add_trace(trace)

    # 1. Bandas de Geraldine Weiss (incluyendo Acumulación P90):
    #    Solo visibles por defecto las bandas entre las que cotiza el precio;
    #    el resto quedan ocultas en "legendonly" para activarlas en 1 clic desde la leyenda.
    weiss_visibles = set()
    if (show_weiss or show_p90) and tiene_weiss:
        candidatos_w = []
        if show_weiss:
            candidatos_w.extend([("infra", precio_infra), ("justo", precio_justo), ("sobre", precio_sobre)])
        if show_p90 and precio_p90 > 0:
            candidatos_w.append(("p90", precio_p90))
        niveles_w = sorted([(k, v) for k, v in candidatos_w if v and v > 0], key=lambda x: x[1])
        debajo_w = [k for k, v in niveles_w if v <= precio_actual]
        encima_w = [k for k, v in niveles_w if v >= precio_actual]
        if debajo_w:
            weiss_visibles.add(debajo_w[-1])  # Banda inmediatamente inferior (suelo)
        if encima_w:
            weiss_visibles.add(encima_w[0])   # Banda inmediatamente superior (techo)

    if show_weiss and tiene_weiss:
        _add(
            go.Scatter(
                x=df_plot.index,
                y=df_plot["Weiss_Infra"],
                mode="lines",
                name=f"Infravaloración ({f_num(yield_infra, 2, '%')})",
                line=dict(color="#21c354", width=2.0, shape="hv"),
                visible=True if "infra" in weiss_visibles else "legendonly",
                hovertemplate="Infravaloración: %{y:.2f}<extra></extra>",
            )
        )

    if show_p90 and tiene_weiss:
        _add(
            go.Scatter(
                x=df_plot.index,
                y=df_plot["Weiss_P90"],
                mode="lines",
                name=f"Acumulación P90 ({f_num(yield_p90, 2, '%')})",
                line=dict(color="#29b6f6", width=1.6, dash="dot", shape="hv"),
                visible=True if "p90" in weiss_visibles else "legendonly",
                hovertemplate="Acumulación P90: %{y:.2f}<extra></extra>",
            )
        )

    if show_weiss and tiene_weiss:
        _add(
            go.Scatter(
                x=df_plot.index,
                y=df_plot["Weiss_Justo"],
                mode="lines",
                name=f"Precio Justo ({f_num(yield_medio, 2, '%')})",
                line=dict(color="#cbd5e1", width=1.4, dash="dash", shape="hv"),
                visible=True if "justo" in weiss_visibles else "legendonly",
                hovertemplate="Precio Justo: %{y:.2f}<extra></extra>",
            )
        )
        _add(
            go.Scatter(
                x=df_plot.index,
                y=df_plot["Weiss_Sobre"],
                mode="lines",
                name=f"Sobrevaloración ({f_num(yield_sobre, 2, '%')})",
                line=dict(color="#ef5350", width=1.8, shape="hv"),
                visible=True if "sobre" in weiss_visibles else "legendonly",
                hovertemplate="Sobrevaloración: %{y:.2f}<extra></extra>",
            )
        )

    # 2. Medias Móviles (ocultas por defecto en "legendonly" para activarlas en 1 clic en la leyenda)
    if show_sma1000 and "SMA_1000" in df_plot.columns:
        _add(
            go.Scatter(
                x=df_plot.index,
                y=df_plot["SMA_1000"],
                mode="lines",
                name="SMA 1000",
                line=dict(color="#faca2b", width=1.8),
                visible="legendonly",
                hovertemplate="SMA 1000: %{y:.2f}<extra></extra>",
            )
        )
    if show_sma200 and "SMA_200" in df_plot.columns:
        _add(
            go.Scatter(
                x=df_plot.index,
                y=df_plot["SMA_200"],
                mode="lines",
                name="SMA 200",
                line=dict(color="#b388ff", width=1.3, dash="dot"),
                visible="legendonly",
                hovertemplate="SMA 200: %{y:.2f}<extra></extra>",
            )
        )

    # 3. Serie principal de precio (Barras OHLC por defecto como la captura de TradingView)
    if estilo_graf == "Barras OHLC":
        _add(
            go.Ohlc(
                x=df_plot.index,
                open=df_plot["Open"],
                high=df_plot["High"],
                low=df_plot["Low"],
                close=df_plot["Close"],
                name=ticker_activo,
                increasing_line_color="#26a69a",
                decreasing_line_color="#ef5350",
                line=dict(width=1.2),
            )
        )
    elif estilo_graf == "Velas":
        _add(
            go.Candlestick(
                x=df_plot.index,
                open=df_plot["Open"],
                high=df_plot["High"],
                low=df_plot["Low"],
                close=df_plot["Close"],
                name=ticker_activo,
                increasing_line_color="#26a69a",
                decreasing_line_color="#ef5350",
            )
        )
    else:
        _add(
            go.Scatter(
                x=df_plot.index,
                y=df_plot["Close"],
                mode="lines",
                name=ticker_activo,
                line=dict(color="#2962ff", width=2.0),
            )
        )

    # Línea horizontal punteada del precio actual (como en TradingView)
    fig.add_hline(
        y=precio_actual,
        line_dash="dot",
        line_color=col_cbo,
        line_width=1.0,
        opacity=0.75,
        row=1 if r_p else None,
        col=1 if r_p else None,
    )

    # 4. Volumen opcional en subgráfico inferior
    if show_vol and "Volume" in df_plot.columns:
        col_v = ["rgba(38,166,154,0.45)" if r["Close"] >= r["Open"] else "rgba(239,83,80,0.45)" for _, r in df_plot.iterrows()]
        _add(go.Bar(x=df_plot.index, y=df_plot["Volume"], name="Volumen", marker_color=col_v, showlegend=False), row=2)

    # Etiquetas de precio en el eje derecho solo para las series visibles inicialmente
    tags_eje = [
        (precio_actual, f"{ticker_activo} {f_num(precio_actual, 2)}", col_cbo, "#ffffff"),
    ]
    if show_weiss and tiene_weiss:
        if "infra" in weiss_visibles:
            tags_eje.append((precio_infra, f"Infra {f_num(precio_infra, 2)}", "#14532d", "#4ade80"))
        if "justo" in weiss_visibles:
            tags_eje.append((precio_justo, f"Justo {f_num(precio_justo, 2)}", "#334155", "#e2e8f0"))
        if "sobre" in weiss_visibles:
            tags_eje.append((precio_sobre, f"Sobre {f_num(precio_sobre, 2)}", "#7f1d1d", "#fecaca"))
    if show_p90 and tiene_weiss and precio_p90 > 0 and "p90" in weiss_visibles:
        tags_eje.append((precio_p90, f"P90 {f_num(precio_p90, 2)}", "#0c4a6e", "#7dd3fc"))

    # Calcular rango Y visible real sobre la ventana de zoom inicial:
    # Encuadrar el precio de la ventana + las bandas visibles entre las que cotiza
    p_low_z = df_zoom["Low"].dropna()
    p_high_z = df_zoom["High"].dropna()
    p_low_z = p_low_z[p_low_z > 0]
    p_high_z = p_high_z[p_high_z > 0]
    p_min_z = float(p_low_z.min()) if not p_low_z.empty else max(0.01, precio_actual * 0.75)
    p_max_z = float(p_high_z.max()) if not p_high_z.empty else precio_actual * 1.25

    y_bounds = [p_min_z, p_max_z]
    lim_inf_cercano = p_min_z * 0.72
    lim_sup_cercano = p_max_z * 1.32

    def _incluir_si_cerca(serie_ind):
        if serie_ind is None or serie_ind.empty:
            return
        s_ok = serie_ind[(serie_ind > 0) & (serie_ind >= lim_inf_cercano) & (serie_ind <= lim_sup_cercano)]
        if not s_ok.empty:
            y_bounds[0] = min(y_bounds[0], float(s_ok.min()))
            y_bounds[1] = max(y_bounds[1], float(s_ok.max()))

    if show_weiss and tiene_weiss:
        if "infra" in weiss_visibles:
            _incluir_si_cerca(df_zoom["Weiss_Infra"].dropna())
        if "justo" in weiss_visibles:
            _incluir_si_cerca(df_zoom["Weiss_Justo"].dropna())
        if "sobre" in weiss_visibles:
            _incluir_si_cerca(df_zoom["Weiss_Sobre"].dropna())
    if show_p90 and tiene_weiss and "Weiss_P90" in df_zoom.columns and "p90" in weiss_visibles:
        _incluir_si_cerca(df_zoom["Weiss_P90"].dropna())

    y_min_vis, y_max_vis = y_bounds[0], y_bounds[1]

    def _to_axis_y(v):
        return float(np.log10(v)) if escala_log else float(v)

    ay_lo, ay_hi = _to_axis_y(y_min_vis), _to_axis_y(y_max_vis)
    ay_pad = max(1e-6, (ay_hi - ay_lo) * 0.08)
    ay_range_lo, ay_range_hi = ay_lo - ay_pad, ay_hi + ay_pad
    ay_span = max(1e-6, ay_range_hi - ay_range_lo)
    plot_px_h = 525.0 if (show_vol and "Volume" in df_plot.columns) else 635.0
    min_gap_px = 24.0

    # Filtrar solo etiquetas dentro del rango vertical visible y ordenar de menor a mayor precio
    items_tags = []
    for y_val, lbl, bg_c, fg_c in tags_eje:
        if y_val and y_val > 0:
            ay = _to_axis_y(y_val)
            if ay_range_lo <= ay <= ay_range_hi:
                py = ((ay - ay_range_lo) / ay_span) * plot_px_h
                items_tags.append({"y_val": y_val, "ay": ay, "py": py, "py_adj": py, "lbl": lbl, "bg": bg_c, "fg": fg_c})

    items_tags.sort(key=lambda d: d["py"])

    # Relajación iterativa centrada para evitar cualquier solapamiento vertical
    n_t = len(items_tags)
    if n_t >= 2:
        for _ in range(12):
            cambio = False
            for i in range(n_t - 1):
                diff = items_tags[i + 1]["py_adj"] - items_tags[i]["py_adj"]
                if diff < min_gap_px:
                    empujar = (min_gap_px - diff) / 2.0
                    items_tags[i]["py_adj"] -= empujar
                    items_tags[i + 1]["py_adj"] += empujar
                    cambio = True
            if not cambio:
                break

    annotations_tv = []
    for it in items_tags:
        yshift_px = int(round(it["py_adj"] - it["py"]))
        annotations_tv.append(
            dict(
                xref="paper",
                x=1.002,
                yref="y1" if r_p else "y",
                y=it["ay"],
                yshift=yshift_px,
                text=f"<b>{it['lbl']}</b>",
                showarrow=False,
                xanchor="left",
                yanchor="middle",
                bgcolor=it["bg"],
                bordercolor=it["bg"],
                borderpad=3,
                font=dict(color=it["fg"], size=10.0, family="ui-monospace, monospace"),
            )
        )

    axis_style_y = dict(
        side="right",
        type="log" if escala_log else "linear",
        range=[ay_range_lo, ay_range_hi],
        gridcolor="rgba(42, 46, 57, 0.55)",
        zeroline=False,
        tickfont=dict(color="#868993", size=11),
        showspikes=True,
        spikemode="across",
        spikedash="dot",
        spikecolor="#787b86",
        spikethickness=1,
    )
    axis_style_x = dict(
        range=[fecha_zoom_ini, fecha_zoom_fin],
        gridcolor="rgba(42, 46, 57, 0.55)",
        zeroline=False,
        tickfont=dict(color="#868993", size=11),
        showspikes=True,
        spikemode="across",
        spikedash="dot",
        spikecolor="#787b86",
        spikethickness=1,
        rangeslider=dict(
            visible=show_slider,
            thickness=0.08,
            bgcolor="#1a1e2b",
            bordercolor="#2a2e39",
            borderwidth=1,
        ),
    )

    fig.update_layout(
        paper_bgcolor="#131722",
        plot_bgcolor="#131722",
        height=690,
        margin=dict(l=8, r=105, t=10, b=34),
        dragmode="pan",
        hovermode="x",
        spikedistance=-1,
        annotations=annotations_tv,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.005,
            xanchor="left",
            x=0.0,
            font=dict(color="#b2b5be", size=11),
            bgcolor="rgba(19, 23, 34, 0.0)",
        ),
        hoverlabel=dict(
            bgcolor="#1e222d",
            bordercolor="#363a45",
            font=dict(color="#d1d4dc", size=12),
        ),
    )

    if r_p is not None:
        fig.update_yaxes(axis_style_y, row=1, col=1)
        fig.update_yaxes(side="right", gridcolor="rgba(42,46,57,0.35)", tickfont=dict(color="#868993", size=10), row=2, col=1)
        fig.update_xaxes(axis_style_x, row=2, col=1)
        fig.update_xaxes(showspikes=True, spikemode="across", spikedash="dot", spikecolor="#787b86", spikethickness=1, gridcolor="rgba(42,46,57,0.55)", row=1, col=1)
    else:
        fig.update_yaxes(axis_style_y)
        fig.update_xaxes(axis_style_x)

    if intervalo == "1D":
        fig.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])])

    st.plotly_chart(
        fig,
        use_container_width=True,
        config={
            "scrollZoom": True,
            "displaylogo": False,
            "modeBarButtonsToRemove": ["lasso2d", "select2d"],
        },
    )

    # Barra inferior de rangos temporales estilo TradingView (5D, 1M, 3M, 6M, YTD, 1A, 5A, 12A, Todos)
    st.segmented_control(
        "Rango temporal",
        ["5D", "1M", "3M", "6M", "YTD", "1A", "5A", "12A", "Todos"],
        default="1A",
        label_visibility="collapsed",
        key="tv_rango_bar",
    )

# ==============================================================================
# PANEL INFERIOR DERECHO: FICHA DEL SÍMBOLO + DONUT DIVIDENDOS + NIVELES WEISS
# ==============================================================================
with col_right:
    # Estado Weiss
    if tiene_weiss:
        if precio_actual <= precio_infra:
            est_lbl, est_bg, est_fg = "🟢 INFRAVALORADA (P95)", "rgba(33,195,84,0.20)", "#21c354"
        elif precio_actual <= precio_p90:
            est_lbl, est_bg, est_fg = "🔵 ACERCÁNDOSE (P90)", "rgba(41,182,246,0.20)", "#29b6f6"
        elif precio_actual >= precio_sobre:
            est_lbl, est_bg, est_fg = "🔴 SOBREVALORADA (P05)", "rgba(239,83,80,0.20)", "#ef5350"
        else:
            est_lbl, est_bg, est_fg = "🟡 ZONA MEDIA", "rgba(250,202,43,0.20)", "#faca2b"
    else:
        est_lbl, est_bg, est_fg = "⚪ SIN DIVIDENDO", "rgba(156,163,175,0.20)", "#9ca3af"

    st.markdown(
        f"""
        <div class="tv-panel notranslate" translate="no">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:2px;">
                <span style="font-size:1.10rem; font-weight:800; color:{est_fg};">{ticker_activo}</span>
                <span class="tv-pill" style="background:{est_bg}; color:{est_fg};">{est_lbl}</span>
            </div>
            <div style="font-size:0.78rem; color:#868993; margin-bottom:8px;">{nombre_emp} · {exchange}</div>
            <div style="display:flex; align-items:baseline; gap:8px; margin-bottom:4px;">
                <span class="tv-price-big">{f_num(precio_actual, 2)}</span>
                <span style="font-size:0.82rem; color:#868993;">{currency}</span>
                <span style="font-size:0.88rem; font-weight:700; color:{col_cbo};">{f_num(cambio_dia, 2, signo_pos=True)} ({f_num(cambio_pct, 2, '%', True)})</span>
            </div>
            <div style="font-size:0.73rem; color:#6b7280; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:4px;">
                <span>Cierre: {hist_full.index[-1].strftime('%d/%m/%Y')} · {ahora_mad.strftime('%H:%M')}h</span>
                <span style="color:{est_mkt['color']}; font-weight:700;">{est_mkt['icono']} {est_mkt['texto']}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Panel de Dividendos con Donut Payout (réplica exacta de la esquina inferior derecha de TradingView)
    payout_pct = _safe("payoutRatio", 0.0) * 100.0
    bpa_ttm = _safe("trailingEps", 0.0)
    if (payout_pct <= 0 or payout_pct > 250) and bpa_ttm > 0 and forward_div > 0:
        payout_pct = (forward_div / bpa_ttm) * 100.0
    payout_clamped = max(0.0, min(100.0, payout_pct))
    retenido = max(0.0, 100.0 - payout_clamped)

    ex_div_dt_obj = None
    ex_div_str = "N/D"
    ex_ts = info.get("exDividendDate")
    if pd.notna(ex_ts) and ex_ts:
        try:
            ex_div_dt_obj = pd.to_datetime(int(ex_ts), unit="s").normalize()
            ex_div_str = ex_div_dt_obj.strftime("%d %b %Y")
        except Exception:
            pass
    elif not divs.empty:
        ex_div_dt_obj = divs.index[-1]
        ex_div_str = ex_div_dt_obj.strftime("%d %b %Y")

    # Fecha de pago (dividendDate real de Yahoo o estimada según mercado)
    def _desfase_pago_tv(tk_s: str) -> int:
        t = str(tk_s or "").upper()
        if t.endswith(".MC"): return 2
        if t.endswith((".DE", ".PA", ".AS")): return 3
        if t.endswith(".L"): return 28
        return 15

    pay_div_dt_obj = None
    pay_div_str = "N/D"
    pay_ts = info.get("dividendDate")
    if pd.notna(pay_ts) and pay_ts:
        try:
            pay_div_dt_obj = pd.to_datetime(int(pay_ts), unit="s").normalize()
            pay_div_str = pay_div_dt_obj.strftime("%d %b %Y")
        except Exception:
            pass
    elif ex_div_dt_obj is not None:
        pay_div_dt_obj = ex_div_dt_obj + pd.Timedelta(days=_desfase_pago_tv(ticker_activo))
        pay_div_str = pay_div_dt_obj.strftime("%d %b %Y")

    pago_prox = (forward_div / pagos_año) if (forward_div > 0 and pagos_año > 0) else 0.0
    ult_div_real = float(divs.iloc[-1]) if not divs.empty else pago_prox

    # Cálculo de DGR 5A y Regla de Chowder (sincronizado con Analizador y Radar)
    dgr_5y = None
    chowder_5y = None
    chowder_target = 12.0
    if tiene_weiss:
        divs_barras_tv = divs_bandas.copy()
        divs_barras_tv.loc[año_actual] = forward_div
        divs_barras_tv = divs_barras_tv.sort_index()
        if len(divs_barras_tv) >= 6 and float(divs_barras_tv.iloc[-6]) > 0:
            dgr_5y = ((float(divs_barras_tv.iloc[-1]) / float(divs_barras_tv.iloc[-6])) ** (1.0 / 5.0) - 1.0) * 100.0

        sec_l = (info.get("sector") or "").lower()
        ind_l = (info.get("industry") or "").lower()
        es_sec_8 = ("reit" in ind_l) or ("real estate" in sec_l) or ("utilit" in sec_l) or ("telecom" in ind_l)
        if es_sec_8 and yield_actual >= 3.0:
            chowder_target = 8.0
        elif es_sec_8:
            chowder_target = 12.0
        elif yield_actual >= 3.0:
            chowder_target = 12.0
        else:
            chowder_target = 15.0

        if dgr_5y is not None:
            chowder_5y = yield_actual + dgr_5y

    c_dgr5 = "#21c354" if (dgr_5y is not None and dgr_5y >= 5.0) else ("#faca2b" if (dgr_5y is not None and dgr_5y >= 2.5) else "#ef5350")
    txt_dgr5 = f_num(dgr_5y, 2, "%", signo_pos=True) if dgr_5y is not None else "N/D"

    if chowder_5y is not None:
        if chowder_5y >= chowder_target:
            c_chow, txt_chow = "#21c354", f"{f_num(chowder_5y, 1)} ✅ (≥{f_num(chowder_target, 0)})"
        elif chowder_5y >= chowder_target - 1.5:
            c_chow, txt_chow = "#faca2b", f"{f_num(chowder_5y, 1)} 🟡 (Obj {f_num(chowder_target, 0)})"
        else:
            c_chow, txt_chow = "#ef5350", f"{f_num(chowder_5y, 1)} ❌ (Obj {f_num(chowder_target, 0)})"
    else:
        c_chow, txt_chow = "#9ca3af", "N/D"

    st.markdown('<div class="tv-panel-header" style="margin-top:4px;"><span>💰 Dividendos & Weiss</span></div>', unsafe_allow_html=True)

    @st.cache_data(ttl=3600, show_spinner=False)
    def _cargar_payouts_estados_tv(tk_sym: str, fwd_div: float, sh_out: float, fcf_info: float, ocf_info: float, fin_curr: str, prc_curr: str, es_reit_f: bool) -> tuple[float | None, float | None]:
        """Calcula (Payout BPA respaldo, Payout FCF/OCF) usando estados financieros (timeseries, resistente a bloqueos de info en nube/móvil)."""
        pay_bpa_fb = None
        pay_fcf_val = None
        div_paid = None
        try:
            tk_o = yf.Ticker(tk_sym)
            cf = tk_o.cashflow
            if cf is not None and not cf.empty:
                for lbl_d in ("Cash Dividends Paid", "Common Stock Dividend Paid", "Payment Of Dividends"):
                    if lbl_d in cf.index:
                        s_d = cf.loc[lbl_d].dropna()
                        if not s_d.empty and abs(float(s_d.iloc[0])) > 0:
                            div_paid = abs(float(s_d.iloc[0]))
                            break
                flujo = None
                if es_reit_f:
                    for lbl_o in ("Operating Cash Flow", "Cash Flow From Continuing Operating Activities"):
                        if lbl_o in cf.index:
                            s_o = cf.loc[lbl_o].dropna()
                            if not s_o.empty:
                                flujo = float(s_o.iloc[0])
                                break
                else:
                    if "Free Cash Flow" in cf.index:
                        s_f = cf.loc["Free Cash Flow"].dropna()
                        if not s_f.empty:
                            flujo = float(s_f.iloc[0])
                    if flujo is None:
                        ocf_v = capex_v = None
                        for lbl_o in ("Operating Cash Flow", "Cash Flow From Continuing Operating Activities"):
                            if lbl_o in cf.index:
                                s_o = cf.loc[lbl_o].dropna()
                                if not s_o.empty:
                                    ocf_v = float(s_o.iloc[0])
                                    break
                        for lbl_c in ("Capital Expenditure", "Purchase Of PPE"):
                            if lbl_c in cf.index:
                                s_c = cf.loc[lbl_c].dropna()
                                if not s_c.empty:
                                    capex_v = abs(float(s_c.iloc[0]))
                                    break
                        if ocf_v is not None:
                            flujo = ocf_v - (capex_v or 0.0)
                if div_paid and div_paid > 0 and flujo is not None:
                    pay_fcf_val = (div_paid / flujo) * 100.0 if flujo > 0 else 999.0

            # Respaldo de Payout BPA priorizando TTM (igual que tk.info.payoutRatio en PC) y cayendo a anual FY solo si falta TTM
            def _extraer_div_cf(df_c, sumar_4q=False):
                if df_c is None or df_c.empty:
                    return None
                for lbl_d in ("Cash Dividends Paid", "Common Stock Dividend Paid", "Payment Of Dividends"):
                    if lbl_d in df_c.index:
                        s_d = df_c.loc[lbl_d].dropna()
                        if sumar_4q:
                            if len(s_d) >= 4 and abs(float(s_d.iloc[:4].sum())) > 0:
                                return abs(float(s_d.iloc[:4].sum()))
                        elif not s_d.empty and abs(float(s_d.iloc[0])) > 0:
                            return abs(float(s_d.iloc[0]))
                return None

            def _extraer_ni_inc(df_i, sumar_4q=False):
                if df_i is None or df_i.empty:
                    return None
                for lbl_ni in ("Net Income", "Net Income Common Stockholders", "Net Income Continuous Operations"):
                    if lbl_ni in df_i.index:
                        s_ni = df_i.loc[lbl_ni].dropna()
                        if sumar_4q:
                            if len(s_ni) >= 4:
                                return float(s_ni.iloc[:4].sum())
                        elif not s_ni.empty:
                            return float(s_ni.iloc[0])
                return None

            # 1) Prioridad TTM oficial (ttm_cashflow / ttm_income_stmt -> coincide con PC ~1%)
            div_ttm_v = ni_ttm_v = None
            try:
                div_ttm_v = _extraer_div_cf(tk_o.ttm_cashflow, sumar_4q=False)
            except Exception:
                pass
            try:
                ni_ttm_v = _extraer_ni_inc(tk_o.ttm_income_stmt, sumar_4q=False)
            except Exception:
                pass

            # 2) Respaldo suma de últimos 4 trimestres (quarterly_cashflow / quarterly_income_stmt)
            if div_ttm_v is None:
                try:
                    div_ttm_v = _extraer_div_cf(tk_o.quarterly_cashflow, sumar_4q=True)
                except Exception:
                    pass
            if ni_ttm_v is None:
                try:
                    ni_ttm_v = _extraer_ni_inc(tk_o.quarterly_income_stmt, sumar_4q=True)
                except Exception:
                    pass

            if div_ttm_v and div_ttm_v > 0 and ni_ttm_v is not None:
                pay_bpa_fb = (div_ttm_v / ni_ttm_v) * 100.0 if ni_ttm_v > 0 else -1.0
            elif div_paid and div_paid > 0 and ni_ttm_v is not None:
                # Híbrido (p. ej. COL.MC con dividendos anuales + Net Income TTM)
                pay_bpa_fb = (div_paid / ni_ttm_v) * 100.0 if ni_ttm_v > 0 else -1.0
            else:
                # 3) Último respaldo: estados anuales FY (income_stmt + cashflow)
                inc = tk_o.income_stmt
                ni_v = _extraer_ni_inc(inc, sumar_4q=False)
                if div_paid and div_paid > 0 and ni_v is not None:
                    pay_bpa_fb = (div_paid / ni_v) * 100.0 if ni_v > 0 else -1.0
                elif fwd_div > 0 and inc is not None and not inc.empty:
                    for lbl_e in ("Diluted EPS", "Basic EPS"):
                        if lbl_e in inc.index:
                            s_e = inc.loc[lbl_e].dropna()
                            if not s_e.empty:
                                ev = float(s_e.iloc[0])
                                if tk_sym.upper().endswith(".L") and abs(ev) > 50:
                                    ev = ev / 100.0
                                pay_bpa_fb = (fwd_div / ev) * 100.0 if ev > 0 else -1.0
                                break
        except Exception:
            pass

        # Respaldo FCF con info.freeCashflow / sharesOutstanding si coincide la divisa
        if pay_fcf_val is None:
            flujo_inf = ocf_info if es_reit_f else fcf_info
            if flujo_inf and flujo_inf > 0 and sh_out and sh_out > 0 and fwd_div > 0:
                if (not fin_curr) or (fin_curr.upper() == prc_curr.upper()):
                    fcf_ps = flujo_inf / sh_out
                    if fcf_ps > 0:
                        pay_fcf_val = (fwd_div / fcf_ps) * 100.0
        return pay_bpa_fb, pay_fcf_val

    # Colores de Payout sincronizados con Analizador.py (verde / amarillo / rojo según sector)
    sec_p_l = (info.get("sector") or "").lower()
    ind_p_l = (info.get("industry") or "").lower()
    es_reit_p = ("reit" in ind_p_l) or ("real estate" in sec_p_l)
    es_util_o_reit_p = ("utilit" in sec_p_l) or es_reit_p
    lim_pay_verde = 72.0 if es_util_o_reit_p else 55.0
    lim_pay_amarillo = 88.0 if es_util_o_reit_p else 80.0
    lim_fcf_verde = 75.0 if es_util_o_reit_p else 55.0
    lim_fcf_amarillo = 90.0 if es_util_o_reit_p else 80.0

    def _color_payout_tv(p_val: float, es_fcf: bool = False) -> str:
        if p_val is None or p_val <= 0:
            return "#9ca3af"
        lv = lim_fcf_verde if es_fcf else lim_pay_verde
        la = lim_fcf_amarillo if es_fcf else lim_pay_amarillo
        if p_val <= lv:
            return "#21c354"
        if p_val <= la:
            return "#faca2b"
        return "#ff4b4b"

    payout_bpa_fb, payout_fcf_pct = _cargar_payouts_estados_tv(
        ticker_activo,
        float(forward_div),
        _safe("sharesOutstanding", 0.0),
        _safe("freeCashflow", 0.0),
        _safe("operatingCashflow", 0.0),
        str(info.get("financialCurrency") or ""),
        currency,
        es_reit_p,
    ) if (tiene_weiss or payout_pct > 0) else (None, None)

    # Si tk.info falló o vino sin payoutRatio/EPS (frecuente en móvil/nube), usar el respaldo de estados financieros
    if payout_pct <= 0 and payout_bpa_fb is not None and payout_bpa_fb > 0:
        payout_pct = float(payout_bpa_fb)
        payout_clamped = max(0.0, min(100.0, payout_pct))
        retenido = max(0.0, 100.0 - payout_clamped)

    col_payout = _color_payout_tv(payout_pct, es_fcf=False)
    col_payout_fcf = _color_payout_tv(payout_fcf_pct, es_fcf=True)

    tiene_fcf_ring = (payout_fcf_pct is not None and payout_fcf_pct > 0)
    etq_fcf_ring = "OCF" if es_reit_p else "FCF"

    if tiene_weiss or payout_pct > 0 or tiene_fcf_ring:
        def _donut_css_tv(pct_real: float | None, col_ring: str, titulo_ring: str, neg_lbl: str = "Neg.") -> str:
            if pct_real is None:
                pct_clamp = 0.0
                col_use = "#6b7280"
                txt_c = "N/D"
            elif pct_real < 0 or pct_real >= 999:
                pct_clamp = 100.0
                col_use = "#ff4b4b"
                txt_c = neg_lbl
            else:
                pct_clamp = max(0.0, min(100.0, float(pct_real)))
                col_use = col_ring
                txt_c = ">500%" if pct_real >= 500 else f_num(pct_real, 1, "%")
            return (
                f'<div style="display:flex;flex-direction:column;align-items:center;gap:6px;">'
                f'<div style="width:92px;height:92px;border-radius:50%;'
                f'background:conic-gradient({col_use} 0% {pct_clamp:.1f}%, #2a2e39 {pct_clamp:.1f}% 100%);'
                f'display:flex;align-items:center;justify-content:center;">'
                f'<div style="width:66px;height:66px;border-radius:50%;background:#131722;'
                f'display:flex;align-items:center;justify-content:center;'
                f'color:{col_use};font-size:0.90rem;font-weight:800;font-variant-numeric:tabular-nums;">'
                f'{txt_c}</div></div>'
                f'<div style="font-size:0.78rem;color:#b2b5be;font-weight:600;text-align:center;">{titulo_ring}</div>'
                f'</div>'
            )

        bpa_val_d = payout_pct if payout_pct > 0 else (-1.0 if (bpa_ttm < 0 or (payout_bpa_fb is not None and payout_bpa_fb < 0)) else None)
        fcf_val_d = float(payout_fcf_pct) if (payout_fcf_pct is not None and payout_fcf_pct > 0) else None
        d_bpa = _donut_css_tv(bpa_val_d, col_payout, "Payout BPA", neg_lbl="BPA<0")
        d_fcf = _donut_css_tv(fcf_val_d, col_payout_fcf, f"Payout {etq_fcf_ring}", neg_lbl=f"{etq_fcf_ring}<0")

        donut_html = (
            '<div class="notranslate" translate="no" '
            'style="display:grid;grid-template-columns:1fr 1fr;align-items:center;justify-items:center;gap:12px;padding:8px 4px 12px 4px;">'
            f'{d_bpa}{d_fcf}</div>'
        )
        st.markdown(donut_html, unsafe_allow_html=True)

    st.markdown(
        f"""
        <div class="tv-panel notranslate" translate="no" style="padding:10px 12px;">
            <div class="tv-row"><span class="tv-row-lbl">Rentabilidad (Yield)</span><span class="tv-row-val" style="color:#00d4ff;">{f_num(yield_actual, 2, '%') if tiene_weiss else 'N/D'}</span></div>
            <div class="tv-row"><span class="tv-row-lbl">Crecimiento Div. 5A (DGR)</span><span class="tv-row-val" style="color:{c_dgr5};">{txt_dgr5}</span></div>
            <div class="tv-row"><span class="tv-row-lbl">Número Chowder</span><span class="tv-row-val" style="color:{c_chow};">{txt_chow}</span></div>
            <div class="tv-row"><span class="tv-row-lbl">Dividendo anual</span><span class="tv-row-val">{f_num(forward_div, 2, sym) if tiene_weiss else 'N/D'}</span></div>
            <div class="tv-row"><span class="tv-row-lbl">Importe último div.</span><span class="tv-row-val">{f_num(ult_div_real, 3, sym) if ult_div_real > 0 else 'N/D'}</span></div>
            <div class="tv-row"><span class="tv-row-lbl">Fecha ex-dividendo</span><span class="tv-row-val">{ex_div_str}</span></div>
            <div class="tv-row"><span class="tv-row-lbl">Fecha de pago</span><span class="tv-row-val">{pay_div_str}</span></div>
            <div class="tv-row"><span class="tv-row-lbl">🟢 Infravaloración (P95)</span><span class="tv-row-val" style="color:#21c354;">{f_num(precio_infra, 2, sym) if tiene_weiss else 'N/D'}</span></div>
            <div class="tv-row"><span class="tv-row-lbl">⚪ Precio Justo (Media)</span><span class="tv-row-val" style="color:#cbd5e1;">{f_num(precio_justo, 2, sym) if tiene_weiss else 'N/D'}</span></div>
            <div class="tv-row"><span class="tv-row-lbl">🔴 Sobrevaloración (P05)</span><span class="tv-row-val" style="color:#ef5350;">{f_num(precio_sobre, 2, sym) if tiene_weiss else 'N/D'}</span></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    @st.cache_data(ttl=3600, show_spinner=False)
    def _cargar_eps_anual_tv(tk_sym: str, es_uk_flag: bool) -> dict:
        out_eps = {}
        try:
            tk_obj = yf.Ticker(tk_sym)
            inc = tk_obj.income_stmt
            if inc is not None and not inc.empty:
                for row_lbl in ("Diluted EPS", "Basic EPS"):
                    if row_lbl in inc.index:
                        ser = inc.loc[row_lbl].dropna()
                        for col_dt, val_e in ser.items():
                            yr = pd.Timestamp(col_dt).year
                            v_f = float(val_e)
                            if es_uk_flag and abs(v_f) > 50:
                                v_f = v_f / 100.0
                            out_eps[yr] = v_f
                        break
                # Respaldo cuando Yahoo omite Diluted EPS (p. ej. MKC): Net Income / Shares
                if not out_eps:
                    ni_row = next((r for r in ("Net Income", "Net Income Common Stockholders") if r in inc.index), None)
                    sh_row = next((r for r in ("Diluted Average Shares", "Basic Average Shares") if r in inc.index), None)
                    if ni_row and sh_row:
                        for col_dt in inc.columns:
                            ni_v = inc.at[ni_row, col_dt]
                            sh_v = inc.at[sh_row, col_dt]
                            if pd.notna(ni_v) and pd.notna(sh_v) and float(sh_v) > 0:
                                out_eps[pd.Timestamp(col_dt).year] = float(ni_v) / float(sh_v)
                    elif ni_row:
                        sh_out = (tk_obj.info or {}).get("sharesOutstanding")
                        if sh_out and float(sh_out) > 0:
                            for col_dt in inc.columns:
                                ni_v = inc.at[ni_row, col_dt]
                                if pd.notna(ni_v):
                                    out_eps[pd.Timestamp(col_dt).year] = float(ni_v) / float(sh_out)
        except Exception:
            pass
        return out_eps

    # ==========================================================================
    # HELPERS FINANCIEROS COMPARTIDOS (DIVIDENDOS, WEISS, FCF Y CUENTA RESULTADOS)
    # ==========================================================================
    def _fmt_compact_tv(val, dec: int = 2) -> str:
        if val is None or pd.isna(val):
            return "—"
        try:
            v = float(val)
            if not np.isfinite(v):
                return "—"
            av = abs(v)
            if av >= 1e12:
                return f_num(v / 1e12, dec, " T")
            if av >= 1e9:
                return f_num(v / 1e9, dec, " B")
            if av >= 1e6:
                return f_num(v / 1e6, dec, " M")
            if av >= 1e3:
                return f_num(v / 1e3, dec, " K")
            return f_num(v, dec)
        except Exception:
            return "—"

    def _escala_eje_tv(vals: list) -> tuple[float, str]:
        nums = [abs(float(v)) for v in vals if v is not None and pd.notna(v) and np.isfinite(float(v))]
        mx = max(nums) if nums else 0.0
        if mx >= 1e12:
            return 1e12, " T"
        if mx >= 1e9:
            return 1e9, " B"
        if mx >= 1e6:
            return 1e6, " M"
        if mx >= 1e3:
            return 1e3, " K"
        return 1.0, ""

    def _fila_fin_tv(df_f: pd.DataFrame, nombres: tuple) -> pd.Series | None:
        if df_f is None or df_f.empty:
            return None
        for n in nombres:
            if n in df_f.index:
                s = df_f.loc[n]
                if isinstance(s, pd.DataFrame):
                    s = s.iloc[0]
                if s.dropna().shape[0] > 0:
                    return s
        return None

    @st.cache_data(ttl=3600, show_spinner=False)
    def _cargar_estados_fin_tv(tk_sym: str) -> dict:
        out = {"inc_a": pd.DataFrame(), "inc_q": pd.DataFrame(), "bs_a": pd.DataFrame(), "cf_a": pd.DataFrame()}
        try:
            tk_obj = yf.Ticker(tk_sym)
            for k_out, attr in (("inc_a", "income_stmt"), ("inc_q", "quarterly_income_stmt"), ("bs_a", "balance_sheet"), ("cf_a", "cashflow")):
                try:
                    df_tmp = getattr(tk_obj, attr)
                    if df_tmp is not None and not df_tmp.empty:
                        out[k_out] = df_tmp
                except Exception:
                    pass
        except Exception:
            pass
        return out

    @st.cache_data(ttl=21600, show_spinner=False)
    def _fx_fin_a_precio_tv(fin_c: str, prc_c: str) -> float:
        fc = (fin_c or "").strip().upper()
        pc = (prc_c or "").strip().upper()
        if not fc or not pc or fc == pc:
            return 1.0
        try:
            h_fx = yf.Ticker(f"{fc}{pc}=X").history(period="5d")
            if h_fx is not None and not h_fx.empty:
                v = float(h_fx["Close"].dropna().iloc[-1])
                if np.isfinite(v) and v > 0:
                    return v
        except Exception:
            pass
        return 1.0

    def _estilizar_tabla_evolucion(df_disp: pd.DataFrame, raw_rows: list, cols_periodos: list, modos_fila: list, col_var: str | None = None):
        """Colorea solo el texto de los números (verde=mejora, rojo=empeora, sin relleno) para leer la evolución de un vistazo."""
        EST_VERDE = "color: #21c354; font-weight: 600;"
        EST_AMAR = "color: #faca2b; font-weight: 600;"
        EST_ROJO = "color: #ff4b4b; font-weight: 600;"
        EST_NEU = "color: #cbd5e1;"

        def _apply_estilos(_df):
            mat_css = pd.DataFrame("", index=_df.index, columns=_df.columns)
            for r_i in range(len(_df)):
                modo = modos_fila[r_i] if r_i < len(modos_fila) else "neutral"
                vals_r = raw_rows[r_i] if r_i < len(raw_rows) else []

                if col_var and col_var in _df.columns:
                    s_v = str(_df.at[r_i, col_var])
                    if s_v.startswith("+"):
                        mat_css.at[r_i, col_var] = EST_VERDE if modo != "down_good" else EST_ROJO
                    elif s_v.startswith("-"):
                        mat_css.at[r_i, col_var] = EST_ROJO if modo != "down_good" else EST_VERDE

                prev_v = None
                for c_i, col_p in enumerate(cols_periodos):
                    if col_p not in _df.columns:
                        continue
                    curr_v = vals_r[c_i] if c_i < len(vals_r) else None
                    if curr_v is None or pd.isna(curr_v) or not np.isfinite(float(curr_v)):
                        continue
                    curr_f = float(curr_v)

                    if isinstance(modo, tuple) and len(modo) == 3 and modo[0] == "sem_high":
                        _, lim_v, lim_a = modo
                        if curr_f >= lim_v:
                            mat_css.at[r_i, col_p] = EST_VERDE
                        elif curr_f >= lim_a:
                            mat_css.at[r_i, col_p] = EST_AMAR
                        else:
                            mat_css.at[r_i, col_p] = EST_ROJO
                    elif isinstance(modo, tuple) and len(modo) == 3 and modo[0] == "sem_low":
                        _, lim_v, lim_a = modo
                        if curr_f <= lim_v:
                            mat_css.at[r_i, col_p] = EST_VERDE
                        elif curr_f <= lim_a:
                            mat_css.at[r_i, col_p] = EST_AMAR
                        else:
                            mat_css.at[r_i, col_p] = EST_ROJO
                    elif modo == "sign":
                        if curr_f > 0.05:
                            mat_css.at[r_i, col_p] = EST_VERDE
                        elif curr_f < -0.05:
                            mat_css.at[r_i, col_p] = EST_ROJO
                        else:
                            mat_css.at[r_i, col_p] = EST_NEU
                    elif modo == "payout_fcf":
                        col_p_hex = _color_payout_tv(curr_f, es_fcf=True)
                        mat_css.at[r_i, col_p] = f"color: {col_p_hex}; font-weight: 700;"
                    elif modo == "payout_bpa":
                        col_p_hex = _color_payout_tv(curr_f, es_fcf=False)
                        mat_css.at[r_i, col_p] = f"color: {col_p_hex}; font-weight: 700;"
                    elif modo in ("up_good", "down_good"):
                        if prev_v is not None:
                            denom = abs(prev_v)
                            diff_rel = ((curr_f - prev_v) / denom * 100.0) if denom > 1e-9 else (100.0 if curr_f > prev_v else (-100.0 if curr_f < prev_v else 0.0))
                            if diff_rel > 0.25:
                                mat_css.at[r_i, col_p] = EST_VERDE if modo == "up_good" else EST_ROJO
                            elif diff_rel < -0.25:
                                mat_css.at[r_i, col_p] = EST_ROJO if modo == "up_good" else EST_VERDE
                            else:
                                mat_css.at[r_i, col_p] = EST_NEU
                    prev_v = curr_f
            return mat_css

        return df_disp.style.apply(_apply_estilos, axis=None)

    estados_fin = _cargar_estados_fin_tv(ticker_activo)
    fin_curr_lbl = str(info.get("financialCurrency") or currency or "USD")
    fx_fin_prc = _fx_fin_a_precio_tv(fin_curr_lbl, currency)

    @st.dialog(f"💰 {nombre_emp} ({ticker_activo}) · Dividendos, Calidad Weiss y FCF", width="large")
    def _mostrar_modal_dividendos():
        MESES_CORTO_ES = {1: "ene", 2: "feb", 3: "mar", 4: "abr", 5: "may", 6: "jun", 7: "jul", 8: "ago", 9: "sep", 10: "oct", 11: "nov", 12: "dic"}
        def _fmt_f_es(dt_obj):
            if dt_obj is None or pd.isna(dt_obj):
                return "N/D"
            d = pd.Timestamp(dt_obj)
            return f"{d.day} {MESES_CORTO_ES.get(d.month, '')} {d.year}"

        tab_div_m = st.segmented_control(
            "Sección de análisis",
            options=["💰 Dividendos", "💎 Calidad Geraldine Weiss", "💧 Valoración FCF (DGI Moderno)"],
            default="💰 Dividendos",
            label_visibility="collapsed",
            key="tv_modal_div_tab",
        )
        if not tab_div_m:
            tab_div_m = "💰 Dividendos"

        # Serie anual de dividendos por año real de pago (compartida por las 3 pestañas)
        divs_anual_real = pd.Series(dtype=float)
        if not divs.empty:
            desfase_m = _desfase_pago_tv(ticker_activo)
            pay_dates_s = pd.Series(
                [
                    pay_div_dt_obj if (ex_div_dt_obj is not None and pay_div_dt_obj is not None and abs((dt_e - ex_div_dt_obj).days) <= 4)
                    else (dt_e + pd.Timedelta(days=desfase_m))
                    for dt_e in divs.index
                ],
                index=divs.index,
            )
            df_div_pay = pd.DataFrame({"val": divs.values, "pay_year": [d.year for d in pay_dates_s]})
            df_div_pay = df_div_pay[df_div_pay["pay_year"] <= año_actual]
            divs_anual_real = df_div_pay.groupby("pay_year")["val"].sum().sort_index()
            conteo_anual = df_div_pay.groupby("pay_year")["val"].count()
            divs_anual_real = divs_anual_real[divs_anual_real > 0]

            if año_actual in divs_anual_real.index and pagos_año and int(conteo_anual.get(año_actual, 0)) < int(pagos_año):
                if forward_div > float(divs_anual_real.loc[año_actual]):
                    divs_anual_real.loc[año_actual] = forward_div
            elif año_actual not in divs_anual_real.index and forward_div > 0:
                divs_anual_real.loc[año_actual] = forward_div
            divs_anual_real = divs_anual_real.sort_index()

        precios_cierre_anual = hist_full["Close"].groupby(hist_full.index.year).last()

        # ======================================================================
        # PESTAÑA 1: DIVIDENDOS (TradingView + crecimiento anual mejorado)
        # ======================================================================
        if tab_div_m == "💰 Dividendos":
            mk1, mk2, mk3, mk4 = st.columns(4)
            with mk1:
                st.markdown(f"<div class='tv-panel' style='padding:10px 14px;'><div style='color:#868993; font-size:0.78rem;'>Última fecha exdividendo</div><div style='color:#fff; font-size:1.25rem; font-weight:800; margin-top:3px;'>{_fmt_f_es(ex_div_dt_obj)}</div></div>", unsafe_allow_html=True)
            with mk2:
                st.markdown(f"<div class='tv-panel' style='padding:10px 14px;'><div style='color:#868993; font-size:0.78rem;'>Última fecha de pago</div><div style='color:#fff; font-size:1.25rem; font-weight:800; margin-top:3px;'>{_fmt_f_es(pay_div_dt_obj)}</div></div>", unsafe_allow_html=True)
            with mk3:
                st.markdown(f"<div class='tv-panel' style='padding:10px 14px;'><div style='color:#868993; font-size:0.78rem;'>Importe del último dividendo</div><div style='color:#fff; font-size:1.25rem; font-weight:800; margin-top:3px;'>{f_num(ult_div_real, 3)} <span style='font-size:0.82rem; color:#868993;'>{currency}</span></div></div>", unsafe_allow_html=True)
            with mk4:
                st.markdown(f"<div class='tv-panel' style='padding:10px 14px;'><div style='color:#868993; font-size:0.78rem;'>Rentabilidad por dividendo TTM</div><div style='color:#38bdf8; font-size:1.25rem; font-weight:800; margin-top:3px;'>{f_num(yield_actual, 2, '%') if tiene_weiss else 'N/D'}</div></div>", unsafe_allow_html=True)

            if divs_anual_real.empty:
                st.info("Esta empresa no tiene historial de dividendos registrado en Yahoo Finance.")
                return

            divs_show = divs_anual_real.tail(15) if len(divs_anual_real) > 15 else divs_anual_real
            eps_map = _cargar_eps_anual_tv(ticker_activo, es_uk)

            yrs_m = [int(y) for y in divs_show.index]
            x_lbls_m = [str(y) for y in yrs_m]
            x_pos_m = list(range(len(yrs_m)))
            dpa_vals = [float(divs_show.loc[y]) for y in yrs_m]
            yld_vals = [
                (float(divs_show.loc[y]) / float(precios_cierre_anual.loc[y]) * 100.0)
                if (y in precios_cierre_anual.index and float(precios_cierre_anual.loc[y]) > 0)
                else None
                for y in yrs_m
            ]
            yoy_vals = [None]
            for idx_y in range(1, len(dpa_vals)):
                prev_d = dpa_vals[idx_y - 1]
                v_yoy = ((dpa_vals[idx_y] - prev_d) / prev_d * 100.0) if prev_d > 0 else None
                if v_yoy is not None and abs(v_yoy) < 0.05:
                    v_yoy = 0.0
                yoy_vals.append(v_yoy)

            payout_vals = []
            for y, d_v in zip(yrs_m, dpa_vals):
                e_v = eps_map.get(y)
                if e_v is not None and e_v > 0:
                    payout_vals.append((d_v / (e_v * fx_fin_prc)) * 100.0)
                else:
                    payout_vals.append(None)

            fig_m = make_subplots(
                rows=2, cols=1,
                shared_xaxes=True,
                vertical_spacing=0.10,
                row_heights=[0.60, 0.40],
                specs=[[{"secondary_y": True}], [{"secondary_y": False}]],
                subplot_titles=("Dividendos por acción (FY) y Rentabilidad (%)", "Crecimiento anual del dividendo (%)"),
            )
            fig_m.add_trace(
                go.Bar(
                    x=x_pos_m, y=dpa_vals, name="Dividendos por acción (FY)",
                    customdata=x_lbls_m,
                    marker_color="#3b82f6", width=0.45,
                    text=[f_num(v, 2) for v in dpa_vals],
                    textposition="outside",
                    textfont=dict(color="#cbd5e1", size=10.5),
                    hovertemplate=f"<b>%{{customdata}}</b><br>DPA: %{{y:.3f}} {currency}<extra></extra>",
                ),
                row=1, col=1, secondary_y=True,
            )
            fig_m.add_trace(
                go.Scatter(
                    x=x_pos_m, y=yld_vals, name="Rentabilidad por dividendo (FY) %",
                    customdata=x_lbls_m,
                    mode="lines+markers",
                    line=dict(color="#38bdf8", width=2.2),
                    marker=dict(size=6, color="#38bdf8"),
                    hovertemplate="<b>%{customdata}</b><br>Yield: %{y:.2f} %<extra></extra>",
                ),
                row=1, col=1, secondary_y=False,
            )

            yoy_num = [v if v is not None else 0.0 for v in yoy_vals]
            yoy_cols = [
                "#21c354" if (v is not None and v > 0.1) else ("#ef5350" if (v is not None and v < -0.1) else "#6b7280")
                for v in yoy_vals
            ]
            yoy_txts = [f_num(v, 1, "%", signo_pos=(v > 0.05)) if v is not None else "" for v in yoy_vals]

            fig_m.add_hline(y=0, line_color="rgba(255,255,255,0.18)", line_width=1, row=2, col=1)
            fig_m.add_trace(
                go.Bar(
                    x=x_pos_m, y=yoy_num, name="Crecimiento anual (%)",
                    customdata=x_lbls_m,
                    marker_color=yoy_cols, width=0.45,
                    text=yoy_txts,
                    textposition="outside",
                    textfont=dict(size=10.5, color="#e2e8f0"),
                    hovertemplate="<b>%{customdata}</b><br>Variación anual: %{y:+.2f} %<extra></extra>",
                ),
                row=2, col=1,
            )
            if dgr_5y is not None:
                fig_m.add_hline(
                    y=dgr_5y, line_dash="dot", line_color="#faca2b", line_width=1.4,
                    annotation_text=f"DGR 5A: {f_num(dgr_5y, 1, '%', signo_pos=True)}",
                    annotation_position="top left",
                    annotation_font=dict(color="#faca2b", size=10.5),
                    row=2, col=1,
                )

            fig_m.update_layout(
                template="plotly_dark",
                paper_bgcolor="#131722",
                plot_bgcolor="#131722",
                height=440,
                margin=dict(l=12, r=14, t=34, b=10),
                legend=dict(orientation="h", yanchor="bottom", y=1.04, xanchor="center", x=0.5, font=dict(color="#b2b5be", size=11)),
                hovermode="x unified",
            )
            fig_m.update_annotations(font=dict(color="#c8cdd4", size=12))
            fig_m.update_xaxes(
                tickmode="array", tickvals=x_pos_m, ticktext=x_lbls_m,
                range=[-0.6, len(x_pos_m) - 0.4], showgrid=False,
            )
            fig_m.update_yaxes(title_text="", ticksuffix=" %", gridcolor="rgba(42,46,57,0.45)", row=1, col=1, secondary_y=False)
            fig_m.update_yaxes(title_text="", showgrid=False, row=1, col=1, secondary_y=True)
            fig_m.update_yaxes(title_text="", ticksuffix=" %", gridcolor="rgba(42,46,57,0.45)", row=2, col=1)
            st.plotly_chart(fig_m, use_container_width=True, config={"displayModeBar": False})

            st.markdown(f"<div style='font-size:0.86rem; font-weight:700; color:#e2e8f0; margin:6px 0 6px 0;'>Métricas <span style='color:#868993; font-weight:500;'>· Divisa: {currency}</span></div>", unsafe_allow_html=True)
            fila_dpa = {"Métrica": "Dividendos por acción (FY)"}
            fila_crec = {"Métrica": "Crecimiento anual (%)"}
            fila_yld = {"Métrica": "Rentabilidad por dividendo (FY) %"}
            fila_pay = {"Métrica": "Ratio de reparto (FY) %"}
            for y_s, d_v, c_v, yl_v, p_v in zip(x_lbls_m, dpa_vals, yoy_vals, yld_vals, payout_vals):
                fila_dpa[y_s] = f_num(d_v, 2)
                fila_crec[y_s] = f_num(c_v, 1, "%", signo_pos=(c_v > 0.05)) if c_v is not None else "—"
                fila_yld[y_s] = f_num(yl_v, 2, "%") if yl_v is not None else "—"
                fila_pay[y_s] = f_num(p_v, 1, "%") if p_v is not None else "—"

            df_met_m = pd.DataFrame([fila_dpa, fila_crec, fila_yld, fila_pay])
            sty_met = _estilizar_tabla_evolucion(
                df_met_m,
                [dpa_vals, yoy_vals, yld_vals, payout_vals],
                x_lbls_m,
                ["up_good", "sign", "neutral", "payout_bpa"],
            )
            st.dataframe(sty_met, use_container_width=True, hide_index=True, height=180)

            st.markdown("<div style='font-size:0.86rem; font-weight:700; color:#e2e8f0; margin:12px 0 6px 0;'>Historial de reparto de dividendos</div>", unsafe_allow_html=True)
            desfase_m = _desfase_pago_tv(ticker_activo)
            freq_lbl_map = {1: "Anual", 2: "Semestral", 4: "Trimestral", 12: "Mensual"}
            freq_txt = freq_lbl_map.get(int(pagos_año), f"{int(pagos_año)}/año" if pagos_año else "Otro")

            divs_desc = divs.sort_index(ascending=False)
            hist_rows = []
            for dt_ex, cant_v in divs_desc.head(40).items():
                if ex_div_dt_obj is not None and pay_div_dt_obj is not None and abs((dt_ex - ex_div_dt_obj).days) <= 4:
                    dt_pay = pay_div_dt_obj
                else:
                    dt_pay = dt_ex + pd.Timedelta(days=desfase_m)

                var_txt = "—"
                ventana_ant = divs[(divs.index >= dt_ex - pd.Timedelta(days=395)) & (divs.index <= dt_ex - pd.Timedelta(days=335))]
                if not ventana_ant.empty and float(ventana_ant.iloc[-1]) > 0:
                    v_ant = float(ventana_ant.iloc[-1])
                    var_pct = ((float(cant_v) - v_ant) / v_ant) * 100.0
                    if abs(var_pct) < 0.05:
                        var_txt = "0,0%"
                    else:
                        var_txt = f_num(var_pct, 1, "%", signo_pos=(var_pct > 0.05))

                hist_rows.append({
                    "Fecha exdividendo": _fmt_f_es(dt_ex),
                    "Fecha de pago (est.)": _fmt_f_es(dt_pay),
                    "Cantidad": f_num(float(cant_v), 3, f" {currency}"),
                    "Var. YoY": var_txt,
                    "Frecuencia": freq_txt,
                })

            def _estilo_yoy_hd(val):
                s = str(val)
                if s.startswith("+") and s.endswith("%"):
                    return "color: #21c354; font-weight: 600;"
                if s.startswith("-") and s.endswith("%"):
                    return "color: #ff4b4b; font-weight: 600;"
                return ""

            df_hist_div = pd.DataFrame(hist_rows)
            sty_hd = df_hist_div.style
            sty_hd = sty_hd.map(_estilo_yoy_hd, subset=["Var. YoY"]) if hasattr(sty_hd, "map") else sty_hd.applymap(_estilo_yoy_hd, subset=["Var. YoY"])
            st.dataframe(sty_hd, use_container_width=True, hide_index=True, height=320)

        # ======================================================================
        # PESTAÑA 2: CALIDAD GERALDINE WEISS (6 criterios Blue-Chip + evolución)
        # ======================================================================
        elif tab_div_m == "💎 Calidad Geraldine Weiss":
            df_ia = estados_fin["inc_a"]
            df_bs = estados_fin["bs_a"]

            s_rv = _fila_fin_tv(df_ia, ("Total Revenue", "Operating Revenue", "Revenue"))
            s_op = _fila_fin_tv(df_ia, ("Operating Income", "EBIT"))
            s_eb = _fila_fin_tv(df_ia, ("EBITDA", "Normalized EBITDA"))
            s_ni = _fila_fin_tv(df_ia, ("Net Income", "Net Income Common Stockholders", "Net Income Continuous Operations"))
            s_int = _fila_fin_tv(df_ia, ("Interest Expense", "Interest Expense Non Operating"))
            s_sh = _fila_fin_tv(df_ia, ("Diluted Average Shares", "Basic Average Shares"))
            s_eps = _fila_fin_tv(df_ia, ("Diluted EPS", "Basic EPS"))

            s_cash = _fila_fin_tv(df_bs, ("Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"))
            s_dtot = _fila_fin_tv(df_bs, ("Total Debt",))
            s_dlp = _fila_fin_tv(df_bs, ("Long Term Debt", "Long Term Debt And Capital Lease Obligation"))
            s_eq = _fila_fin_tv(df_bs, ("Stockholders Equity", "Common Stock Equity", "Total Equity Gross Minority Interest"))
            s_ca = _fila_fin_tv(df_bs, ("Current Assets", "Total Current Assets"))
            s_cl = _fila_fin_tv(df_bs, ("Current Liabilities", "Total Current Liabilities"))

            # Años disponibles en estados financieros (orden cronológico ascendente)
            anios_w_set = set()
            for df_tmp in (df_ia, df_bs):
                if df_tmp is not None and not df_tmp.empty:
                    for c in df_tmp.columns:
                        anios_w_set.add(pd.Timestamp(c).year)
            anios_w = sorted(anios_w_set)[-5:]

            def _val_anio(ser, yr_obj):
                if ser is None or ser.empty:
                    return None
                for c_dt, v in ser.items():
                    if pd.Timestamp(c_dt).year == yr_obj and pd.notna(v):
                        vf = float(v)
                        if np.isfinite(vf):
                            return vf
                return None

            sh_info = _safe("sharesOutstanding", 0.0)
            es_fin_w = "financial" in sec_p_l
            lim_deuda_eb_v = 6.0 if es_reit_p else (4.5 if "utilit" in sec_p_l else 2.5)
            lim_deuda_eb_a = 8.0 if es_reit_p else (6.0 if "utilit" in sec_p_l else 3.8)
            lim_deuda_cap_v = 65.0 if es_util_o_reit_p else 50.0

            # Construir series anuales para gráficos y tabla corroboradora
            w_eps, w_dpa, w_pay, w_mop, w_roic, w_deb_eb, w_dlp_cap, w_cr, w_cob = [], [], [], [], [], [], [], [], []
            for yr in anios_w:
                rv_y = _val_anio(s_rv, yr)
                op_y = _val_anio(s_op, yr)
                eb_y = _val_anio(s_eb, yr)
                ni_y = _val_anio(s_ni, yr)
                int_y = abs(_val_anio(s_int, yr)) if _val_anio(s_int, yr) is not None else None
                sh_y = _val_anio(s_sh, yr) or (sh_info if sh_info > 0 else None)
                ep_y = _val_anio(s_eps, yr)
                if ep_y is not None and es_uk and abs(ep_y) > 50:
                    ep_y = ep_y / 100.0
                if ep_y is None and ni_y is not None and sh_y and sh_y > 0:
                    ep_y = ni_y / sh_y
                ep_prc = (ep_y * fx_fin_prc) if ep_y is not None else None

                dpa_y = float(divs_anual_real.loc[yr]) if yr in divs_anual_real.index else None
                pay_y = (dpa_y / ep_prc * 100.0) if (dpa_y is not None and ep_prc is not None and ep_prc > 0) else None
                mop_y = (op_y / rv_y * 100.0) if (op_y is not None and rv_y and rv_y > 0) else None

                cs_y = _val_anio(s_cash, yr) or 0.0
                dt_y = _val_anio(s_dtot, yr)
                dlp_y = _val_anio(s_dlp, yr)
                eq_y = _val_anio(s_eq, yr)
                ca_y = _val_anio(s_ca, yr)
                cl_y = _val_anio(s_cl, yr)

                dn_y = (dt_y - cs_y) if dt_y is not None else None
                deb_eb_y = (dn_y / eb_y) if (dn_y is not None and eb_y is not None and eb_y > 0) else None
                dlp_cap_y = (dlp_y / (dlp_y + eq_y) * 100.0) if (dlp_y is not None and eq_y is not None and (dlp_y + eq_y) > 0) else None
                cr_y = (ca_y / cl_y) if (ca_y is not None and cl_y is not None and cl_y > 0) else None
                cob_y = (op_y / int_y) if (op_y is not None and int_y is not None and int_y > 0) else None

                roic_y = None
                if es_fin_w:
                    if ni_y is not None and eq_y is not None and eq_y > 0:
                        roic_y = (ni_y / eq_y) * 100.0
                else:
                    if op_y is not None and dt_y is not None and eq_y is not None:
                        inv_c = (dt_y + max(0.0, eq_y)) - cs_y
                        if inv_c > 0:
                            roic_y = ((op_y * 0.79) / inv_c) * 100.0

                w_eps.append(ep_prc)
                w_dpa.append(dpa_y)
                w_pay.append(pay_y)
                w_mop.append(mop_y)
                w_roic.append(roic_y)
                w_deb_eb.append(deb_eb_y)
                w_dlp_cap.append(dlp_cap_y)
                w_cr.append(cr_y)
                w_cob.append(cob_y)

            # Evaluación de los 6 criterios clásicos Blue-Chip de Geraldine Weiss
            anios_pagando = len(divs_anual_real)
            # Racha sin recortes (tolerancia -1% por redondeo/divisa) y subidas en últimos 12 años
            racha_w = 0
            if len(divs_anual_real) >= 1:
                vals_da = list(divs_anual_real.values)
                racha_w = 1
                for i_d in range(len(vals_da) - 1, 0, -1):
                    if vals_da[i_d] >= vals_da[i_d - 1] * 0.99:
                        racha_w += 1
                    else:
                        break
            subidas_12a = 0
            da_12 = divs_anual_real.tail(13)
            if len(da_12) >= 2:
                arr_12 = list(da_12.values)
                subidas_12a = sum(1 for i_d in range(1, len(arr_12)) if arr_12[i_d] > arr_12[i_d - 1] * 1.005)

            ult_deb_eb = next((v for v in reversed(w_deb_eb) if v is not None), None)
            ult_dlp_cap = next((v for v in reversed(w_dlp_cap) if v is not None), None)
            ult_cr = next((v for v in reversed(w_cr) if v is not None), _safe("currentRatio", 0.0) or None)
            ult_cob = next((v for v in reversed(w_cob) if v is not None), None)
            ult_roic = next((v for v in reversed(w_roic) if v is not None), None)
            eps_validos = [v for v in w_eps if v is not None]
            crec_eps_ok = (len(eps_validos) >= 2 and eps_validos[-1] > eps_validos[0] and all(v > 0 for v in eps_validos[-3:]))
            eps_positivo = (len(eps_validos) >= 1 and eps_validos[-1] > 0)
            mcap_v = _safe("marketCap", 0.0)
            inst_pct = _safe("heldPercentInstitutions", 0.0) * 100.0

            def _eval_crit(ok_v: bool, warn_v: bool):
                if ok_v:
                    return "✅", "#21c354", 1.0
                if warn_v:
                    return "⚠️", "#faca2b", 0.5
                return "❌", "#ff4b4b", 0.0

            c1_ic, c1_col, c1_pt = _eval_crit(anios_pagando >= 15 and racha_w >= 10 and subidas_12a >= 5, anios_pagando >= 8 and subidas_12a >= 4)
            c2_ic, c2_col, c2_pt = _eval_crit(0 < payout_pct <= lim_pay_verde and (dgr_5y or 0) >= 3.0, 0 < payout_pct <= lim_pay_amarillo and (dgr_5y or 0) > 0)
            if es_fin_w:
                c3_ic, c3_col, c3_pt = _eval_crit((ult_roic or 0) >= 12.0, (ult_roic or 0) >= 8.0)
                c3_val = f"ROE {f_num(ult_roic, 1, '%') if ult_roic is not None else 'N/D'}"
                c3_meta = "Financiera · ROE ≥ 12%"
            else:
                bal_ok = (ult_deb_eb is not None and ult_deb_eb <= lim_deuda_eb_v) or (ult_dlp_cap is not None and ult_dlp_cap <= lim_deuda_cap_v)
                bal_warn = (ult_deb_eb is not None and ult_deb_eb <= lim_deuda_eb_a) or (ult_cr is not None and ult_cr >= 1.0)
                c3_ic, c3_col, c3_pt = _eval_crit(bal_ok and (ult_cr is None or ult_cr >= 1.0), bal_warn)
                c3_val = f"DN/EBITDA {f_num(ult_deb_eb, 2, 'x') if ult_deb_eb is not None else 'N/D'} · Liq. {f_num(ult_cr, 2, 'x') if ult_cr is not None else 'N/D'}"
                c3_meta = f"Meta Weiss: ≤{f_num(lim_deuda_eb_v, 1)}x · Liq. ≥1,5x"
            c4_ic, c4_col, c4_pt = _eval_crit(crec_eps_ok and (ult_roic is None or ult_roic >= 10.0), eps_positivo)
            c5_ic, c5_col, c5_pt = _eval_crit(mcap_v >= 5e9 and (inst_pct >= 30.0 or sh_info >= 5e6), mcap_v >= 1e9)
            c6_ic, c6_col, c6_pt = _eval_crit(tiene_weiss and precio_actual <= precio_p90, tiene_weiss and precio_actual <= precio_justo)

            score_w = c1_pt + c2_pt + c3_pt + c4_pt + c5_pt + c6_pt
            if score_w >= 4.5:
                verd_w, col_vw = "BLUE-CHIP CALIDAD WEISS", "#21c354"
            elif score_w >= 3.0:
                verd_w, col_vw = "CALIDAD ACEPTABLE · REVISAR PUNTOS AMARILLOS", "#faca2b"
            else:
                verd_w, col_vw = "NO CUMPLE PERFIL BLUE-CHIP WEISS", "#ff4b4b"

            st.markdown(
                f"<div class='tv-panel' style='padding:10px 14px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;'>"
                f"<div><span style='color:#868993; font-size:0.78rem;'>Auditoría de Calidad Geraldine Weiss</span>"
                f"<div style='color:{col_vw}; font-size:1.05rem; font-weight:800; margin-top:2px;'>{verd_w}</div></div>"
                f"<div style='text-align:right;'><span style='color:{col_vw}; font-size:1.35rem; font-weight:800;'>{f_num(score_w, 1)} / 6,0</span>"
                f"<div style='color:#868993; font-size:0.74rem;'>criterios Blue-Chip</div></div></div>",
                unsafe_allow_html=True,
            )

            criterios_w = [
                ("1. Historial Weiss", c1_ic, c1_col, f"{racha_w}A sin recortes · {subidas_12a} subidas/12A", f"Pagando {anios_pagando}A · Meta ≥5 subidas/12A"),
                ("2. Payout BPA & DGR", c2_ic, c2_col, f"Payout {f_num(payout_pct, 1, '%') if payout_pct > 0 else 'N/D'} · DGR5 {txt_dgr5}", f"Meta: Payout ≤{f_num(lim_pay_verde, 0)}% y DGR > 3%"),
                ("3. Solidez de Balance", c3_ic, c3_col, c3_val, c3_meta),
                ("4. Beneficios & Foso", c4_ic, c4_col, f"{'ROE' if es_fin_w else 'ROIC'} {f_num(ult_roic, 1, '%') if ult_roic is not None else 'N/D'} · BPA {'alcista' if crec_eps_ok else 'irregular'}", "Meta: BPA creciente y ROIC ≥ 10%"),
                ("5. Escala Blue-Chip", c5_ic, c5_col, f"Cap. {_fmt_compact_tv(mcap_v)} · Inst. {f_num(inst_pct, 0, '%') if inst_pct > 0 else 'N/D'}", "Meta Weiss: Cap. ≥5B · Inst. ≥30%"),
                ("6. Canal Weiss & Chowder", c6_ic, c6_col, f"{est_lbl} · Chowder {f_num(chowder_5y, 1) if chowder_5y is not None else 'N/D'}", f"Suelo P95: {f_num(precio_infra, 2, sym) if tiene_weiss else 'N/D'}"),
            ]
            for row_c in (criterios_w[:3], criterios_w[3:]):
                cc1, cc2, cc3 = st.columns(3)
                for col_w, (tit_c, ic_c, col_c, val_c, met_c) in zip((cc1, cc2, cc3), row_c):
                    with col_w:
                        st.markdown(
                            f"<div class='tv-panel' style='padding:9px 12px; min-height:82px;'>"
                            f"<div style='display:flex; justify-content:space-between; font-size:0.78rem; color:#b2b5be; font-weight:700;'><span>{tit_c}</span><span>{ic_c}</span></div>"
                            f"<div style='color:{col_c}; font-size:0.88rem; font-weight:700; margin-top:4px;'>{val_c}</div>"
                            f"<div style='color:#868993; font-size:0.72rem; margin-top:2px;'>{met_c}</div></div>",
                            unsafe_allow_html=True,
                        )

            if anios_w:
                x_lbls_w = [str(y) for y in anios_w]
                x_pos_w = list(range(len(anios_w)))

                def _rango_pad(vals_r, desde_cero=False, mult_sup=1.28):
                    ok = [float(v) for v in vals_r if v is not None and pd.notna(v) and np.isfinite(float(v))]
                    if not ok:
                        return None
                    mn, mx = min(ok), max(ok)
                    if desde_cero:
                        lo = min(0.0, mn * 1.15)
                        hi = max(0.1, mx * mult_sup)
                        return [lo, hi]
                    span = max(abs(mx - mn), abs(mx) * 0.15, 0.1)
                    return [mn - span * 0.35, mx + span * 0.35]

                gw1, gw2 = st.columns(2)
                with gw1:
                    st.markdown(f"<div style='font-size:0.82rem; font-weight:700; color:#cbd5e1; margin:4px 0 2px 2px;'>BPA vs Dividendo ({currency}) y Payout BPA (%)</div>", unsafe_allow_html=True)
                    fig_w1 = make_subplots(specs=[[{"secondary_y": True}]])
                    fig_w1.add_trace(
                        go.Bar(
                            x=x_pos_w, y=[v or 0.0 for v in w_eps], name="BPA",
                            customdata=x_lbls_w, marker_color="#3b82f6", width=0.26,
                            text=[f_num(v, 2) if v is not None else "" for v in w_eps],
                            textposition="outside", textfont=dict(size=9.5, color="#93c5fd"),
                            hovertemplate=f"<b>%{{customdata}}</b><br>BPA: %{{y:.2f}} {currency}<extra></extra>",
                        ),
                        secondary_y=False,
                    )
                    fig_w1.add_trace(
                        go.Bar(
                            x=x_pos_w, y=[v or 0.0 for v in w_dpa], name="DPA",
                            customdata=x_lbls_w, marker_color="#21c354", width=0.26,
                            text=[f_num(v, 2) if v is not None else "" for v in w_dpa],
                            textposition="outside", textfont=dict(size=9.5, color="#86efac"),
                            hovertemplate=f"<b>%{{customdata}}</b><br>DPA: %{{y:.2f}} {currency}<extra></extra>",
                        ),
                        secondary_y=False,
                    )
                    fig_w1.add_trace(
                        go.Scatter(
                            x=x_pos_w, y=w_pay, name="Payout BPA %",
                            customdata=x_lbls_w, mode="lines+markers",
                            line=dict(color="#f97316", width=2.0),
                            marker=dict(size=6, color="#131722", line=dict(color="#f97316", width=2)),
                            hovertemplate="<b>%{customdata}</b><br>Payout BPA: %{y:.1f}%<extra></extra>",
                        ),
                        secondary_y=True,
                    )
                    fig_w1.update_layout(
                        template="plotly_dark", paper_bgcolor="#161a25", plot_bgcolor="#161a25",
                        barmode="group", bargap=0.42, bargroupgap=0.16, height=265,
                        margin=dict(l=8, r=8, t=12, b=36),
                        legend=dict(orientation="h", yanchor="top", y=-0.16, xanchor="center", x=0.5, font=dict(size=10, color="#b2b5be")),
                        hovermode="x unified",
                    )
                    fig_w1.update_xaxes(tickmode="array", tickvals=x_pos_w, ticktext=x_lbls_w, range=[-0.55, len(x_pos_w) - 0.45], showgrid=False, tickfont=dict(size=10.5, color="#cbd5e1"))
                    fig_w1.update_yaxes(range=_rango_pad(w_eps + w_dpa, desde_cero=True, mult_sup=1.32), gridcolor="rgba(255,255,255,0.06)", griddash="dot", tickfont=dict(size=10, color="#9ca3af"), secondary_y=False)
                    fig_w1.update_yaxes(range=_rango_pad(w_pay, desde_cero=False), ticksuffix="%", showgrid=False, tickfont=dict(size=10, color="#f97316"), secondary_y=True)
                    st.plotly_chart(fig_w1, use_container_width=True, config={"displayModeBar": False})

                with gw2:
                    st.markdown("<div style='font-size:0.82rem; font-weight:700; color:#cbd5e1; margin:4px 0 2px 2px;'>Solvencia: Deuda Neta / EBITDA (x) y Liquidez CP</div>", unsafe_allow_html=True)
                    fig_w2 = make_subplots(specs=[[{"secondary_y": True}]])
                    deb_cols = [("#21c354" if (v is not None and v <= lim_deuda_eb_v) else ("#faca2b" if (v is not None and v <= lim_deuda_eb_a) else "#ff4b4b")) for v in w_deb_eb]
                    fig_w2.add_trace(
                        go.Bar(
                            x=x_pos_w, y=[v if v is not None else 0.0 for v in w_deb_eb], name="DN/EBITDA",
                            customdata=x_lbls_w, marker_color=deb_cols, width=0.34,
                            text=[f_num(v, 2, "x") if v is not None else "" for v in w_deb_eb],
                            textposition="outside", textfont=dict(size=9.5, color="#e2e8f0"),
                            hovertemplate="<b>%{customdata}</b><br>Deuda Neta/EBITDA: %{y:.2f}x<extra></extra>",
                        ),
                        secondary_y=False,
                    )
                    fig_w2.add_hline(y=lim_deuda_eb_v, line_dash="dot", line_color="rgba(33,195,84,0.45)", line_width=1.2, secondary_y=False)
                    fig_w2.add_trace(
                        go.Scatter(
                            x=x_pos_w, y=w_cr, name="Liquidez CP",
                            customdata=x_lbls_w, mode="lines+markers",
                            line=dict(color="#38bdf8", width=2.0),
                            marker=dict(size=6, color="#131722", line=dict(color="#38bdf8", width=2)),
                            hovertemplate="<b>%{customdata}</b><br>Ratio Corriente: %{y:.2f}x<extra></extra>",
                        ),
                        secondary_y=True,
                    )
                    fig_w2.update_layout(
                        template="plotly_dark", paper_bgcolor="#161a25", plot_bgcolor="#161a25",
                        height=265, margin=dict(l=8, r=8, t=12, b=36),
                        legend=dict(orientation="h", yanchor="top", y=-0.16, xanchor="center", x=0.5, font=dict(size=10, color="#b2b5be")),
                        hovermode="x unified",
                    )
                    fig_w2.update_xaxes(tickmode="array", tickvals=x_pos_w, ticktext=x_lbls_w, range=[-0.55, len(x_pos_w) - 0.45], showgrid=False, tickfont=dict(size=10.5, color="#cbd5e1"))
                    fig_w2.update_yaxes(range=_rango_pad(w_deb_eb + [lim_deuda_eb_v], desde_cero=True, mult_sup=1.32), ticksuffix="x", gridcolor="rgba(255,255,255,0.06)", griddash="dot", tickfont=dict(size=10, color="#9ca3af"), secondary_y=False)
                    fig_w2.update_yaxes(range=_rango_pad(w_cr, desde_cero=False), ticksuffix="x", showgrid=False, tickfont=dict(size=10, color="#38bdf8"), secondary_y=True)
                    st.plotly_chart(fig_w2, use_container_width=True, config={"displayModeBar": False})

                # Tabla corroboradora de calidad Weiss (semáforo bueno/aceptable/malo en ratios, solo color de texto)
                st.markdown(
                    f"<div style='font-size:0.84rem; font-weight:700; color:#e2e8f0; margin:6px 0 4px 0;'>"
                    f"Datos históricos que corroboran la calidad Weiss <span style='color:#868993; font-weight:500;'>· </span>"
                    f"<span style='color:#21c354; font-weight:500;'>■ Bueno / Óptimo</span> "
                    f"<span style='color:#faca2b; font-weight:500;'>■ Aceptable</span> "
                    f"<span style='color:#ff4b4b; font-weight:500;'>■ Alerta / Malo</span></div>",
                    unsafe_allow_html=True,
                )
                lim_cob_v = 3.2 if es_reit_p else 6.0
                lim_cob_a = 1.8 if es_reit_p else 2.8
                lim_roic_v = 12.0 if es_fin_w else 14.0
                filas_w, raw_w, modos_w = [], [], []
                for lbl_w, arr_w, fmt_w, md_w in (
                    (f"BPA diluido ({currency})", w_eps, "dec2", "up_good"),
                    (f"Dividendo por acción ({currency})", w_dpa, "dec2", "up_good"),
                    ("Payout sobre BPA (%)", w_pay, "pct1", "payout_bpa"),
                    ("Margen operativo (%)", w_mop, "pct1", ("sem_high", 18.0, 10.0)),
                    ("ROE (%)" if es_fin_w else "ROIC estimado (%)", w_roic, "pct1", ("sem_high", lim_roic_v, 8.0)),
                    ("Deuda Neta / EBITDA (x)", w_deb_eb, "x2", ("sem_low", lim_deuda_eb_v, lim_deuda_eb_a)),
                    ("Deuda LP / Capitalización (%)", w_dlp_cap, "pct1", ("sem_low", lim_deuda_cap_v, lim_deuda_cap_v + 15.0)),
                    ("Ratio Corriente (Liquidez CP)", w_cr, "x2", ("sem_high", 1.5, 1.0)),
                    ("Cobertura de Intereses (x)", w_cob, "x1", ("sem_high", lim_cob_v, lim_cob_a)),
                ):
                    if not any(v is not None for v in arr_w):
                        continue
                    fl = {"Métrica": lbl_w}
                    for y_s, v in zip(x_lbls_w, arr_w):
                        if v is None:
                            fl[y_s] = "—"
                        elif fmt_w == "pct1":
                            fl[y_s] = f_num(v, 1, "%")
                        elif fmt_w == "x2":
                            fl[y_s] = f_num(v, 2, "x")
                        elif fmt_w == "x1":
                            fl[y_s] = f_num(v, 1, "x")
                        else:
                            fl[y_s] = f_num(v, 2)
                    filas_w.append(fl)
                    raw_w.append(arr_w)
                    modos_w.append(md_w)
                if filas_w:
                    sty_w = _estilizar_tabla_evolucion(pd.DataFrame(filas_w), raw_w, x_lbls_w, modos_w)
                    st.dataframe(sty_w, use_container_width=True, hide_index=True, height=min(360, 42 + 35 * len(filas_w)))
            else:
                st.info("No hay suficientes estados financieros anuales en Yahoo Finance para mostrar la evolución histórica de calidad Weiss.")

        # ======================================================================
        # PESTAÑA 3: VALORACIÓN FCF (DGI MODERNO — evolución y múltiplos de caja)
        # ======================================================================
        elif tab_div_m == "💧 Valoración FCF (DGI Moderno)":
            df_cf = estados_fin["cf_a"]
            df_ia = estados_fin["inc_a"]
            df_bs = estados_fin["bs_a"]

            s_ocf = _fila_fin_tv(df_cf, ("Operating Cash Flow", "Cash Flow From Continuing Operating Activities"))
            s_cap = _fila_fin_tv(df_cf, ("Capital Expenditure", "Purchase Of PPE"))
            s_fcf = _fila_fin_tv(df_cf, ("Free Cash Flow",))
            s_divp = _fila_fin_tv(df_cf, ("Cash Dividends Paid", "Common Stock Dividend Paid", "Payment Of Dividends"))
            s_rv = _fila_fin_tv(df_ia, ("Total Revenue", "Operating Revenue", "Revenue"))
            s_ni = _fila_fin_tv(df_ia, ("Net Income", "Net Income Common Stockholders", "Net Income Continuous Operations"))
            s_sh = _fila_fin_tv(df_ia, ("Diluted Average Shares", "Basic Average Shares"))
            s_cash = _fila_fin_tv(df_bs, ("Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"))
            s_dtot = _fila_fin_tv(df_bs, ("Total Debt",))

            if s_ocf is None or s_ocf.dropna().empty:
                st.info("No hay datos de flujo de caja en Yahoo Finance para auditar el FCF de esta empresa.")
                return

            cols_f = sorted([c for c in df_cf.columns if pd.notna(s_ocf.get(c))], key=lambda c: pd.Timestamp(c))[-5:]
            anios_f = [pd.Timestamp(c).year for c in cols_f]
            x_lbls_f = [str(y) for y in anios_f]
            x_pos_f = list(range(len(anios_f)))
            sh_info = _safe("sharesOutstanding", 0.0)

            def _val_yr_f(ser, yr_obj):
                if ser is None or ser.empty:
                    return None
                for c_dt, v in ser.items():
                    if pd.Timestamp(c_dt).year == yr_obj and pd.notna(v):
                        vf = float(v)
                        if np.isfinite(vf):
                            return vf
                return None

            f_ocf, f_cap, f_fcf, f_fcf_ps, f_dpa, f_pfcf, f_cob_div = [], [], [], [], [], [], []
            f_marg, f_conv, f_cap_ocf, f_dn_fcf, f_sh, f_pfcf_mult, f_yield = [], [], [], [], [], [], []

            for c_dt, yr in zip(cols_f, anios_f):
                ocf_y = float(s_ocf.get(c_dt))
                cap_y = abs(float(s_cap.get(c_dt))) if (s_cap is not None and pd.notna(s_cap.get(c_dt))) else 0.0
                if es_reit_p:
                    fcf_y = ocf_y
                else:
                    fcf_y = float(s_fcf.get(c_dt)) if (s_fcf is not None and pd.notna(s_fcf.get(c_dt))) else (ocf_y - cap_y)
                divp_y = abs(float(s_divp.get(c_dt))) if (s_divp is not None and pd.notna(s_divp.get(c_dt))) else None
                sh_y = _val_yr_f(s_sh, yr) or (sh_info if sh_info > 0 else None)
                rv_y = _val_yr_f(s_rv, yr)
                ni_y = _val_yr_f(s_ni, yr)
                cs_y = _val_yr_f(s_cash, yr) or 0.0
                dt_y = _val_yr_f(s_dtot, yr)
                dn_y = (dt_y - cs_y) if dt_y is not None else None

                fcf_ps_y = ((fcf_y / sh_y) * fx_fin_prc) if (sh_y and sh_y > 0) else None
                dpa_y = float(divs_anual_real.loc[yr]) if yr in divs_anual_real.index else ((divp_y / sh_y * fx_fin_prc) if (divp_y and sh_y and sh_y > 0) else None)
                pfcf_y = (divp_y / fcf_y * 100.0) if (divp_y and divp_y > 0 and fcf_y > 0) else ((dpa_y / fcf_ps_y * 100.0) if (dpa_y and fcf_ps_y and fcf_ps_y > 0) else None)
                cob_d_y = (fcf_y / divp_y) if (divp_y and divp_y > 0 and fcf_y > 0) else ((fcf_ps_y / dpa_y) if (dpa_y and dpa_y > 0 and fcf_ps_y and fcf_ps_y > 0) else None)
                marg_y = (fcf_y / rv_y * 100.0) if (rv_y and rv_y > 0) else None
                conv_y = (ocf_y / ni_y * 100.0) if (ni_y and ni_y > 0) else None
                cap_ocf_y = (cap_y / ocf_y * 100.0) if (ocf_y > 0) else None
                dn_fcf_y = (dn_y / fcf_y) if (dn_y is not None and fcf_y > 0) else None

                prc_yr = float(precios_cierre_anual.loc[yr]) if yr in precios_cierre_anual.index else None
                mult_y = (prc_yr / fcf_ps_y) if (prc_yr and prc_yr > 0 and fcf_ps_y and fcf_ps_y > 0) else None
                fyld_y = (fcf_ps_y / prc_yr * 100.0) if (prc_yr and prc_yr > 0 and fcf_ps_y and fcf_ps_y > 0) else None

                f_ocf.append(ocf_y)
                f_cap.append(cap_y)
                f_fcf.append(fcf_y)
                f_fcf_ps.append(fcf_ps_y)
                f_dpa.append(dpa_y)
                f_pfcf.append(pfcf_y)
                f_cob_div.append(cob_d_y)
                f_marg.append(marg_y)
                f_conv.append(conv_y)
                f_cap_ocf.append(cap_ocf_y)
                f_dn_fcf.append(dn_fcf_y)
                f_sh.append(sh_y)
                f_pfcf_mult.append(mult_y)
                f_yield.append(fyld_y)

            # Métricas actuales sobre precio de HOY
            ult_fcf_ps = next((v for v in reversed(f_fcf_ps) if v is not None), None)
            pfcf_hoy = (precio_actual / ult_fcf_ps) if (ult_fcf_ps and ult_fcf_ps > 0 and precio_actual > 0) else None
            fyld_hoy = (ult_fcf_ps / precio_actual * 100.0) if (ult_fcf_ps and ult_fcf_ps > 0 and precio_actual > 0) else None
            ult_pfcf = payout_fcf_pct if (payout_fcf_pct is not None and payout_fcf_pct > 0) else next((v for v in reversed(f_pfcf) if v is not None), None)
            ult_conv = next((v for v in reversed(f_conv) if v is not None), None)
            ult_cob_d = next((v for v in reversed(f_cob_div) if v is not None), None)
            ult_marg = next((v for v in reversed(f_marg) if v is not None), None)
            ult_dn_fcf = next((v for v in reversed(f_dn_fcf) if v is not None), None)
            ult_cap_ocf = next((v for v in reversed(f_cap_ocf) if v is not None), None)

            # Crecimiento CAGR FCF/acción y recompras anualizadas
            fcf_ps_ok = [(y, v) for y, v in zip(anios_f, f_fcf_ps) if v is not None and v > 0]
            cagr_fcf_ps = None
            if len(fcf_ps_ok) >= 2:
                n_af = max(1, fcf_ps_ok[-1][0] - fcf_ps_ok[0][0])
                cagr_fcf_ps = (((fcf_ps_ok[-1][1] / fcf_ps_ok[0][1]) ** (1.0 / n_af)) - 1.0) * 100.0
            sh_ok = [(y, v) for y, v in zip(anios_f, f_sh) if v is not None and v > 0]
            recomp_anual = None
            if len(sh_ok) >= 2:
                n_as = max(1, sh_ok[-1][0] - sh_ok[0][0])
                # Positivo = recompras netas (bajan acciones); negativo = dilución
                recomp_anual = (1.0 - ((sh_ok[-1][1] / sh_ok[0][1]) ** (1.0 / n_as))) * 100.0

            etq_c = "OCF (FFO aprox.)" if es_reit_p else "FCF"
            lim_mult_v = 15.0 if es_reit_p else 18.0
            lim_mult_a = 20.0 if es_reit_p else 25.0
            c_k_pfcf = _color_payout_tv(ult_pfcf, es_fcf=True)
            c_k_fyld = "#21c354" if (fyld_hoy is not None and fyld_hoy >= max(5.0, yield_actual * 1.4)) else ("#faca2b" if (fyld_hoy is not None and fyld_hoy > yield_actual) else "#ff4b4b")
            c_k_mult = "#21c354" if (pfcf_hoy is not None and pfcf_hoy <= lim_mult_v) else ("#faca2b" if (pfcf_hoy is not None and pfcf_hoy <= lim_mult_a) else "#ff4b4b")
            c_k_conv = "#21c354" if (ult_conv is not None and ult_conv >= 95.0) else ("#faca2b" if (ult_conv is not None and ult_conv >= 80.0) else "#ff4b4b")

            # 4 KPIs superiores de valoración FCF DGI moderno
            fk1, fk2, fk3, fk4 = st.columns(4)
            with fk1:
                st.markdown(f"<div class='tv-panel' style='padding:10px 14px;'><div style='color:#868993; font-size:0.78rem;'>Payout {etq_c}</div><div style='color:{c_k_pfcf}; font-size:1.25rem; font-weight:800; margin-top:2px;'>{f_num(ult_pfcf, 1, '%') if ult_pfcf is not None else 'N/D'}</div><div style='color:#868993; font-size:0.72rem;'>Óptimo ≤{f_num(lim_fcf_verde, 0)}%</div></div>", unsafe_allow_html=True)
            with fk2:
                st.markdown(f"<div class='tv-panel' style='padding:10px 14px;'><div style='color:#868993; font-size:0.78rem;'>{etq_c} Yield (Hoy)</div><div style='color:{c_k_fyld}; font-size:1.25rem; font-weight:800; margin-top:2px;'>{f_num(fyld_hoy, 2, '%') if fyld_hoy is not None else 'N/D'}</div><div style='color:#868993; font-size:0.72rem;'>vs Div. Yield {f_num(yield_actual, 2, '%') if tiene_weiss else 'N/D'}</div></div>", unsafe_allow_html=True)
            with fk3:
                st.markdown(f"<div class='tv-panel' style='padding:10px 14px;'><div style='color:#868993; font-size:0.78rem;'>Precio / {etq_c} (Hoy)</div><div style='color:{c_k_mult}; font-size:1.25rem; font-weight:800; margin-top:2px;'>{f_num(pfcf_hoy, 1, 'x') if pfcf_hoy is not None else 'N/D'}</div><div style='color:#868993; font-size:0.72rem;'>Atractivo ≤{f_num(lim_mult_v, 0)}x</div></div>", unsafe_allow_html=True)
            with fk4:
                st.markdown(f"<div class='tv-panel' style='padding:10px 14px;'><div style='color:#868993; font-size:0.78rem;'>Conversión a Caja</div><div style='color:{c_k_conv}; font-size:1.25rem; font-weight:800; margin-top:2px;'>{f_num(ult_conv, 0, '%') if ult_conv is not None else 'N/D'}</div><div style='color:#868993; font-size:0.72rem;'>OCF / Bº Neto (≥95%)</div></div>", unsafe_allow_html=True)

            # 6 tarjetas compactas de criterios DGI modernos sobre FCF
            dgi_cards = [
                ("Cobertura Dividendo", f_num(ult_cob_d, 2, "x") if ult_cob_d is not None else "N/D", "#21c354" if (ult_cob_d or 0) >= 1.5 else ("#faca2b" if (ult_cob_d or 0) >= 1.1 else "#ff4b4b"), f"{etq_c} / Dividendos (≥1,5x)"),
                (f"Margen {etq_c}", f_num(ult_marg, 1, "%") if ult_marg is not None else "N/D", "#21c354" if (ult_marg or 0) >= 12.0 else ("#faca2b" if (ult_marg or 0) >= 6.0 else "#ff4b4b"), "Caja libre sobre ventas (≥12%)"),
                (f"Deuda Neta / {etq_c}", f_num(ult_dn_fcf, 1, " años") if ult_dn_fcf is not None else "N/D", "#21c354" if (ult_dn_fcf is not None and ult_dn_fcf <= 3.0) else ("#faca2b" if (ult_dn_fcf is not None and ult_dn_fcf <= 5.0) else "#ff4b4b"), "Años de caja para pagar deuda (≤3A)"),
                (f"Crecimiento {etq_c}/acc", f_num(cagr_fcf_ps, 1, "%/a", signo_pos=True) if cagr_fcf_ps is not None else "N/D", "#21c354" if (cagr_fcf_ps or 0) >= 5.0 else ("#faca2b" if (cagr_fcf_ps or 0) >= 0.0 else "#ff4b4b"), "CAGR histórico por acción (>5%)"),
                ("Recompras Netas", f_num(recomp_anual, 2, "%/a", signo_pos=True) if recomp_anual is not None else "N/D", "#21c354" if (recomp_anual or 0) >= 0.3 else ("#faca2b" if (recomp_anual or 0) >= -0.5 else "#ff4b4b"), "+ Recompras / − Dilución anual"),
                ("Intensidad CapEx", f_num(ult_cap_ocf, 1, "%") if ult_cap_ocf is not None else "N/D", "#21c354" if (ult_cap_ocf is not None and ult_cap_ocf <= 35.0) else ("#faca2b" if (ult_cap_ocf is not None and ult_cap_ocf <= 65.0) else "#ff4b4b"), "CapEx / OCF (≤35% ligero en capital)"),
            ]
            for row_d in (dgi_cards[:3], dgi_cards[3:]):
                dc1, dc2, dc3 = st.columns(3)
                for col_d, (tit_d, val_d, col_v, sub_d) in zip((dc1, dc2, dc3), row_d):
                    with col_d:
                        st.markdown(
                            f"<div class='tv-panel' style='padding:8px 12px;'>"
                            f"<div style='font-size:0.76rem; color:#868993;'>{tit_d}</div>"
                            f"<div style='color:{col_v}; font-size:1.0rem; font-weight:800; margin-top:2px;'>{val_d}</div>"
                            f"<div style='color:#6b7280; font-size:0.71rem;'>{sub_d}</div></div>",
                            unsafe_allow_html=True,
                        )

            # Dos gráficos limpios lado a lado (barras estilizadas con margen superior y leyendas separadas)
            def _rango_pad_f(vals_r, desde_cero=False, mult_sup=1.30):
                ok = [float(v) for v in vals_r if v is not None and pd.notna(v) and np.isfinite(float(v))]
                if not ok:
                    return None
                mn, mx = min(ok), max(ok)
                if desde_cero:
                    return [min(0.0, mn * 1.15), max(0.1, mx * mult_sup)]
                span = max(abs(mx - mn), abs(mx) * 0.15, 0.1)
                return [mn - span * 0.35, mx + span * 0.35]

            gf1, gf2 = st.columns(2)
            with gf1:
                st.markdown(f"<div style='font-size:0.82rem; font-weight:700; color:#cbd5e1; margin:4px 0 2px 2px;'>{etq_c}/acción vs Dividendo ({currency}) y Payout {etq_c} (%)</div>", unsafe_allow_html=True)
                fig_f1 = make_subplots(specs=[[{"secondary_y": True}]])
                fig_f1.add_trace(
                    go.Bar(
                        x=x_pos_f, y=[v or 0.0 for v in f_fcf_ps], name=f"{etq_c}/acc",
                        customdata=x_lbls_f, marker_color="#21c354", width=0.26,
                        text=[f_num(v, 2) if v is not None else "" for v in f_fcf_ps],
                        textposition="outside", textfont=dict(size=9.5, color="#86efac"),
                        hovertemplate=f"<b>%{{customdata}}</b><br>{etq_c}/acc: %{{y:.2f}} {currency}<extra></extra>",
                    ),
                    secondary_y=False,
                )
                fig_f1.add_trace(
                    go.Bar(
                        x=x_pos_f, y=[v or 0.0 for v in f_dpa], name="DPA",
                        customdata=x_lbls_f, marker_color="#3b82f6", width=0.26,
                        text=[f_num(v, 2) if v is not None else "" for v in f_dpa],
                        textposition="outside", textfont=dict(size=9.5, color="#93c5fd"),
                        hovertemplate=f"<b>%{{customdata}}</b><br>DPA: %{{y:.2f}} {currency}<extra></extra>",
                    ),
                    secondary_y=False,
                )
                fig_f1.add_trace(
                    go.Scatter(
                        x=x_pos_f, y=f_pfcf, name=f"Payout {etq_c} %",
                        customdata=x_lbls_f, mode="lines+markers",
                        line=dict(color="#f97316", width=2.0),
                        marker=dict(size=6, color="#131722", line=dict(color="#f97316", width=2)),
                        hovertemplate=f"<b>%{{customdata}}</b><br>Payout {etq_c}: %{{y:.1f}}%<extra></extra>",
                    ),
                    secondary_y=True,
                )
                fig_f1.update_layout(
                    template="plotly_dark", paper_bgcolor="#161a25", plot_bgcolor="#161a25",
                    barmode="group", bargap=0.42, bargroupgap=0.16, height=265,
                    margin=dict(l=8, r=8, t=12, b=36),
                    legend=dict(orientation="h", yanchor="top", y=-0.16, xanchor="center", x=0.5, font=dict(size=10, color="#b2b5be")),
                    hovermode="x unified",
                )
                fig_f1.update_xaxes(tickmode="array", tickvals=x_pos_f, ticktext=x_lbls_f, range=[-0.55, len(x_pos_f) - 0.45], showgrid=False, tickfont=dict(size=10.5, color="#cbd5e1"))
                fig_f1.update_yaxes(range=_rango_pad_f(f_fcf_ps + f_dpa, desde_cero=True, mult_sup=1.32), gridcolor="rgba(255,255,255,0.06)", griddash="dot", tickfont=dict(size=10, color="#9ca3af"), secondary_y=False)
                fig_f1.update_yaxes(range=_rango_pad_f(f_pfcf, desde_cero=False), ticksuffix="%", showgrid=False, tickfont=dict(size=10, color="#f97316"), secondary_y=True)
                st.plotly_chart(fig_f1, use_container_width=True, config={"displayModeBar": False})

            with gf2:
                st.markdown(f"<div style='font-size:0.82rem; font-weight:700; color:#cbd5e1; margin:4px 0 2px 2px;'>Valoración histórica: Precio / {etq_c} (x) y {etq_c} Yield (%)</div>", unsafe_allow_html=True)
                fig_f2 = make_subplots(specs=[[{"secondary_y": True}]])
                mult_cols = [("#21c354" if (v is not None and v <= lim_mult_v) else ("#faca2b" if (v is not None and v <= lim_mult_a) else "#ff4b4b")) for v in f_pfcf_mult]
                fig_f2.add_trace(
                    go.Bar(
                        x=x_pos_f, y=[v or 0.0 for v in f_pfcf_mult], name=f"P/{etq_c}",
                        customdata=x_lbls_f, marker_color=mult_cols, width=0.34,
                        text=[f_num(v, 1, "x") if v is not None else "" for v in f_pfcf_mult],
                        textposition="outside", textfont=dict(size=9.5, color="#e2e8f0"),
                        hovertemplate=f"<b>%{{customdata}}</b><br>P/{etq_c}: %{{y:.1f}}x<extra></extra>",
                    ),
                    secondary_y=False,
                )
                fig_f2.add_hline(y=lim_mult_v, line_dash="dot", line_color="rgba(33,195,84,0.45)", line_width=1.2, secondary_y=False)
                fig_f2.add_trace(
                    go.Scatter(
                        x=x_pos_f, y=f_yield, name=f"{etq_c} Yield %",
                        customdata=x_lbls_f, mode="lines+markers",
                        line=dict(color="#faca2b", width=2.0),
                        marker=dict(size=6, color="#131722", line=dict(color="#faca2b", width=2)),
                        hovertemplate=f"<b>%{{customdata}}</b><br>{etq_c} Yield: %{{y:.2f}}%<extra></extra>",
                    ),
                    secondary_y=True,
                )
                fig_f2.update_layout(
                    template="plotly_dark", paper_bgcolor="#161a25", plot_bgcolor="#161a25",
                    height=265, margin=dict(l=8, r=8, t=12, b=36),
                    legend=dict(orientation="h", yanchor="top", y=-0.16, xanchor="center", x=0.5, font=dict(size=10, color="#b2b5be")),
                    hovermode="x unified",
                )
                fig_f2.update_xaxes(tickmode="array", tickvals=x_pos_f, ticktext=x_lbls_f, range=[-0.55, len(x_pos_f) - 0.45], showgrid=False, tickfont=dict(size=10.5, color="#cbd5e1"))
                fig_f2.update_yaxes(range=_rango_pad_f(f_pfcf_mult + [lim_mult_v], desde_cero=True, mult_sup=1.32), ticksuffix="x", gridcolor="rgba(255,255,255,0.06)", griddash="dot", tickfont=dict(size=10, color="#9ca3af"), secondary_y=False)
                fig_f2.update_yaxes(range=_rango_pad_f(f_yield, desde_cero=False), ticksuffix="%", showgrid=False, tickfont=dict(size=10, color="#faca2b"), secondary_y=True)
                st.plotly_chart(fig_f2, use_container_width=True, config={"displayModeBar": False})

            # Tabla corroboradora de valoración FCF (semáforo bueno/aceptable/malo en ratios, solo color de texto)
            st.markdown(
                f"<div style='font-size:0.84rem; font-weight:700; color:#e2e8f0; margin:6px 0 4px 0;'>"
                f"Evolución histórica de métricas {etq_c} (DGI Moderno) <span style='color:#868993; font-weight:500;'>· </span>"
                f"<span style='color:#21c354; font-weight:500;'>■ Bueno / Óptimo</span> "
                f"<span style='color:#faca2b; font-weight:500;'>■ Aceptable</span> "
                f"<span style='color:#ff4b4b; font-weight:500;'>■ Alerta / Malo</span></div>",
                unsafe_allow_html=True,
            )
            filas_f, raw_f, modos_f = [], [], []
            for lbl_f, arr_f, fmt_f, md_f in (
                (f"{etq_c} Total ({fin_curr_lbl})", f_fcf, "comp", "up_good"),
                (f"{etq_c} por acción ({currency})", f_fcf_ps, "dec2", "up_good"),
                (f"Dividendo por acción ({currency})", f_dpa, "dec2", "up_good"),
                (f"Payout sobre {etq_c} (%)", f_pfcf, "pct1", "payout_fcf"),
                (f"Cobertura Dividendo ({etq_c}/Div)", f_cob_div, "x2", ("sem_high", 1.5, 1.1)),
                (f"Margen {etq_c} (%)", f_marg, "pct1", ("sem_high", 12.0, 6.0)),
                ("Conversión a Caja (OCF / Bº Neto)", f_conv, "pct0", ("sem_high", 95.0, 80.0)),
                ("Intensidad CapEx (CapEx / OCF)", f_cap_ocf, "pct1", ("sem_low", 35.0, 65.0)),
                (f"Deuda Neta / {etq_c} (años)", f_dn_fcf, "x1", ("sem_low", 3.0, 5.0)),
                ("Acciones diluidas (Recompras ↓)", f_sh, "comp", "down_good"),
                (f"Precio / {etq_c} (cierre año)", f_pfcf_mult, "x1", ("sem_low", lim_mult_v, lim_mult_a)),
                (f"{etq_c} Yield (cierre año)", f_yield, "pct2", ("sem_high", 5.0, 3.0)),
            ):
                if not any(v is not None for v in arr_f):
                    continue
                fl = {"Métrica": lbl_f}
                for y_s, v in zip(x_lbls_f, arr_f):
                    if v is None:
                        fl[y_s] = "—"
                    elif fmt_f == "comp":
                        fl[y_s] = _fmt_compact_tv(v)
                    elif fmt_f == "pct0":
                        fl[y_s] = f_num(v, 0, "%")
                    elif fmt_f == "pct1":
                        fl[y_s] = f_num(v, 1, "%")
                    elif fmt_f == "pct2":
                        fl[y_s] = f_num(v, 2, "%")
                    elif fmt_f == "x2":
                        fl[y_s] = f_num(v, 2, "x")
                    elif fmt_f == "x1":
                        fl[y_s] = f_num(v, 1, "x")
                    else:
                        fl[y_s] = f_num(v, 2)
                filas_f.append(fl)
                raw_f.append(arr_f)
                modos_f.append(md_f)
            if filas_f:
                sty_f = _estilizar_tabla_evolucion(pd.DataFrame(filas_f), raw_f, x_lbls_f, modos_f)
                st.dataframe(sty_f, use_container_width=True, hide_index=True, height=min(430, 42 + 35 * len(filas_f)))

    if st.button("Más información", use_container_width=True, key="btn_tv_mas_info_div"):
        _mostrar_modal_dividendos()

    # ==========================================================================
    # CUENTA DE RESULTADOS + MODAL INFORMACIÓN FINANCIERA + RENDIMIENTO
    # ==========================================================================

    @st.cache_data(ttl=86400, show_spinner=False)
    def _cargar_sec_ciks_tv() -> dict:
        try:
            headers = {"User-Agent": "GeraldineWeissDGI/1.0 (personal-research@example.com)"}
            resp = requests.get("https://www.sec.gov/files/company_tickers.json", headers=headers, timeout=10)
            if resp.status_code == 200:
                return {str(v["ticker"]).upper(): str(v["cik_str"]).zfill(10) for v in resp.json().values()}
        except Exception:
            pass
        return {}

    @st.cache_data(ttl=86400, show_spinner=False)
    def _cargar_segmentos_sec_tv(tk_sym: str) -> dict:
        """Extrae desglose anual Por fuente (segmentos/productos) y Por país desde los 10-K oficiales de SEC EDGAR (empresas EE. UU.)."""
        res = {"por_fuente": {}, "por_pais": {}, "total": {}, "anios": [], "fuente_ok": False, "pais_ok": False}
        tk_u = tk_sym.strip().upper()
        if "." in tk_u:
            return res

        ciks = _cargar_sec_ciks_tv()
        cik = ciks.get(tk_u) or ciks.get(tk_u.replace("-", "."))
        if not cik:
            return res

        headers = {"User-Agent": "GeraldineWeissDGI/1.0 (personal-research@example.com)"}
        REV_TAGS = {
            "RevenueFromContractWithCustomerExcludingAssessedTax",
            "RevenueFromContractWithCustomerIncludingAssessedTax",
            "Revenues",
            "SalesRevenueNet",
            "SalesRevenueGoodsNet",
            "SalesRevenueServicesNet",
            "RevenueForReportableSegments",
            "OperatingLeaseLeaseIncome",
        }
        EXCLUIR_SEG = ("aggregation", "reportablesegment", "elimination", "intersegment", "reconciling", "unallocated", "total", "corporateandotherelimination")
        US_SPLIT_KEYS = {"us", "united states", "u s", "non us", "non-us", "foreign", "international", "other countries", "rest of world", "outside united states", "outside us"}

        def _limpiar_miembro(m: str) -> str:
            m = m.split(":")[-1]
            for suf in ("Member", "Segment", "Domain", "Operating"):
                if m.endswith(suf) and len(m) > len(suf):
                    m = m[:-len(suf)]
            m = re.sub(r"([a-z])([A-Z])", r"\1 \2", m)
            m = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", m)
            m = m.replace("_", " ").strip()
            if m.upper() in ("US", "USA"):
                return "Estados Unidos"
            if m.lower() in ("non us", "non-us"):
                return "Internacional (Non-US)"
            return m

        try:
            sub = requests.get(f"https://data.sec.gov/submissions/CIK{cik}.json", headers=headers, timeout=10).json()
            recent = sub.get("filings", {}).get("recent", {})
            forms = recent.get("form", [])
            accs = recent.get("accessionNumber", [])
            fdates = recent.get("filingDate", [])

            # Tomar hasta 2 informes 10-K espaciados >= 2 años para obtener 5-6 años completos (p. ej. 2020-2025)
            elegidos = []
            ultimo_yr_f = None
            for form_i, acc_i, fdt_i in zip(forms, accs, fdates):
                if form_i != "10-K":
                    continue
                yr_f = int(str(fdt_i)[:4])
                if ultimo_yr_f is None or (ultimo_yr_f - yr_f) >= 2:
                    elegidos.append(acc_i.replace("-", ""))
                    ultimo_yr_f = yr_f
                if len(elegidos) >= 2:
                    break

            cik_int = str(int(cik))
            by_seg = defaultdict(dict)
            by_prod = defaultdict(dict)
            by_geo = defaultdict(dict)
            total_rev = {}

            # Procesar del más antiguo al más reciente para que prevalezcan cifras reexpresadas del último 10-K
            for acc in reversed(elegidos):
                try:
                    idx_j = requests.get(f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc}/index.json", headers=headers, timeout=10).json()
                    xml_name = next((it["name"] for it in idx_j.get("directory", {}).get("item", []) if str(it.get("name", "")).endswith("_htm.xml")), None)
                    if not xml_name:
                        continue
                    resp_x = requests.get(f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc}/{xml_name}", headers=headers, timeout=18)
                    if resp_x.status_code != 200:
                        continue
                    root = ET.fromstring(resp_x.content)

                    contexts = {}
                    for el in root:
                        if el.tag.split("}")[-1] != "context":
                            continue
                        cid = el.attrib.get("id")
                        s_dt = e_dt = None
                        dims = {}
                        for sub_el in el.iter():
                            st_t = sub_el.tag.split("}")[-1]
                            if st_t == "startDate":
                                s_dt = sub_el.text
                            elif st_t == "endDate":
                                e_dt = sub_el.text
                            elif st_t == "explicitMember":
                                dim_k = sub_el.attrib.get("dimension", "").split(":")[-1]
                                dims[dim_k] = sub_el.text or ""
                        if s_dt and e_dt:
                            try:
                                d0 = date.fromisoformat(s_dt[:10])
                                d1 = date.fromisoformat(e_dt[:10])
                                if 330 <= (d1 - d0).days <= 385:
                                    contexts[cid] = (d1.year, dims)
                            except Exception:
                                pass

                    for el in root:
                        tag = el.tag.split("}")[-1]
                        if tag not in REV_TAGS:
                            continue
                        cid = el.attrib.get("contextRef")
                        if cid not in contexts:
                            continue
                        try:
                            val = float(el.text)
                        except Exception:
                            continue
                        if not np.isfinite(val) or val <= 0:
                            continue
                        yr, dims = contexts[cid]
                        if not dims:
                            total_rev[yr] = max(total_rev.get(yr, 0.0), val)
                        else:
                            dim_keys = set(dims.keys())
                            # 1) Segmentos de negocio
                            seg_key = next((k for k in dim_keys if "BusinessSegmentsAxis" in k), None)
                            if seg_key:
                                otras = dim_keys - {seg_key}
                                ok_otras = (len(otras) == 0) or (
                                    len(otras) == 1
                                    and "ConsolidationItemsAxis" in otras
                                    and "operatingsegments" in dims.get("ConsolidationItemsAxis", "").lower()
                                    and "elimination" not in dims.get("ConsolidationItemsAxis", "").lower()
                                )
                                if ok_otras:
                                    raw_m = dims[seg_key].split(":")[-1].lower()
                                    if not any(ex in raw_m for ex in EXCLUIR_SEG):
                                        lbl = _limpiar_miembro(dims[seg_key])
                                        # Priorizar RevenueForReportableSegments / Revenues externos (menor o igual que bruto)
                                        if yr not in by_seg[lbl] or tag == "RevenueForReportableSegments":
                                            by_seg[lbl][yr] = val
                            # 2) Productos / servicios (respaldo si BusinessSegmentsAxis es incompleto)
                            if len(dims) == 1:
                                d_k, d_v = next(iter(dims.items()))
                                if "ProductOrServiceAxis" in d_k:
                                    raw_m = d_v.split(":")[-1].lower()
                                    if not any(ex in raw_m for ex in EXCLUIR_SEG):
                                        by_prod[_limpiar_miembro(d_v)][yr] = val
                                elif "GeographicalAxis" in d_k:
                                    raw_m = d_v.split(":")[-1].lower()
                                    if not any(ex in raw_m for ex in EXCLUIR_SEG):
                                        by_geo[_limpiar_miembro(d_v)][yr] = val
                except Exception:
                    continue

            # Elegir el mejor desglose "Por fuente" (Segmentos de negocio si cubren bien el total; si no, Productos)
            ult_yr = max(total_rev.keys()) if total_rev else None
            tot_ult = total_rev.get(ult_yr, 0.0) if ult_yr else 0.0

            def _suma_ult(d_map: dict) -> float:
                if not ult_yr:
                    return 0.0
                return sum(v.get(ult_yr, 0.0) for v in d_map.values())

            seg_ok = len(by_seg) >= 2 and (tot_ult <= 0 or 0.65 * tot_ult <= _suma_ult(by_seg) <= 1.25 * tot_ult)
            prod_ok = len(by_prod) >= 2 and (tot_ult <= 0 or 0.65 * tot_ult <= _suma_ult(by_prod) <= 1.25 * tot_ult)

            if seg_ok:
                por_fuente = dict(by_seg)
            elif prod_ok:
                por_fuente = dict(by_prod)
            elif len(by_seg) >= 2:
                por_fuente = dict(by_seg)
            elif len(by_prod) >= 2:
                por_fuente = dict(by_prod)
            else:
                por_fuente = {}

            # Deduplicar geografía: separar regiones/países detallados vs par simple (EE. UU. / Internacional)
            geo_us_split = {}
            geo_detallado = {}
            for k_g, v_g in by_geo.items():
                kl = k_g.lower()
                if kl in US_SPLIT_KEYS or kl in ("estados unidos", "internacional (non-us)"):
                    geo_us_split[k_g] = v_g
                else:
                    geo_detallado[k_g] = v_g

            det_sum = _suma_ult(geo_detallado)
            us_sum = _suma_ult(geo_us_split)
            if len(geo_detallado) >= 2 and (tot_ult <= 0 or 0.65 * tot_ult <= det_sum <= 1.20 * tot_ult):
                por_pais = geo_detallado
            elif len(geo_us_split) >= 2 and (tot_ult <= 0 or 0.65 * tot_ult <= us_sum <= 1.20 * tot_ult):
                por_pais = geo_us_split
            elif len(geo_detallado) >= 2:
                por_pais = geo_detallado
            elif len(geo_us_split) >= 2:
                por_pais = geo_us_split
            else:
                por_pais = dict(by_geo) if len(by_geo) >= 2 else {}

            anios_set = set()
            for mp in (por_fuente, por_pais):
                for yrs_d in mp.values():
                    anios_set.update(yrs_d.keys())
            anios_ord = sorted(anios_set)[-6:]

            res["por_fuente"] = por_fuente
            res["por_pais"] = por_pais
            res["total"] = total_rev
            res["anios"] = anios_ord
            res["fuente_ok"] = len(por_fuente) >= 2
            res["pais_ok"] = len(por_pais) >= 2
        except Exception:
            pass
        return res

    def _url_tv_segmentos(tk_sym: str) -> str:
        t = tk_sym.strip().upper()
        mapa_tv = {".MC": "BME", ".L": "LSE", ".DE": "XETR", ".PA": "EURONEXT", ".AS": "EURONEXT", ".MI": "MIL", ".SW": "SIX"}
        for suf_t, ex_tv in mapa_tv.items():
            if t.endswith(suf_t):
                base = t[:-len(suf_t)]
                return f"https://es.tradingview.com/symbols/{ex_tv}-{base}/financials-revenue/"
        return f"https://es.tradingview.com/symbols/{t}/financials-revenue/"

    # --------------------------------------------------------------------------
    # PANEL LATERAL: CUENTA DE RESULTADOS (estilo TradingView)
    # --------------------------------------------------------------------------
    st.markdown('<div class="tv-panel-header" style="margin-top:12px;"><span>📊 Cuenta de resultados</span></div>', unsafe_allow_html=True)

    df_mini_src = estados_fin["inc_q"]
    es_mini_trim = True
    s_rev_mini = _fila_fin_tv(df_mini_src, ("Total Revenue", "Operating Revenue", "Revenue"))
    s_ni_mini = _fila_fin_tv(df_mini_src, ("Net Income", "Net Income Common Stockholders", "Net Income Continuous Operations"))
    if s_rev_mini is None or s_rev_mini.dropna().shape[0] < 3:
        df_mini_src = estados_fin["inc_a"]
        es_mini_trim = False
        s_rev_mini = _fila_fin_tv(df_mini_src, ("Total Revenue", "Operating Revenue", "Revenue"))
        s_ni_mini = _fila_fin_tv(df_mini_src, ("Net Income", "Net Income Common Stockholders", "Net Income Continuous Operations"))

    if s_rev_mini is not None and not s_rev_mini.dropna().empty:
        cols_ok = [c for c in df_mini_src.columns if pd.notna(s_rev_mini.get(c))]
        cols_ok = sorted(cols_ok, key=lambda c: pd.Timestamp(c))[-5:]

        # Detectar si el espaciado intermedio es semestral (H1/H2) o trimestral (Q1..Q4)
        es_semestral = False
        if es_mini_trim and len(cols_ok) >= 2:
            gaps = [(pd.Timestamp(cols_ok[i]) - pd.Timestamp(cols_ok[i - 1])).days for i in range(1, len(cols_ok))]
            if np.median(gaps) > 140:
                es_semestral = True

        x_lbls_cr = []
        rev_cr, ni_cr, marg_cr = [], [], []
        for c_dt in cols_ok:
            ts = pd.Timestamp(c_dt)
            yy = str(ts.year)[-2:]
            if not es_mini_trim:
                lbl_p = str(ts.year)
            elif es_semestral:
                lbl_p = f"{'H1' if ts.month <= 6 else 'H2'} '{yy}"
            else:
                q_num = (ts.month - 1) // 3 + 1
                lbl_p = f"Q{q_num} '{yy}"
            x_lbls_cr.append(lbl_p)
            rv = float(s_rev_mini.get(c_dt))
            nv = float(s_ni_mini.get(c_dt)) if (s_ni_mini is not None and pd.notna(s_ni_mini.get(c_dt))) else 0.0
            rev_cr.append(rv)
            ni_cr.append(nv)
            marg_cr.append((nv / rv * 100.0) if rv > 0 else None)

        esc_cr, suf_cr = _escala_eje_tv(rev_cr + ni_cr)
        rev_cr_s = [v / esc_cr for v in rev_cr]
        ni_cr_s = [v / esc_cr for v in ni_cr]
        x_pos_cr = list(range(len(x_lbls_cr)))

        fig_cr = make_subplots(specs=[[{"secondary_y": True}]])
        fig_cr.add_trace(
            go.Bar(
                x=x_pos_cr, y=rev_cr_s, name="Ingresos",
                customdata=x_lbls_cr,
                marker_color="#2962ff",
                hovertemplate=f"<b>%{{customdata}}</b><br>Ingresos: %{{y:,.2f}}{suf_cr} {fin_curr_lbl}<extra></extra>",
            ),
            secondary_y=False,
        )
        fig_cr.add_trace(
            go.Bar(
                x=x_pos_cr, y=ni_cr_s, name="Ingresos netos",
                customdata=x_lbls_cr,
                marker_color="#26c6da",
                hovertemplate=f"<b>%{{customdata}}</b><br>Ingresos netos: %{{y:,.2f}}{suf_cr} {fin_curr_lbl}<extra></extra>",
            ),
            secondary_y=False,
        )
        fig_cr.add_trace(
            go.Scatter(
                x=x_pos_cr, y=marg_cr, name="Margen neto %",
                customdata=x_lbls_cr,
                mode="lines+markers",
                line=dict(color="#f97316", width=2.0),
                marker=dict(size=6, color="#131722", line=dict(color="#f97316", width=2.0)),
                hovertemplate="<b>%{customdata}</b><br>Margen neto: %{y:.2f}%<extra></extra>",
            ),
            secondary_y=True,
        )
        fig_cr.update_layout(
            template="plotly_dark",
            paper_bgcolor="#131722",
            plot_bgcolor="#131722",
            barmode="group",
            bargap=0.35,
            bargroupgap=0.12,
            height=215,
            margin=dict(l=4, r=4, t=8, b=36),
            legend=dict(
                orientation="h", yanchor="top", y=-0.18, xanchor="center", x=0.5,
                font=dict(size=10.5, color="#b2b5be"),
                itemsizing="constant",
            ),
            hovermode="x unified",
        )
        fig_cr.update_xaxes(
            tickmode="array", tickvals=x_pos_cr, ticktext=x_lbls_cr,
            showgrid=False, tickfont=dict(size=10.5, color="#b2b5be"),
        )
        fig_cr.update_yaxes(
            side="right", ticksuffix=suf_cr,
            gridcolor="rgba(42,46,57,0.55)", griddash="dot",
            tickfont=dict(size=10, color="#9ca3af"),
            zeroline=True, zerolinecolor="rgba(255,255,255,0.12)",
            secondary_y=False,
        )
        fig_cr.update_yaxes(
            showticklabels=False, showgrid=False, zeroline=False,
            secondary_y=True,
        )
        st.plotly_chart(fig_cr, use_container_width=True, config={"displayModeBar": False})
    else:
        st.caption("Datos de cuenta de resultados no disponibles en Yahoo Finance para este ticker.")

    @st.dialog(f"📊 {nombre_emp} ({ticker_activo}) · Información financiera", width="large")
    def _mostrar_modal_financiero():
        tab_fin = st.segmented_control(
            "Sección financiera",
            options=["Segmentos", "Cuenta de resultados", "Balance", "Flujo de caja"],
            default="Segmentos",
            label_visibility="collapsed",
            key="tv_modal_fin_tab",
        )
        if not tab_fin:
            tab_fin = "Segmentos"

        PALETA_SEG = ["#2962ff", "#26c6da", "#f97316", "#a855f7", "#21c354", "#ef5350", "#faca2b", "#38bdf8", "#ec4899", "#84cc16"]

        # Traducción automática de segmentos de negocio y regiones/países (SEC XBRL -> Español)
        TRAD_EXACTA = {
            "americas": "América",
            "north america": "Norteamérica",
            "latin america": "Latinoamérica",
            "south america": "Sudamérica",
            "central america": "Centroamérica",
            "europe middle east and africa": "Europa, Oriente Medio y África (EMEA)",
            "europe middle east africa": "Europa, Oriente Medio y África (EMEA)",
            "emea": "EMEA",
            "asia pacific": "Asia-Pacífico",
            "a. pacific": "Asia-Pacífico",
            "asia": "Asia",
            "europe": "Europa",
            "middle east": "Oriente Medio",
            "africa": "África",
            "greater china": "Gran China",
            "china": "China",
            "united states": "Estados Unidos",
            "us": "Estados Unidos",
            "usa": "Estados Unidos",
            "united kingdom": "Reino Unido",
            "uk": "Reino Unido",
            "germany": "Alemania",
            "france": "Francia",
            "spain": "España",
            "italy": "Italia",
            "japan": "Japón",
            "canada": "Canadá",
            "mexico": "México",
            "brazil": "Brasil",
            "australia": "Australia",
            "switzerland": "Suiza",
            "netherlands": "Países Bajos",
            "rest of world": "Resto del mundo",
            "other countries": "Otros países",
            "foreign": "Internacional",
            "international": "Internacional",
            "domestic": "Nacional (EE. UU.)",
            "consumer": "Consumo",
            "flavor solutions": "Soluciones de Sabor",
            "foodservice": "Restauración",
            "beverages": "Bebidas",
            "beverage": "Bebidas",
            "snacks": "Aperitivos (Snacks)",
            "snacks and beverages": "Aperitivos y Bebidas",
            "construction industries": "Industria de la Construcción",
            "resource industries": "Industria de Recursos",
            "power energy": "Energía y Potencia",
            "energy and transportation": "Energía y Transporte",
            "machinery power energy": "Maquinaria, Energía y Potencia",
            "financial products": "Productos Financieros",
            "financial services": "Servicios Financieros",
            "bottling investments": "Inversiones en Embotellado",
            "global ventures": "Negocios Globales",
            "concentrate operations": "Operaciones de Concentrados",
            "finished product operations": "Producto Terminado",
            "beauty": "Belleza",
            "grooming": "Cuidado Personal",
            "health care": "Salud",
            "healthcare": "Salud",
            "fabric and home care": "Hogar y Lavandería",
            "baby feminine and family care": "Bebé, Higiene y Familia",
            "pharmaceuticals": "Farmacéutica",
            "innovative medicine": "Medicina Innovadora",
            "med tech": "Tecnología Médica",
            "medical devices": "Dispositivos Médicos",
            "consulting": "Consultoría",
            "managed services": "Servicios Gestionados",
            "employer services": "Servicios a Empleadores",
            "peo services": "Servicios PEO",
            "small business": "Pequeña Empresa",
            "global business solutions": "Soluciones para Empresas",
            "pro tax": "Impuestos Pro",
            "ratings": "Calificaciones (Ratings)",
            "market intelligence": "Inteligencia de Mercado",
            "commodity insights": "Materias Primas",
            "indices": "Índices",
            "mobility": "Movilidad",
            "upstream": "Exploración y Producción",
            "downstream": "Refino y Comercialización",
            "chemicals": "Química",
            "nutrition": "Nutrición",
            "diagnostics": "Diagnóstico",
            "immunology": "Inmunología",
            "oncology": "Oncología",
            "neuroscience": "Neurociencia",
            "aesthetics": "Estética",
            "eye care": "Cuidado Ocular",
            "all other segments": "Otros segmentos",
            "all other": "Otros",
            "other": "Otros",
            "corporate": "Corporativo",
            "products": "Productos",
            "services": "Servicios",
            "software": "Software",
            "cloud": "Nube (Cloud)",
            "retail": "Minorista",
            "wholesale": "Mayorista",
            "industrial": "Industrial",
            "commercial": "Comercial",
            "residential": "Residencial",
            "transportation": "Transporte",
            "logistics": "Logística",
            "insurance": "Seguros",
            "wealth management": "Gestión Patrimonial",
            "asset management": "Gestión de Activos",
            "real estate": "Inmobiliario",
        }
        TRAD_PALABRAS = {
            "and": "y", "of": "de", "in": "en", "for": "para",
            "consumer": "Consumo", "solutions": "Soluciones", "flavor": "Sabor",
            "foods": "Alimentación", "food": "Alimentación", "beverages": "Bebidas",
            "products": "Productos", "services": "Servicios", "systems": "Sistemas",
            "technologies": "Tecnologías", "technology": "Tecnología", "health": "Salud",
            "care": "Cuidado", "medical": "Médico", "pharma": "Farmacia",
            "construction": "Construcción", "industries": "Industrias", "industrial": "Industrial",
            "resource": "Recursos", "resources": "Recursos", "energy": "Energía",
            "power": "Potencia", "machinery": "Maquinaria", "financial": "Financiero",
            "north": "Norte", "south": "Sur", "east": "Este", "west": "Oeste",
            "central": "Central", "latin": "Latinoamérica", "europe": "Europa",
            "pacific": "Pacífico", "international": "Internacional", "global": "Global",
            "other": "Otros", "segments": "Segmentos", "operations": "Operaciones",
            "business": "Negocio", "commercial": "Comercial", "retail": "Minorista",
            "distribution": "Distribución", "manufacturing": "Fabricación",
            "supply": "Suministro", "chain": "Cadena", "equipment": "Equipos",
            "materials": "Materiales", "specialty": "Especialidades", "packaging": "Envases",
            "water": "Agua", "gas": "Gas", "electric": "Eléctrico", "networks": "Redes",
            "wireless": "Móvil", "broadband": "Banda Ancha", "media": "Medios",
            "home": "Hogar", "personal": "Personal", "family": "Familia",
            "countries": "Países", "regions": "Regiones", "region": "Región",
            "outside": "Fuera de", "rest": "Resto", "world": "Mundo",
        }

        def _traducir_segmento_es(texto: str) -> str:
            t_clean = " ".join(str(texto).strip().split())
            kl = t_clean.lower()
            if kl in TRAD_EXACTA:
                return TRAD_EXACTA[kl]
            # Comprobar prefijo/coincidencia parcial limpia o traducir palabra por palabra
            palabras = t_clean.split(" ")
            traducidas = []
            cambio = False
            for idx_w, w in enumerate(palabras):
                wl = w.lower().strip(",.")
                if wl in TRAD_PALABRAS:
                    tr = TRAD_PALABRAS[wl]
                    if idx_w == 0 and tr[0].islower():
                        tr = tr.capitalize()
                    traducidas.append(tr)
                    cambio = True
                else:
                    traducidas.append(w)
            return " ".join(traducidas) if cambio else t_clean

        def _render_bloque_segmento(titulo_bloque: str, mapa_seg: dict, anios_list: list, divisa_seg: str, es_cascada: bool = False):
            st.markdown(f"<div style='font-size:0.95rem; font-weight:700; color:#f0f3fa; margin:6px 0 4px 0;'>{titulo_bloque}</div>", unsafe_allow_html=True)
            # Ordenar segmentos por peso en el último año disponible (mayor primero, como TradingView)
            ult_y = anios_list[-1]
            nombres_ord = sorted(
                mapa_seg.keys(),
                key=lambda k: mapa_seg[k].get(ult_y, max(mapa_seg[k].values()) if mapa_seg[k] else 0.0),
                reverse=True,
            )
            etq_es_map = {n: (n if es_cascada else _traducir_segmento_es(n)) for n in nombres_ord}
            totales_y = [sum(mapa_seg[n].get(y, 0.0) for n in nombres_ord) for y in anios_list]
            esc_s, suf_s = _escala_eje_tv(totales_y)
            x_pos_s = list(range(len(anios_list)))
            x_lbls_s = [str(y) for y in anios_list]

            fig_s = go.Figure()
            for idx_n, nom in enumerate(nombres_ord):
                nom_es = etq_es_map[nom]
                col_s = PALETA_SEG[idx_n % len(PALETA_SEG)]
                vals_raw = [mapa_seg[nom].get(y, 0.0) for y in anios_list]
                vals_s = [v / esc_s for v in vals_raw]
                pcts_s = [(v / tot * 100.0) if tot > 0 else 0.0 for v, tot in zip(vals_raw, totales_y)]
                fig_s.add_trace(
                    go.Bar(
                        x=x_pos_s, y=vals_s, name=nom_es,
                        customdata=list(zip(x_lbls_s, pcts_s)),
                        marker_color=col_s, width=0.42,
                        hovertemplate=f"<b>{nom_es}</b> (%{{customdata[0]}})<br>%{{y:,.2f}}{suf_s} {divisa_seg} (%{{customdata[1]:.1f}}%)<extra></extra>",
                    )
                )

            fig_s.update_layout(
                template="plotly_dark",
                paper_bgcolor="#131722",
                plot_bgcolor="#131722",
                barmode="stack",
                height=260,
                margin=dict(l=8, r=12, t=10, b=36),
                legend=dict(orientation="h", yanchor="top", y=-0.16, xanchor="center", x=0.5, font=dict(size=10.5, color="#b2b5be")),
                hovermode="x unified",
            )
            fig_s.update_xaxes(
                tickmode="array", tickvals=x_pos_s, ticktext=x_lbls_s,
                range=[-0.6, len(x_pos_s) - 0.4], showgrid=False,
                tickfont=dict(size=11, color="#cbd5e1"),
            )
            fig_s.update_yaxes(
                side="right", ticksuffix=suf_s,
                gridcolor="rgba(42,46,57,0.45)", griddash="dot",
                tickfont=dict(size=10.5, color="#9ca3af"),
            )
            st.plotly_chart(fig_s, use_container_width=True, config={"displayModeBar": False})

            # Tabla Métricas estilo TradingView con coloración YoY (verde mejora / rojo empeora)
            st.markdown(
                f"<div style='font-size:0.82rem; font-weight:700; color:#e2e8f0; margin:2px 0 4px 0;'>"
                f"Métricas <span style='color:#868993; font-weight:500;'>· Divisa: {divisa_seg} · </span>"
                f"<span style='color:#21c354; font-weight:500;'>■ Sube vs año ant.</span> "
                f"<span style='color:#ff4b4b; font-weight:500;'>■ Baja vs año ant.</span></div>",
                unsafe_allow_html=True,
            )
            filas_s = []
            raw_rows_s = []
            modos_s = []
            tot_ult_s = totales_y[-1] if totales_y else 0.0
            col_var_lbl = f"Var. {ult_y}"
            for nom in nombres_ord:
                nom_es = etq_es_map[nom]
                fila = {"Segmento": nom_es}
                val_ult = mapa_seg[nom].get(ult_y, 0.0)
                val_prev = mapa_seg[nom].get(anios_list[-2], 0.0) if len(anios_list) >= 2 else 0.0
                fila[f"Peso ({ult_y})"] = f_num((val_ult / tot_ult_s * 100.0), 1, "%") if (tot_ult_s > 0 and val_ult > 0) else "—"
                if val_ult > 0 and val_prev > 0:
                    fila[col_var_lbl] = f_num(((val_ult - val_prev) / val_prev * 100.0), 1, "%", signo_pos=True)
                else:
                    fila[col_var_lbl] = "—"
                raw_r = []
                for y in anios_list:
                    v_y = mapa_seg[nom].get(y)
                    fila[str(y)] = _fmt_compact_tv(v_y) if (v_y is not None and v_y > 0) else "—"
                    raw_r.append(float(v_y) if (v_y is not None and v_y > 0) else None)
                filas_s.append(fila)
                raw_rows_s.append(raw_r)
                if es_cascada and nom != "Beneficio neto":
                    modos_s.append("down_good")
                else:
                    modos_s.append("up_good")
            df_seg_t = pd.DataFrame(filas_s)
            sty_seg = _estilizar_tabla_evolucion(df_seg_t, raw_rows_s, x_lbls_s, modos_s, col_var=col_var_lbl)
            st.dataframe(sty_seg, use_container_width=True, hide_index=True, height=min(280, 42 + 36 * len(filas_s)))

        if tab_fin == "Segmentos":
            with st.spinner("Cargando desglose oficial de segmentos (SEC EDGAR 10-K)..."):
                seg_data = _cargar_segmentos_sec_tv(ticker_activo)

            if seg_data["fuente_ok"] or seg_data["pais_ok"]:
                st.caption("Fuente oficial: informes anuales 10-K registrados en SEC EDGAR (XBRL).")
                if seg_data["fuente_ok"]:
                    _render_bloque_segmento("Por fuente (Segmentos de negocio)", seg_data["por_fuente"], seg_data["anios"], fin_curr_lbl)
                if seg_data["pais_ok"]:
                    st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)
                    _render_bloque_segmento("Por país / región", seg_data["por_pais"], seg_data["anios"], fin_curr_lbl)
            else:
                st.info(
                    f"El desglose de ingresos por segmento de negocio y por país solo está disponible de forma abierta vía XBRL oficial para empresas que presentan 10-K en la SEC (EE. UU.). "
                    f"Yahoo Finance únicamente publica datos consolidados para **{ticker_activo}**."
                )
                st.link_button(f"🌐 Abrir Segmentos de {ticker_activo} en TradingView", _url_tv_segmentos(ticker_activo), use_container_width=True)

                # Desglose consolidado de estructura de ingresos como respaldo visual útil
                df_ia = estados_fin["inc_a"]
                s_rv = _fila_fin_tv(df_ia, ("Total Revenue", "Operating Revenue", "Revenue"))
                s_gp = _fila_fin_tv(df_ia, ("Gross Profit",))
                s_op = _fila_fin_tv(df_ia, ("Operating Income", "EBIT"))
                s_ni = _fila_fin_tv(df_ia, ("Net Income", "Net Income Common Stockholders"))
                if s_rv is not None and not s_rv.dropna().empty:
                    cols_a = sorted([c for c in df_ia.columns if pd.notna(s_rv.get(c))], key=lambda c: pd.Timestamp(c))[-5:]
                    anios_c = [pd.Timestamp(c).year for c in cols_a]
                    desg = {"Beneficio neto": {}, "Impuestos, intereses y otros": {}, "Gastos operativos": {}, "Coste de ventas": {}}
                    for c, yr in zip(cols_a, anios_c):
                        rv = float(s_rv.get(c) or 0.0)
                        ni = max(0.0, float(s_ni.get(c) or 0.0)) if s_ni is not None and pd.notna(s_ni.get(c)) else 0.0
                        op = max(ni, float(s_op.get(c) or 0.0)) if s_op is not None and pd.notna(s_op.get(c)) else ni
                        gp = max(op, float(s_gp.get(c) or 0.0)) if s_gp is not None and pd.notna(s_gp.get(c)) else op
                        if rv > 0:
                            desg["Beneficio neto"][yr] = ni
                            desg["Impuestos, intereses y otros"][yr] = max(0.0, op - ni)
                            desg["Gastos operativos"][yr] = max(0.0, gp - op)
                            desg["Coste de ventas"][yr] = max(0.0, rv - gp)
                    desg = {k: v for k, v in desg.items() if sum(v.values()) > 0}
                    if len(desg) >= 2:
                        _render_bloque_segmento("Estructura de ingresos consolidados (cascada)", desg, anios_c, fin_curr_lbl, es_cascada=True)

        elif tab_fin == "Cuenta de resultados":
            modo_cr = st.segmented_control("Periodicidad", ["Anual", "Trimestral"], default="Anual", label_visibility="collapsed", key="tv_modal_cr_freq")
            df_inc = estados_fin["inc_q"] if modo_cr == "Trimestral" else estados_fin["inc_a"]
            s_rv = _fila_fin_tv(df_inc, ("Total Revenue", "Operating Revenue", "Revenue"))
            s_gp = _fila_fin_tv(df_inc, ("Gross Profit",))
            s_eb = _fila_fin_tv(df_inc, ("EBITDA", "Normalized EBITDA"))
            s_op = _fila_fin_tv(df_inc, ("Operating Income", "EBIT"))
            s_ni = _fila_fin_tv(df_inc, ("Net Income", "Net Income Common Stockholders", "Net Income Continuous Operations"))
            s_ep = _fila_fin_tv(df_inc, ("Diluted EPS", "Basic EPS"))

            if s_rv is None or s_rv.dropna().empty:
                st.info("No hay cuenta de resultados disponible en Yahoo Finance para esta periodicidad.")
            else:
                cols_i = sorted([c for c in df_inc.columns if pd.notna(s_rv.get(c))], key=lambda c: pd.Timestamp(c))[-6:]
                x_lbls_i = []
                for c in cols_i:
                    ts = pd.Timestamp(c)
                    x_lbls_i.append(f"Q{(ts.month - 1)//3 + 1} '{str(ts.year)[-2:]}" if modo_cr == "Trimestral" else str(ts.year))

                revs = [float(s_rv.get(c)) for c in cols_i]
                nis = [float(s_ni.get(c)) if (s_ni is not None and pd.notna(s_ni.get(c))) else 0.0 for c in cols_i]
                ops = [float(s_op.get(c)) if (s_op is not None and pd.notna(s_op.get(c))) else None for c in cols_i]
                margs = [(n / r * 100.0) if r > 0 else None for r, n in zip(revs, nis)]
                yoy_rev = [None] + [((revs[i] - revs[i - 1]) / abs(revs[i - 1]) * 100.0) if revs[i - 1] != 0 else None for i in range(1, len(revs))]

                # 4 KPIs superiores
                k1, k2, k3, k4 = st.columns(4)
                ult_r, ult_n = revs[-1], nis[-1]
                ult_mg = (float(s_gp.get(cols_i[-1])) / ult_r * 100.0) if (s_gp is not None and pd.notna(s_gp.get(cols_i[-1])) and ult_r > 0) else None
                ult_mn = margs[-1]
                with k1:
                    st.markdown(f"<div class='tv-panel' style='padding:10px 14px;'><div style='color:#868993; font-size:0.78rem;'>Ingresos ({x_lbls_i[-1]})</div><div style='color:#fff; font-size:1.2rem; font-weight:800;'>{_fmt_compact_tv(ult_r)} <span style='font-size:0.78rem; color:#868993;'>{fin_curr_lbl}</span></div></div>", unsafe_allow_html=True)
                with k2:
                    st.markdown(f"<div class='tv-panel' style='padding:10px 14px;'><div style='color:#868993; font-size:0.78rem;'>Beneficio neto ({x_lbls_i[-1]})</div><div style='color:#26c6da; font-size:1.2rem; font-weight:800;'>{_fmt_compact_tv(ult_n)} <span style='font-size:0.78rem; color:#868993;'>{fin_curr_lbl}</span></div></div>", unsafe_allow_html=True)
                with k3:
                    st.markdown(f"<div class='tv-panel' style='padding:10px 14px;'><div style='color:#868993; font-size:0.78rem;'>Margen bruto</div><div style='color:#f0f3fa; font-size:1.2rem; font-weight:800;'>{f_num(ult_mg, 1, '%') if ult_mg is not None else 'N/D'}</div></div>", unsafe_allow_html=True)
                with k4:
                    st.markdown(f"<div class='tv-panel' style='padding:10px 14px;'><div style='color:#868993; font-size:0.78rem;'>Margen neto</div><div style='color:#f97316; font-size:1.2rem; font-weight:800;'>{f_num(ult_mn, 1, '%') if ult_mn is not None else 'N/D'}</div></div>", unsafe_allow_html=True)

                esc_i, suf_i = _escala_eje_tv(revs + nis)
                x_pos_i = list(range(len(x_lbls_i)))
                fig_i = make_subplots(
                    rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.11, row_heights=[0.65, 0.35],
                    specs=[[{"secondary_y": True}], [{"secondary_y": False}]],
                    subplot_titles=(f"Ingresos, Beneficio neto y Margen neto ({fin_curr_lbl})", "Crecimiento de ingresos (%)"),
                )
                fig_i.add_trace(go.Bar(x=x_pos_i, y=[v / esc_i for v in revs], name="Ingresos", customdata=x_lbls_i, marker_color="#2962ff", hovertemplate=f"<b>%{{customdata}}</b><br>Ingresos: %{{y:,.2f}}{suf_i}<extra></extra>"), row=1, col=1, secondary_y=False)
                fig_i.add_trace(go.Bar(x=x_pos_i, y=[v / esc_i for v in nis], name="Ingresos netos", customdata=x_lbls_i, marker_color="#26c6da", hovertemplate=f"<b>%{{customdata}}</b><br>Ingresos netos: %{{y:,.2f}}{suf_i}<extra></extra>"), row=1, col=1, secondary_y=False)
                fig_i.add_trace(go.Scatter(x=x_pos_i, y=margs, name="Margen neto %", customdata=x_lbls_i, mode="lines+markers", line=dict(color="#f97316", width=2.2), marker=dict(size=6, color="#131722", line=dict(color="#f97316", width=2)), hovertemplate="<b>%{customdata}</b><br>Margen neto: %{y:.2f}%<extra></extra>"), row=1, col=1, secondary_y=True)

                yoy_cols_i = ["#21c354" if (v is not None and v >= 0) else "#ef5350" for v in yoy_rev]
                fig_i.add_hline(y=0, line_color="rgba(255,255,255,0.18)", line_width=1, row=2, col=1)
                fig_i.add_trace(go.Bar(x=x_pos_i, y=[v or 0.0 for v in yoy_rev], name="Var. Ingresos %", customdata=x_lbls_i, marker_color=yoy_cols_i, width=0.4, text=[f_num(v, 1, "%", signo_pos=True) if v is not None else "" for v in yoy_rev], textposition="outside", textfont=dict(size=10.5, color="#e2e8f0"), hovertemplate="<b>%{customdata}</b><br>Var. ingresos: %{y:+.2f}%<extra></extra>"), row=2, col=1)

                fig_i.update_layout(template="plotly_dark", paper_bgcolor="#131722", plot_bgcolor="#131722", barmode="group", height=430, margin=dict(l=10, r=12, t=34, b=10), legend=dict(orientation="h", yanchor="bottom", y=1.04, xanchor="center", x=0.5, font=dict(size=11, color="#b2b5be")), hovermode="x unified")
                fig_i.update_annotations(font=dict(color="#c8cdd4", size=12))
                fig_i.update_xaxes(tickmode="array", tickvals=x_pos_i, ticktext=x_lbls_i, showgrid=False)
                fig_i.update_yaxes(ticksuffix=suf_i, gridcolor="rgba(42,46,57,0.45)", row=1, col=1, secondary_y=False)
                fig_i.update_yaxes(ticksuffix=" %", showgrid=False, row=1, col=1, secondary_y=True)
                fig_i.update_yaxes(ticksuffix=" %", gridcolor="rgba(42,46,57,0.45)", row=2, col=1)
                st.plotly_chart(fig_i, use_container_width=True, config={"displayModeBar": False})

                # Tabla horizontal de métricas coloreada por mejora/empeora
                filas_cr, raw_cr, modos_cr = [], [], []
                def _add_fila_cr(lbl_f, vals_f, modo_f="up_good", es_pct=False, es_eps=False):
                    fl = {"Métrica": lbl_f}
                    for lbl_p, v in zip(x_lbls_i, vals_f):
                        if v is None or pd.isna(v):
                            fl[lbl_p] = "—"
                        elif es_pct:
                            fl[lbl_p] = f_num(float(v), 1, "%", signo_pos=lbl_f.startswith("Var."))
                        elif es_eps:
                            fl[lbl_p] = f_num(float(v), 2)
                        else:
                            fl[lbl_p] = _fmt_compact_tv(v)
                    filas_cr.append(fl)
                    raw_cr.append(vals_f)
                    modos_cr.append(modo_f)

                _add_fila_cr("Ingresos totales", revs, "up_good")
                _add_fila_cr("Var. Ingresos (%)", yoy_rev, "sign", es_pct=True)
                if s_gp is not None:
                    gps = [float(s_gp.get(c)) if pd.notna(s_gp.get(c)) else None for c in cols_i]
                    _add_fila_cr("Beneficio bruto", gps, "up_good")
                    _add_fila_cr("Margen bruto (%)", [(g / r * 100.0) if (g is not None and r > 0) else None for g, r in zip(gps, revs)], "up_good", es_pct=True)
                if s_op is not None:
                    _add_fila_cr("Beneficio operativo (EBIT)", ops, "up_good")
                    _add_fila_cr("Margen operativo (%)", [(o / r * 100.0) if (o is not None and r > 0) else None for o, r in zip(ops, revs)], "up_good", es_pct=True)
                if s_eb is not None:
                    _add_fila_cr("EBITDA", [float(s_eb.get(c)) if pd.notna(s_eb.get(c)) else None for c in cols_i], "up_good")
                _add_fila_cr("Beneficio neto", nis, "up_good")
                _add_fila_cr("Margen neto (%)", margs, "up_good", es_pct=True)
                if s_ep is not None:
                    _add_fila_cr("BPA diluido", [float(s_ep.get(c)) if pd.notna(s_ep.get(c)) else None for c in cols_i], "up_good", es_eps=True)
                sty_cr = _estilizar_tabla_evolucion(pd.DataFrame(filas_cr), raw_cr, x_lbls_i, modos_cr)
                st.dataframe(sty_cr, use_container_width=True, hide_index=True, height=min(360, 42 + 35 * len(filas_cr)))

        elif tab_fin == "Balance":
            df_bs = estados_fin["bs_a"]
            s_act = _fila_fin_tv(df_bs, ("Total Assets",))
            s_pas = _fila_fin_tv(df_bs, ("Total Liabilities Net Minority Interest", "Total Liab"))
            s_eq = _fila_fin_tv(df_bs, ("Stockholders Equity", "Common Stock Equity", "Total Equity Gross Minority Interest"))
            s_cash = _fila_fin_tv(df_bs, ("Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"))
            s_dcp = _fila_fin_tv(df_bs, ("Current Debt", "Current Debt And Capital Lease Obligation"))
            s_dlp = _fila_fin_tv(df_bs, ("Long Term Debt", "Long Term Debt And Capital Lease Obligation"))
            s_dtot = _fila_fin_tv(df_bs, ("Total Debt",))

            if s_act is None or s_act.dropna().empty:
                st.info("No hay datos de balance disponibles en Yahoo Finance para este ticker.")
            else:
                cols_b = sorted([c for c in df_bs.columns if pd.notna(s_act.get(c))], key=lambda c: pd.Timestamp(c))[-5:]
                x_lbls_b = [str(pd.Timestamp(c).year) for c in cols_b]
                x_pos_b = list(range(len(x_lbls_b)))

                def _ext_b(ser):
                    return [float(ser.get(c)) if (ser is not None and pd.notna(ser.get(c))) else 0.0 for c in cols_b]

                v_cash, v_dcp, v_dlp, v_dtot = _ext_b(s_cash), _ext_b(s_dcp), _ext_b(s_dlp), _ext_b(s_dtot)
                v_act, v_pas, v_eq = _ext_b(s_act), _ext_b(s_pas), _ext_b(s_eq)
                esc_b, suf_b = _escala_eje_tv(v_cash + v_dtot + v_dcp + v_dlp)

                fig_b = go.Figure()
                fig_b.add_trace(go.Bar(x=x_pos_b, y=[v / esc_b for v in v_cash], name="Caja y equivalentes", customdata=x_lbls_b, marker_color="#21c354", hovertemplate=f"<b>%{{customdata}}</b><br>Caja: %{{y:,.2f}}{suf_b}<extra></extra>"))
                fig_b.add_trace(go.Bar(x=x_pos_b, y=[v / esc_b for v in v_dcp], name="Deuda Corto Plazo", customdata=x_lbls_b, marker_color="#faca2b", hovertemplate=f"<b>%{{customdata}}</b><br>Deuda CP: %{{y:,.2f}}{suf_b}<extra></extra>"))
                fig_b.add_trace(go.Bar(x=x_pos_b, y=[v / esc_b for v in v_dlp], name="Deuda Largo Plazo", customdata=x_lbls_b, marker_color="#ef5350", hovertemplate=f"<b>%{{customdata}}</b><br>Deuda LP: %{{y:,.2f}}{suf_b}<extra></extra>"))
                fig_b.update_layout(template="plotly_dark", paper_bgcolor="#131722", plot_bgcolor="#131722", barmode="group", height=300, margin=dict(l=10, r=12, t=24, b=10), legend=dict(orientation="h", yanchor="bottom", y=1.03, xanchor="center", x=0.5, font=dict(size=11, color="#b2b5be")), hovermode="x unified")
                fig_b.update_xaxes(tickmode="array", tickvals=x_pos_b, ticktext=x_lbls_b, showgrid=False)
                fig_b.update_yaxes(side="right", ticksuffix=suf_b, gridcolor="rgba(42,46,57,0.45)")
                st.plotly_chart(fig_b, use_container_width=True, config={"displayModeBar": False})

                filas_b, raw_b, modos_b = [], [], []
                for lbl_b, arr_b, md_b in (
                    ("Caja y equivalentes", v_cash, "up_good"),
                    ("Deuda Corto Plazo", v_dcp, "down_good"),
                    ("Deuda Largo Plazo", v_dlp, "down_good"),
                    ("Deuda Total", v_dtot, "down_good"),
                    ("Deuda Neta", [dt - cs for dt, cs in zip(v_dtot, v_cash)], "down_good"),
                    ("Activos Totales", v_act, "up_good"),
                    ("Pasivos Totales", v_pas, "down_good"),
                    ("Patrimonio Neto", v_eq, "up_good"),
                ):
                    fl = {"Métrica": lbl_b}
                    for y_s, v in zip(x_lbls_b, arr_b):
                        fl[y_s] = _fmt_compact_tv(v)
                    filas_b.append(fl)
                    raw_b.append(arr_b)
                    modos_b.append(md_b)
                sty_b = _estilizar_tabla_evolucion(pd.DataFrame(filas_b), raw_b, x_lbls_b, modos_b)
                st.dataframe(sty_b, use_container_width=True, hide_index=True, height=320)

        elif tab_fin == "Flujo de caja":
            df_cf = estados_fin["cf_a"]
            s_ocf = _fila_fin_tv(df_cf, ("Operating Cash Flow", "Cash Flow From Continuing Operating Activities"))
            s_cap = _fila_fin_tv(df_cf, ("Capital Expenditure", "Purchase Of PPE"))
            s_fcf = _fila_fin_tv(df_cf, ("Free Cash Flow",))
            s_divp = _fila_fin_tv(df_cf, ("Cash Dividends Paid", "Common Stock Dividend Paid", "Payment Of Dividends"))
            s_buy = _fila_fin_tv(df_cf, ("Repurchase Of Capital Stock", "Common Stock Payments"))

            if s_ocf is None or s_ocf.dropna().empty:
                st.info("No hay datos de flujo de caja disponibles en Yahoo Finance para este ticker.")
            else:
                cols_c = sorted([c for c in df_cf.columns if pd.notna(s_ocf.get(c))], key=lambda c: pd.Timestamp(c))[-5:]
                x_lbls_c = [str(pd.Timestamp(c).year) for c in cols_c]
                x_pos_c = list(range(len(x_lbls_c)))

                v_ocf = [float(s_ocf.get(c)) for c in cols_c]
                v_cap = [abs(float(s_cap.get(c))) if (s_cap is not None and pd.notna(s_cap.get(c))) else 0.0 for c in cols_c]
                v_fcf = [float(s_fcf.get(c)) if (s_fcf is not None and pd.notna(s_fcf.get(c))) else (o - cp) for c, o, cp in zip(cols_c, v_ocf, v_cap)]
                v_divp = [abs(float(s_divp.get(c))) if (s_divp is not None and pd.notna(s_divp.get(c))) else 0.0 for c in cols_c]
                v_buy = [abs(float(s_buy.get(c))) if (s_buy is not None and pd.notna(s_buy.get(c))) else 0.0 for c in cols_c]
                v_pfcf = [(dv / fc * 100.0) if (fc > 0 and dv > 0) else None for dv, fc in zip(v_divp, v_fcf)]

                esc_c, suf_c = _escala_eje_tv(v_ocf + v_fcf + v_divp)
                fig_cf = go.Figure()
                fig_cf.add_trace(go.Bar(x=x_pos_c, y=[v / esc_c for v in v_ocf], name="Flujo Operativo (OCF)", customdata=x_lbls_c, marker_color="#2962ff", hovertemplate=f"<b>%{{customdata}}</b><br>OCF: %{{y:,.2f}}{suf_c}<extra></extra>"))
                fig_cf.add_trace(go.Bar(x=x_pos_c, y=[v / esc_c for v in v_fcf], name="Flujo de Caja Libre (FCF)", customdata=x_lbls_c, marker_color="#21c354", hovertemplate=f"<b>%{{customdata}}</b><br>FCF: %{{y:,.2f}}{suf_c}<extra></extra>"))
                fig_cf.add_trace(go.Bar(x=x_pos_c, y=[v / esc_c for v in v_divp], name="Dividendos pagados", customdata=x_lbls_c, marker_color="#f97316", hovertemplate=f"<b>%{{customdata}}</b><br>Dividendos: %{{y:,.2f}}{suf_c}<extra></extra>"))
                fig_cf.update_layout(template="plotly_dark", paper_bgcolor="#131722", plot_bgcolor="#131722", barmode="group", height=300, margin=dict(l=10, r=12, t=24, b=10), legend=dict(orientation="h", yanchor="bottom", y=1.03, xanchor="center", x=0.5, font=dict(size=11, color="#b2b5be")), hovermode="x unified")
                fig_cf.update_xaxes(tickmode="array", tickvals=x_pos_c, ticktext=x_lbls_c, showgrid=False)
                fig_cf.update_yaxes(side="right", ticksuffix=suf_c, gridcolor="rgba(42,46,57,0.45)")
                st.plotly_chart(fig_cf, use_container_width=True, config={"displayModeBar": False})

                filas_cf, raw_cf, modos_cf = [], [], []
                for lbl_c, arr_c, es_p, md_c in (
                    ("Flujo Operativo (OCF)", v_ocf, False, "up_good"),
                    ("CapEx", v_cap, False, "neutral"),
                    ("Flujo de Caja Libre (FCF)", v_fcf, False, "up_good"),
                    ("Dividendos pagados", v_divp, False, "up_good"),
                    ("Payout sobre FCF (%)", v_pfcf, True, "payout_fcf"),
                    ("Recompras de acciones", v_buy, False, "up_good"),
                ):
                    fl = {"Métrica": lbl_c}
                    for y_s, v in zip(x_lbls_c, arr_c):
                        if es_p:
                            fl[y_s] = f_num(v, 1, "%") if v is not None else "—"
                        else:
                            fl[y_s] = _fmt_compact_tv(v)
                    filas_cf.append(fl)
                    raw_cf.append(arr_c)
                    modos_cf.append(md_c)
                sty_cf = _estilizar_tabla_evolucion(pd.DataFrame(filas_cf), raw_cf, x_lbls_c, modos_cf)
                st.dataframe(sty_cf, use_container_width=True, hide_index=True, height=260)

    if st.button("Más información financiera", use_container_width=True, key="btn_tv_mas_info_fin"):
        _mostrar_modal_financiero()

    # --------------------------------------------------------------------------
    # PANEL LATERAL: RENDIMIENTO (1W, 1M, 3M, 6M, YTD, 1Y — estilo TradingView)
    # --------------------------------------------------------------------------
    st.markdown('<div class="tv-panel-header" style="margin-top:12px;"><span>📈 Rendimiento</span></div>', unsafe_allow_html=True)

    s_cls_perf = hist_full["Close"].dropna()
    if len(s_cls_perf) >= 2:
        p_hoy_r = float(s_cls_perf.iloc[-1])
        f_hoy_r = s_cls_perf.index[-1]

        def _ret_dias_tv(dias: int):
            f_ref = f_hoy_r - pd.Timedelta(days=dias)
            sub_r = s_cls_perf[s_cls_perf.index <= f_ref]
            if sub_r.empty:
                return None
            p_ref = float(sub_r.iloc[-1])
            return ((p_hoy_r - p_ref) / p_ref * 100.0) if p_ref > 0 else None

        sub_ytd_r = s_cls_perf[s_cls_perf.index < pd.Timestamp(f"{f_hoy_r.year}-01-01")]
        ret_ytd_tv = ((p_hoy_r - float(sub_ytd_r.iloc[-1])) / float(sub_ytd_r.iloc[-1]) * 100.0) if (not sub_ytd_r.empty and float(sub_ytd_r.iloc[-1]) > 0) else None

        items_perf = [
            ("1W", _ret_dias_tv(7)),
            ("1M", _ret_dias_tv(30)),
            ("3M", _ret_dias_tv(91)),
            ("6M", _ret_dias_tv(182)),
            ("YTD", ret_ytd_tv),
            ("1Y", _ret_dias_tv(365)),
        ]
        cards_perf_html = []
        for lbl_p, val_p in items_perf:
            if val_p is None or not np.isfinite(val_p):
                cls_c, col_t, txt_v = "tv-perf-neu", "#868993", "N/D"
            elif val_p >= 0:
                cls_c, col_t = "tv-perf-pos", "#26a69a"
                txt_v = f_num(val_p, 2, "%")
            else:
                cls_c, col_t = "tv-perf-neg", "#ef5350"
                txt_v = f_num(val_p, 2, "%")
            cards_perf_html.append(
                f"<div class='tv-perf-card {cls_c}'><div class='tv-perf-val' style='color:{col_t};'>{txt_v}</div><div class='tv-perf-lbl'>{lbl_p}</div></div>"
            )
        st.markdown(f"<div class='tv-perf-grid notranslate' translate='no'>{''.join(cards_perf_html)}</div>", unsafe_allow_html=True)
    else:
        st.caption("Sin histórico suficiente para calcular el rendimiento.")
