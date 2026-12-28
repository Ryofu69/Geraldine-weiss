import re
import warnings
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
import yfinance as yf

warnings.filterwarnings("ignore")

# ==============================================================================
# CONFIGURACIÓN DE PÁGINA Y ESTILOS CSS UNIFICADOS
# ==============================================================================
st.set_page_config(
    page_title="Analizador DGI · Geraldine Weiss",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container {
        padding-top: 1.15rem;
        padding-bottom: 3rem;
        max-width: 1260px;
    }
    /* Navegación rápida interna */
    .quick-nav {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin: 0.4rem 0 1.1rem 0;
        padding: 8px 12px;
        background: rgba(255, 255, 255, 0.03);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 10px;
    }
    .quick-nav a {
        text-decoration: none;
        color: #d1d5db;
        font-size: 0.82rem;
        font-weight: 600;
        padding: 4px 10px;
        border-radius: 999px;
        background: rgba(255, 255, 255, 0.05);
        border: 1px solid rgba(255, 255, 255, 0.08);
        transition: all 0.15s ease;
    }
    .quick-nav a:hover {
        color: #00d4ff;
        border-color: rgba(0, 212, 255, 0.45);
        background: rgba(0, 212, 255, 0.10);
    }
    /* Cabeceras de sección */
    .sec-header {
        display: flex;
        align-items: center;
        gap: 10px;
        margin-top: 1.6rem;
        margin-bottom: 0.75rem;
        padding-bottom: 0.45rem;
        border-bottom: 1px solid rgba(255, 255, 255, 0.12);
    }
    .sec-title {
        font-size: 1.32rem;
        font-weight: 700;
        color: #f3f4f6;
        margin: 0;
    }
    .sec-sub {
        font-size: 0.84rem;
        color: #9ca3af;
        margin-left: auto;
    }
    @media (max-width: 768px) {
        .sec-header { flex-wrap: wrap; }
        .sec-sub { margin-left: 0; width: 100%; }
    }
    /* Tarjetas ejecutivas y grids */
    .exec-grid {
        display: grid;
        grid-template-columns: repeat(4, minmax(0, 1fr));
        gap: 10px;
        margin-bottom: 14px;
    }
    .grid-precios-weiss {
        display: grid;
        grid-template-columns: repeat(5, minmax(0, 1fr));
        gap: 10px;
        margin-bottom: 14px;
    }
    @media (max-width: 992px) {
        .exec-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        .grid-precios-weiss { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
    .card-kpi {
        background: #16191F;
        border: 1px solid #2A2F3A;
        border-top: 3px solid var(--accent, #00d4ff);
        border-radius: 11px;
        padding: 12px 14px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
    }
    .card-kpi-label {
        font-size: 0.75rem;
        font-weight: 600;
        letter-spacing: 0.03em;
        text-transform: uppercase;
        color: #9ca3af;
        margin-bottom: 4px;
    }
    .card-kpi-val {
        font-size: 1.50rem;
        font-weight: 800;
        line-height: 1.15;
        color: var(--val-color, #f9fafb);
        margin-bottom: 4px;
    }
    .card-kpi-mid {
        font-size: 0.81rem;
        color: #d1d5db;
        margin-bottom: 2px;
    }
    .card-kpi-sub {
        font-size: 0.76rem;
        color: #9ca3af;
        line-height: 1.3;
    }
    .card-dgi {
        background: #16191F;
        border: 1px solid #2A2F3A;
        border-radius: 11px;
        padding: 13px 15px;
        margin-bottom: 11px;
    }
    .pilar-box {
        background: rgba(255, 255, 255, 0.025);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 9px;
        padding: 10px 12px;
        margin-bottom: 8px;
    }
    .barra-fondo {
        width: 100%;
        height: 7px;
        background: rgba(255, 255, 255, 0.10);
        border-radius: 4px;
        overflow: hidden;
        margin: 5px 0;
    }
    .explicacion-graf {
        background: rgba(0, 212, 255, 0.05);
        border-left: 3px solid #00d4ff;
        padding: 10px 14px;
        border-radius: 0 8px 8px 0;
        font-size: 0.86rem;
        color: #d0d0d8;
        margin-top: -6px;
        margin-bottom: 16px;
        line-height: 1.48;
    }
    .data-warning {
        background: rgba(239, 68, 68, 0.11);
        border: 1px solid rgba(239, 68, 68, 0.45);
        border-radius: 10px;
        padding: 10px 14px;
        font-size: 0.84rem;
        color: #fecaca;
        line-height: 1.45;
        margin-bottom: 12px;
    }
    .tax-warning {
        background: rgba(245, 158, 11, 0.10);
        border: 1px solid rgba(245, 158, 11, 0.40);
        border-radius: 10px;
        padding: 9px 14px;
        font-size: 0.84rem;
        color: #fde68a;
        line-height: 1.45;
        margin-bottom: 12px;
    }
    .badge-verde { background: rgba(33, 195, 84, 0.20); color: #21c354; padding: 2px 8px; border-radius: 5px; font-weight: 700; font-size: 0.79rem; white-space: nowrap; }
    .badge-rojo { background: rgba(255, 75, 75, 0.20); color: #ff4b4b; padding: 2px 8px; border-radius: 5px; font-weight: 700; font-size: 0.79rem; white-space: nowrap; }
    .badge-ambar { background: rgba(250, 202, 43, 0.20); color: #faca2b; padding: 2px 8px; border-radius: 5px; font-weight: 700; font-size: 0.79rem; white-space: nowrap; }
    .badge-azul { background: rgba(0, 212, 255, 0.20); color: #00d4ff; padding: 2px 8px; border-radius: 5px; font-weight: 700; font-size: 0.79rem; white-space: nowrap; }
    .badge-morado { background: rgba(224, 64, 251, 0.20); color: #e040fb; padding: 2px 8px; border-radius: 5px; font-weight: 700; font-size: 0.79rem; white-space: nowrap; }
    .styled-table {
        width: 100%;
        border-collapse: collapse;
        font-size: 0.84rem;
        margin-bottom: 1rem;
        background: #16191F;
        border-radius: 10px;
        overflow: hidden;
        border: 1px solid #2A2F3A;
    }
    .styled-table th {
        text-align: left;
        padding: 0.6rem 0.75rem;
        background: #1E222B;
        color: #9CA3AF;
        font-weight: 600;
        font-size: 0.76rem;
        text-transform: uppercase;
        border-bottom: 1px solid #2A2F3A;
    }
    .styled-table td {
        padding: 0.56rem 0.75rem;
        border-bottom: 1px solid #232832;
        color: #E5E7EB;
    }
    .styled-table tr:last-child td { border-bottom: none; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ==============================================================================
# DICCIONARIOS DE SECTORES, FISCALIDAD (CDI ESPAÑA) Y EJEMPLOS
# ==============================================================================
TRADUCCION = {
    "Technology": "Tecnología",
    "Information Technology": "Tecnología",
    "Healthcare": "Salud",
    "Financial Services": "Servicios Financieros",
    "Financials": "Servicios Financieros",
    "Consumer Cyclical": "Consumo Cíclico",
    "Consumer Discretionary": "Consumo Cíclico",
    "Industrials": "Industrial",
    "Consumer Defensive": "Consumo Defensivo",
    "Consumer Staples": "Consumo Defensivo",
    "Energy": "Energía",
    "Real Estate": "Inmobiliario",
    "Utilities": "Servicios Públicos",
    "Basic Materials": "Materiales Básicos",
    "Materials": "Materiales Básicos",
    "Communication Services": "Servicios de Comunicación",
}

FISCALIDAD_PAISES = {
    "Spain": ("España", 0.0, 0.0),
    "United Kingdom": ("Reino Unido", 0.0, 0.0),
    "United States": ("EE. UU.", 15.0, 15.0),
    "Ireland": ("Irlanda", 25.0, 15.0),
    "Germany": ("Alemania", 26.375, 15.0),
    "France": ("Francia", 25.0, 15.0),
    "Switzerland": ("Suiza", 35.0, 15.0),
    "Netherlands": ("Países Bajos", 15.0, 15.0),
    "Italy": ("Italia", 26.0, 15.0),
    "Canada": ("Canadá", 15.0, 15.0),
    "Belgium": ("Bélgica", 30.0, 15.0),
    "Portugal": ("Portugal", 25.0, 15.0),
    "Sweden": ("Suecia", 30.0, 15.0),
    "Denmark": ("Dinamarca", 27.0, 15.0),
    "Finland": ("Finlandia", 35.0, 15.0),
    "Norway": ("Noruega", 25.0, 15.0),
    "Austria": ("Austria", 27.5, 15.0),
    "Japan": ("Japón", 15.315, 10.0),
    "Australia": ("Australia", 15.0, 15.0),
}

SUFIJO_PAIS = {
    ".MC": "Spain",
    ".L": "United Kingdom",
    ".DE": "Germany",
    ".PA": "France",
    ".SW": "Switzerland",
    ".AS": "Netherlands",
    ".MI": "Italy",
    ".TO": "Canada",
    ".BR": "Belgium",
    ".LS": "Portugal",
    ".ST": "Sweden",
    ".CO": "Denmark",
    ".HE": "Finland",
    ".OL": "Norway",
    ".VI": "Austria",
    ".T": "Japan",
    ".AX": "Australia",
}

EJEMPLOS_DGI = [
    "— Elegir ejemplo DGI —",
    "MKC (McCormick)",
    "JNJ (Johnson & Johnson)",
    "KO (Coca-Cola)",
    "PG (Procter & Gamble)",
    "PEP (PepsiCo)",
    "ACN (Accenture)",
    "ABBV (AbbVie)",
    "O (Realty Income)",
    "VIS.MC (Viscofan)",
    "IBE.MC (Iberdrola)",
    "ITX.MC (Inditex)",
    "ULVR.L (Unilever)",
]


# ==============================================================================
# UTILIDADES DE FORMATEO, FISCALIDAD Y HELPERS CONTABLES
# ==============================================================================
def f_num(val, dec=2, sufijo="", signo_pos=False):
    """Formateo numérico al estilo español (1.234,56)."""
    if val is None or pd.isna(val):
        return "N/D"
    try:
        val_f = float(val)
        if not np.isfinite(val_f):
            return "N/D"
        pref = "+" if (signo_pos and val_f > 0) else ""
        formatted = f"{val_f:,.{dec}f}"
        formatted = formatted.replace(",", "X").replace(".", ",").replace("X", ".")
        return f"{pref}{formatted}{sufijo}"
    except Exception:
        return str(val)


def f_millones(val, sym=""):
    if val is None or pd.isna(val):
        return "N/D"
    try:
        v = float(val)
        if not np.isfinite(v):
            return "N/D"
        abs_v = abs(v)
        if abs_v >= 1e9:
            return f"{f_num(v / 1e9, 2)} MM{sym}"
        if abs_v >= 1e6:
            return f"{f_num(v / 1e6, 1)} M{sym}"
        return f"{f_num(v, 0)} {sym}"
    except Exception:
        return str(val)


def interpolar_puntos(valor, umbral_max, umbral_med, pts_max, pts_med, inverso=False):
    if valor is None or pd.isna(valor):
        return 0.0
    try:
        valor = float(valor)
        if not np.isfinite(valor):
            return 0.0
    except Exception:
        return 0.0
    if not inverso:
        if valor >= umbral_max:
            return float(pts_max)
        if valor < umbral_med:
            return 0.0
        if umbral_max == umbral_med:
            return float(pts_max)
        ratio = (valor - umbral_med) / (umbral_max - umbral_med)
        return round(float(pts_med + ratio * (pts_max - pts_med)), 2)
    else:
        if valor < 0:
            return 0.0
        if valor <= umbral_max:
            return float(pts_max)
        if valor > umbral_med:
            return 0.0
        if umbral_med == umbral_max:
            return float(pts_max)
        ratio = (umbral_med - valor) / (umbral_med - umbral_max)
        return round(float(pts_med + ratio * (pts_max - pts_med)), 2)


def detectar_fiscalidad(ticker: str, info: dict):
    pais_info = (info.get("country") or "").strip()
    if pais_info in FISCALIDAD_PAISES:
        return pais_info, *FISCALIDAD_PAISES[pais_info]
    for sufijo, pais_key in SUFIJO_PAIS.items():
        if ticker.endswith(sufijo):
            return pais_key, *FISCALIDAD_PAISES[pais_key]
    if "." not in ticker:
        return "United States", *FISCALIDAD_PAISES["United States"]
    return (pais_info or "Desconocido"), (pais_info or "Desconocido"), 15.0, 15.0


def calcular_carga_fiscal(ret_origen: float, limite_cdi: float, irpf: float, aplicar_merma: bool, modo_neto: str):
    deducible_cdi = min(ret_origen, limite_cdi, irpf)
    exceso_no_deducible = max(0.0, ret_origen - deducible_cdi) if aplicar_merma else 0.0
    carga_renta = min(100.0, irpf + exceso_no_deducible)
    ret_cascada_efectiva = ret_origen if aplicar_merma else min(ret_origen, limite_cdi)
    carga_cascada = (1.0 - (1.0 - ret_cascada_efectiva / 100.0) * (1.0 - irpf / 100.0)) * 100.0

    if modo_neto.startswith("Neto final"):
        efectivo = carga_renta
        etiqueta_corta = "tras Renta"
    else:
        efectivo = carga_cascada
        etiqueta_corta = "en cascada"

    return {
        "deducible_cdi": deducible_cdi,
        "exceso_no_deducible": exceso_no_deducible,
        "carga_renta": carga_renta,
        "carga_cascada": carga_cascada,
        "efectivo": efectivo,
        "etiqueta_corta": etiqueta_corta,
    }


def parsear_dividendos_manuales(texto: str) -> dict:
    resultado = {}
    if not texto or not texto.strip():
        return resultado
    for linea in texto.strip().splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#"):
            continue
        m = re.match(r"^(\d{4})\s*[,;:\t\s]+\s*([0-9]+(?:[.,][0-9]+)?)$", linea)
        if m:
            anio = int(m.group(1))
            val = float(m.group(2).replace(",", "."))
            if 1980 <= anio <= 2100 and val > 0:
                resultado[anio] = val
    return dict(sorted(resultado.items()))


def serie_historica_tabla(df, claves, fx_rate=1.0):
    if df is not None and not df.empty:
        for k in claves:
            if k in df.index:
                s = pd.to_numeric(df.loc[k], errors="coerce").dropna()
                if not s.empty:
                    s_yearly = s.groupby(pd.to_datetime(s.index).year).last().sort_index()
                    return s_yearly.astype(float) * fx_rate
    return pd.Series(dtype=float)


def ultimo_valor_tabla(df, claves):
    if df is not None and not df.empty:
        for k in claves:
            if k in df.index:
                s = pd.to_numeric(df.loc[k], errors="coerce").dropna()
                if not s.empty:
                    return float(s.iloc[-1])
    return 0.0


def section_header(anchor_id: str, _badge: str, title: str, subtitle: str = ""):
    sub_html = f'<span class="sec-sub">{subtitle}</span>' if subtitle else ""
    st.markdown(
        f'<div id="{anchor_id}" class="sec-header notranslate" translate="no">'
        f'<h2 class="sec-title">{title}</h2>'
        f"{sub_html}"
        f"</div>",
        unsafe_allow_html=True,
    )


# ==============================================================================
# CACHÉ INTELIGENTE DE DOBLE VELOCIDAD (FUNDAMENTALES 15M + TICK VIVO 15S)
# ==============================================================================
@st.cache_data(ttl=900, show_spinner=False)
def cargar_fundamentales_pesados(ticker_symbol: str):
    t = yf.Ticker(ticker_symbol)
    info = {}
    try:
        info = t.info or {}
    except Exception:
        info = {}

    if not info.get("sector") or not info.get("shortName"):
        try:
            busq = yf.Search(ticker_symbol, max_results=1).quotes
            if busq and len(busq) > 0:
                q0 = busq[0]
                if not info.get("shortName"):
                    info["shortName"] = q0.get("shortname") or q0.get("longname") or ticker_symbol
                if not info.get("sector") and q0.get("sector"):
                    info["sector"] = q0.get("sector")
                if not info.get("industry") and q0.get("industry"):
                    info["industry"] = q0.get("industry")
        except Exception:
            pass

    try:
        divs = t.dividends
    except Exception:
        divs = pd.Series(dtype=float)

    inc_stmt, bs_stmt, cf_stmt = pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
    try:
        if t.income_stmt is not None and not t.income_stmt.empty:
            inc_stmt = t.income_stmt.T.sort_index().T
    except Exception:
        pass
    try:
        if t.balance_sheet is not None and not t.balance_sheet.empty:
            bs_stmt = t.balance_sheet.T.sort_index().T
    except Exception:
        pass
    try:
        if t.cashflow is not None and not t.cashflow.empty:
            cf_stmt = t.cashflow.T.sort_index().T
    except Exception:
        pass

    shares_hist = None
    try:
        shares_hist = t.get_shares_full(start="2006-01-01")
    except Exception:
        pass

    earnings_est, eps_trend = pd.DataFrame(), pd.DataFrame()
    try:
        ee = t.earnings_estimate
        if ee is not None and not ee.empty:
            earnings_est = ee
    except Exception:
        pass
    try:
        et = t.eps_trend
        if et is not None and not et.empty:
            eps_trend = et
    except Exception:
        pass

    curr_cot = info.get("currency")
    if not curr_cot:
        try:
            curr_cot = t.fast_info.currency or "USD"
        except Exception:
            curr_cot = "USD"
        info["currency"] = curr_cot

    curr_base = "GBP" if curr_cot in ("GBp", "GBX") else curr_cot
    curr_fin = info.get("financialCurrency", curr_base) or curr_base
    if curr_fin in ("GBp", "GBX"):
        curr_fin = "GBP"

    fx_rate = 1.0
    if curr_fin != curr_base:
        try:
            fx_data = yf.Ticker(f"{curr_fin}{curr_base}=X").history(period="5d")
            if not fx_data.empty:
                fx_rate = float(fx_data["Close"].dropna().iloc[-1])
        except Exception:
            fx_rate = 1.0

    return info, divs, inc_stmt, bs_stmt, cf_stmt, shares_hist, fx_rate, curr_fin, earnings_est, eps_trend


@st.cache_data(ttl=15, show_spinner=False)
def cargar_cotizacion_tiempo_real(ticker_symbol: str):
    t = yf.Ticker(ticker_symbol)
    hist = t.history(period="max", auto_adjust=False)
    precio_vivo, shares_fast, mcap_fast = None, None, None
    try:
        precio_vivo = float(t.fast_info.last_price)
    except Exception:
        pass
    try:
        shares_fast = float(t.fast_info.shares)
    except Exception:
        pass
    try:
        mcap_fast = float(t.fast_info.market_cap)
    except Exception:
        pass
    return hist, precio_vivo, shares_fast, mcap_fast


# ==============================================================================
# PROCESAMIENTO ROBUSTO DE DIVIDENDOS (EUROPEAS, UK, DUPLICADOS, AUDITORÍA)
# ==============================================================================
def procesar_dividendos_robusto(dividendos, ticker_symbol, año_actual, precio_actual, es_peniques_uk, fd_info):
    es_europea = any(
        ticker_symbol.endswith(suf)
        for suf in [".MC", ".PA", ".DE", ".AS", ".MI", ".LS", ".SW", ".BR", ".HE", ".CO", ".ST"]
    )
    divs_clean = dividendos[dividendos > 0].sort_index().copy()

    # Eliminar duplicados idénticos en <= 12 días (error habitual Yahoo Europa)
    if len(divs_clean) > 2:
        fechas = divs_clean.index
        valores = divs_clean.values
        keep_idx = []
        i = 0
        while i < len(valores):
            if i < len(valores) - 1:
                delta_d = (fechas[i + 1] - fechas[i]).days
                diff_rel = abs(valores[i + 1] - valores[i]) / max(valores[i + 1], valores[i])
                if (es_europea and delta_d <= 12) or (delta_d <= 5 and diff_rel <= 0.05):
                    keep_idx.append(i + 1 if valores[i + 1] >= valores[i] else i)
                    i += 2
                    continue
            keep_idx.append(i)
            i += 1
        divs_clean = divs_clean.iloc[keep_idx]

    divs_por_año = divs_clean.groupby(divs_clean.index.year).sum()

    años_div = divs_clean.index.year
    conteo_por_año = años_div.value_counts()
    conteo_closed = conteo_por_año[(conteo_por_año.index < año_actual) & (conteo_por_año.index >= año_actual - 5)]
    if conteo_closed.empty:
        conteo_closed = conteo_por_año[conteo_por_año.index < año_actual]
    mediana_pagos_año = float(conteo_closed.median()) if not conteo_closed.empty else 4.0

    if mediana_pagos_año >= 10:
        pagos_por_año = 12
    elif mediana_pagos_año >= 3:
        pagos_por_año = 4
    elif mediana_pagos_año >= 1.5:
        pagos_por_año = 2
    else:
        pagos_por_año = 1

    # Normalizar años atípicos por scrip o pago extraordinario
    divs_para_bandas = divs_por_año.copy()
    años_cerrados = divs_para_bandas[divs_para_bandas.index < año_actual]
    anios_normalizados = []

    if es_europea and len(años_cerrados) >= 5:
        mediana_5a = float(años_cerrados.tail(6).median())
        for y in años_cerrados.index:
            if mediana_5a > 0 and divs_para_bandas.loc[y] > mediana_5a * 1.45:
                vecinos = [
                    divs_para_bandas.loc[v]
                    for v in [y - 1, y - 2, y + 1]
                    if v in años_cerrados.index and divs_para_bandas.loc[v] <= mediana_5a * 1.45
                ]
                if vecinos:
                    divs_para_bandas.loc[y] = float(np.max(vecinos)) * 1.05
                    anios_normalizados.append(int(y))

    # Corregir desfase de calendario (ej. 3 o 5 pagos en un año trimestral)
    if not es_europea and pagos_por_año in (2, 4, 12):
        conteo_anual = divs_clean.groupby(divs_clean.index.year).count()
        for y in años_cerrados.index:
            c = int(conteo_anual.loc[y])
            if c > 0 and c != pagos_por_año and abs(c - pagos_por_año) == 1:
                divs_para_bandas.loc[y] = (divs_por_año.loc[y] / c) * pagos_por_año
                anios_normalizados.append(int(y))

    if es_peniques_uk and fd_info > (precio_actual * 0.25):
        fd_info /= 100.0

    ultimo_año_cerrado = float(años_cerrados.iloc[-1]) if not años_cerrados.empty else 0.0
    ultimo_año_bandas = float(divs_para_bandas[divs_para_bandas.index < año_actual].iloc[-1]) if not años_cerrados.empty else 0.0

    ult_fecha_div = divs_clean.index[-1]
    div_ttm_real = float(divs_clean[divs_clean.index > (ult_fecha_div - pd.DateOffset(days=370))].sum())

    if es_europea or pagos_por_año in (1, 2):
        ref_anual_real = max(div_ttm_real, ultimo_año_bandas)
        if fd_info <= 0 or fd_info < (ref_anual_real * 0.65):
            forward_dividend = ref_anual_real
        elif ultimo_año_bandas > 0 and fd_info > (ultimo_año_bandas * 1.45):
            forward_dividend = ultimo_año_bandas
        else:
            forward_dividend = fd_info
    else:
        ult_cupon_anualizado = float(divs_clean.iloc[-1]) * pagos_por_año
        if fd_info <= 0 or abs(ult_cupon_anualizado - fd_info) / max(1.0, ult_cupon_anualizado) > 0.25:
            forward_dividend = max(ult_cupon_anualizado, ultimo_año_cerrado)
        else:
            forward_dividend = fd_info

    return divs_clean, divs_por_año, divs_para_bandas, forward_dividend, pagos_por_año, sorted(set(anios_normalizados))


def auditar_integridad_yahoo(divs_anuales: pd.Series, div_actual: float, forward_yahoo, trailing_yahoo, sym: str):
    alertas = []
    ref_yahoo = None
    ref_etiq = ""
    if forward_yahoo and forward_yahoo > 0:
        ref_yahoo = float(forward_yahoo)
        ref_etiq = "Forward Yahoo"
    elif trailing_yahoo and trailing_yahoo > 0:
        ref_yahoo = float(trailing_yahoo)
        ref_etiq = "Trailing Yahoo"

    if ref_yahoo and div_actual > 0:
        diff_pct = abs(ref_yahoo - div_actual) / ref_yahoo * 100.0
        if diff_pct >= 25.0:
            alertas.append(
                f"El dividendo anual calculado ({f_num(div_actual, 3, sym)}) difiere un <b>{f_num(diff_pct, 0)}%</b> "
                f"del dato {ref_etiq} ({f_num(ref_yahoo, 3, sym)}). Habitual en bolsas europeas cuando Yahoo omite pagos."
            )

    if len(divs_anuales) >= 3:
        cambios = divs_anuales.pct_change() * 100.0
        caidas = [f"{int(yr)} ({f_num(pct, 0)}%)" for yr, pct in cambios.items() if pd.notna(pct) and pct <= -35.0]
        if caidas:
            alertas.append(
                f"Caídas bruscas (&gt;35%) detectadas en la serie anual de Yahoo en: <b>{', '.join(caidas)}</b>. "
                f"Verifica en <i>Auditoría de Datos</i> si fue recorte real o falta de pagos en Yahoo."
            )
    return alertas


# ==============================================================================
# INTERFAZ SUPERIOR Y CONTROLES COMPARTIDOS (MEMORIA GLOBAL CON RADAR)
# ==============================================================================
st.markdown("## 📊 Analizador DGI · Estrategia Geraldine Weiss")

st.session_state.setdefault("ticker_activo", "MKC")
st.session_state.setdefault("años_activo", 12)
st.session_state.setdefault("impuesto_activo", 19.0)
st.session_state.setdefault("capital_activo", 500.0)
st.session_state.setdefault("merma_activa", True)
st.session_state.setdefault("selector_ejemplo", EJEMPLOS_DGI[0])


def _on_ejemplo_change():
    sel = st.session_state["selector_ejemplo"]
    if sel != EJEMPLOS_DGI[0]:
        st.session_state["ticker_activo"] = sel.split(" ")[0].strip().upper()
        st.session_state["selector_ejemplo"] = EJEMPLOS_DGI[0]


c_top1, c_top2, c_top3, c_top4, c_top5 = st.columns([2.1, 1.35, 0.9, 1.05, 0.95])

with c_top1:
    with st.form("form_ticker_unico", border=False):
        fc1, fc2 = st.columns([2.6, 1.1])
        with fc1:
            ticker_text = st.text_input(
                "Ticker",
                value=st.session_state["ticker_activo"],
                placeholder="Ej: MKC, JNJ, VIS.MC, O, ULVR.L",
                label_visibility="collapsed",
            )
        with fc2:
            submitted = st.form_submit_button("Analizar", type="primary", use_container_width=True)
        if submitted and ticker_text.strip():
            st.session_state["ticker_activo"] = ticker_text.strip().upper()

with c_top2:
    st.selectbox(
        "Ejemplos DGI",
        options=EJEMPLOS_DGI,
        key="selector_ejemplo",
        on_change=_on_ejemplo_change,
        label_visibility="collapsed",
    )

lista_años = [5, 7, 10, 12, 15, 20]
idx_años = lista_años.index(st.session_state["años_activo"]) if st.session_state["años_activo"] in lista_años else 3

with c_top3:
    años_analisis = st.selectbox(
        "Periodo",
        options=lista_años,
        index=idx_años,
        format_func=lambda x: f"{x} años",
        label_visibility="collapsed",
    )

with c_top4:
    capital_simulado = st.number_input(
        "Capital orden",
        min_value=50.0,
        value=float(st.session_state["capital_activo"]),
        step=100.0,
        format="%.0f",
        label_visibility="collapsed",
        help="Capital simulado para calcular títulos, plan en 3 tramos y proyección a 15 años",
    )

with c_top5:
    if st.button("🔄 En vivo", use_container_width=True, help="Forzar recarga de cotización y fundamentales"):
        cargar_cotizacion_tiempo_real.clear()
        cargar_fundamentales_pesados.clear()

st.session_state["años_activo"] = años_analisis
st.session_state["capital_activo"] = capital_simulado
ticker_symbol = st.session_state["ticker_activo"]

# --- AJUSTES AVANZADOS EN EXPANDER COMPACTO ---
with st.expander("⚙️ Ajustes de cálculo (fiscalidad CDI, percentiles Weiss, YoC, DRIP y corrección manual)", expanded=False):
    adj1, adj2, adj3 = st.columns(3)
    with adj1:
        st.markdown("**Fiscalidad (España / CDI)**")
        impuesto_pct = st.number_input(
            "IRPF ahorro España (%)",
            min_value=0.0,
            max_value=50.0,
            value=float(st.session_state["impuesto_activo"]),
            step=1.0,
            format="%.1f",
        )
        aplicar_merma_origen = st.checkbox(
            "Descontar exceso de retención en origen (>15% CDI)",
            value=bool(st.session_state["merma_activa"]),
        )
        modo_neto = st.radio(
            "Cálculo del Yield neto",
            options=["Neto final tras Renta (CDI)", "Neto al cobro en cascada"],
            index=0,
        )
        st.session_state["impuesto_activo"] = impuesto_pct
        st.session_state["merma_activa"] = aplicar_merma_origen

    with adj2:
        st.markdown("**Parámetros de Bandas Weiss**")
        percentil_extremo = st.slider(
            "Recorte extremos P5/P95 (%)",
            min_value=0,
            max_value=15,
            value=5,
            help="5% = Percentiles P95 (Suelo) y P05 (Techo). 0% = Mín/Máx absoluto.",
        )
        tipo_media = st.radio("Ancla de Precio Justo", options=["Media aritmética", "Mediana"], index=0, horizontal=True)
        escala_log = st.checkbox("Escala logarítmica en gráfico Weiss", value=False)
        fuente_div_opt = st.selectbox(
            "Fuente del dividendo actual",
            options=["Automático robusto (recomendado)", "Forward Yahoo", "Manual"],
            index=0,
        )
        div_manual_val = None
        if fuente_div_opt == "Manual":
            div_manual_val = st.number_input("Dividendo anual manual", min_value=0.001, value=1.0, step=0.05, format="%.4f")

    with adj3:
        st.markdown("**YoC personal, DRIP y Override Yahoo**")
        precio_compra_yoc = st.number_input(
            "Tu precio medio de compra ('Mi YoC', 0 = off)",
            min_value=0.0,
            value=0.0,
            step=1.0,
            format="%.2f",
        )
        activar_drip = st.checkbox("❄️ Activar reinversión DRIP en proyección 15A", value=True)
        usar_hist_manual = st.checkbox("🛠️ Sustituir histórico anual de dividendos (si Yahoo omite pagos)", value=False)
        texto_hist_manual = ""
        if usar_hist_manual:
            texto_hist_manual = st.text_area(
                "Año, Dividendo anual (una línea por año):",
                height=110,
                placeholder="2021, 1.80\n2022, 1.95\n2023, 2.10\n2024, 2.33\n2025, 2.50",
            )


# ==============================================================================
# MOTOR CENTRAL DE ANÁLISIS UNIFICADO (FUENTE ÚNICA DE VERDAD)
# ==============================================================================
def ejecutar_analisis_completo():
    with st.spinner(f"Auditando {ticker_symbol}: canales Weiss, calidad Blue-Chip, fundamentales y timing..."):
        info, dividendos_raw, inc_stmt, bs_stmt, cf_stmt, shares_hist, fx_rate, curr_fin, earnings_est, eps_trend = (
            cargar_fundamentales_pesados(ticker_symbol)
        )
        historial_raw, precio_vivo, shares_fast, mcap_fast = cargar_cotizacion_tiempo_real(ticker_symbol)

    if historial_raw is None or historial_raw.empty or len(historial_raw) < 60:
        st.error(
            f"❌ No se encontraron datos de cotización suficientes para **{ticker_symbol}** en Yahoo Finance. "
            "Verifica el ticker (ej: `MKC`, `JNJ`, `VIS.MC`, `IBE.MC`, `ULVR.L`)."
        )
        return

    def get_safe(key, default=0.0):
        val = info.get(key)
        if val is None:
            return default
        try:
            f = float(val)
            return f if np.isfinite(f) else default
        except (ValueError, TypeError):
            return default

    # --- DIVISAS Y NORMALIZACIÓN UK (GBp -> GBP) ---
    currency_raw = info.get("currency", "USD") or "USD"
    es_peniques_uk = currency_raw in ("GBp", "GBX") or (ticker_symbol.endswith(".L") and currency_raw == "")
    currency = "GBP" if es_peniques_uk else currency_raw
    sym = "€" if currency == "EUR" else ("£" if currency == "GBP" else "$")

    historial_completo = historial_raw.copy()
    historial_completo.index = historial_completo.index.tz_localize(None).normalize()

    if precio_vivo is not None and precio_vivo > 0 and not historial_completo.empty:
        historial_completo.iloc[-1, historial_completo.columns.get_loc("Close")] = precio_vivo
        if "High" in historial_completo.columns and precio_vivo > historial_completo["High"].iloc[-1]:
            historial_completo.iloc[-1, historial_completo.columns.get_loc("High")] = precio_vivo
        if "Low" in historial_completo.columns and precio_vivo < historial_completo["Low"].iloc[-1]:
            historial_completo.iloc[-1, historial_completo.columns.get_loc("Low")] = precio_vivo

    dividendos = dividendos_raw.copy() if dividendos_raw is not None else pd.Series(dtype=float)
    if not dividendos.empty:
        dividendos.index = dividendos.index.tz_localize(None).normalize()
        dividendos = dividendos.groupby(dividendos.index).sum()

    if es_peniques_uk:
        for col in ["Open", "High", "Low", "Close"]:
            if col in historial_completo.columns:
                historial_completo[col] = historial_completo[col] / 100.0
        if not dividendos.empty and dividendos.median() > (historial_completo["Close"].median() * 0.25):
            dividendos = dividendos / 100.0

    ahora_madrid = datetime.now(ZoneInfo("Europe/Madrid"))
    año_actual = ahora_madrid.year
    hoy_ts = pd.Timestamp.now().normalize()
    fecha_corte = hoy_ts - pd.DateOffset(years=años_analisis)
    historial_analisis = historial_completo[historial_completo.index >= fecha_corte].copy()

    if historial_analisis.empty:
        st.error(f"❌ No hay historial de precios en los últimos {años_analisis} años para **{ticker_symbol}**.")
        return

    precio_actual = float(historial_analisis["Close"].dropna().iloc[-1])
    fecha_ultimo_str = historial_analisis.index[-1].strftime("%d/%m/%Y")

    # --- SECTOR, PERFIL Y FISCALIDAD ---
    sector_en = info.get("sector") or "General"
    industry_en = info.get("industry") or "General"
    nombre_empresa = info.get("longName") or info.get("shortName") or ticker_symbol
    sector_final = TRADUCCION.get(sector_en, sector_en)

    pais_key, pais_nombre, ret_origen, limite_cdi = detectar_fiscalidad(ticker_symbol, info)
    fiscal = calcular_carga_fiscal(ret_origen, limite_cdi, impuesto_pct, aplicar_merma_origen, modo_neto)
    net_mult = max(0.0, 1.0 - fiscal["efectivo"] / 100.0)

    es_reit_puro = "reit" in industry_en.lower() or "real estate" in sector_en.lower()
    es_utility_pura = "utility" in sector_en.lower() or "utilities" in sector_en.lower()
    es_telecom = "telecom" in industry_en.lower()
    es_tecnologica = "technology" in sector_en.lower() or "software" in industry_en.lower()
    es_financiera = "financial" in sector_en.lower() or "bank" in industry_en.lower() or "insurance" in industry_en.lower()
    es_industrial = "industrial" in sector_en.lower() or "basic materials" in sector_en.lower()
    es_defensivo = (
        "consumer defensive" in sector_en.lower()
        or "consumer staples" in sector_en.lower()
        or "healthcare" in sector_en.lower()
    )

    # --- PROCESAMIENTO DE DIVIDENDOS (MANUAL O ROBUSTO YAHOO) ---
    manual_dict = parsear_dividendos_manuales(texto_hist_manual) if usar_hist_manual else {}
    manual_activo = usar_hist_manual and len(manual_dict) >= 2

    fd_yahoo_raw = get_safe("dividendRate", 0.0)
    tr_yahoo_raw = get_safe("trailingAnnualDividendRate", 0.0)
    if es_peniques_uk and fd_yahoo_raw > precio_actual * 0.25:
        fd_yahoo_raw /= 100.0
    if es_peniques_uk and tr_yahoo_raw > precio_actual * 0.25:
        tr_yahoo_raw /= 100.0
    fd_info = fd_yahoo_raw if fd_yahoo_raw > 0 else tr_yahoo_raw

    if manual_activo:
        divs_clean = dividendos
        divs_por_año = pd.Series(manual_dict, dtype=float).sort_index()
        divs_para_bandas = divs_por_año.copy()
        forward_dividend = float(divs_por_año.iloc[-1])
        pagos_por_año = 1
        anios_norm = []
    else:
        if dividendos.empty:
            st.error(
                f"❌ **{ticker_symbol}** no registra dividendos en Yahoo Finance. "
                "Si paga dividendo, puedes introducir la tabla anual en ⚙️ Ajustes."
            )
            return
        divs_clean, divs_por_año, divs_para_bandas, forward_dividend, pagos_por_año, anios_norm = (
            procesar_dividendos_robusto(dividendos, ticker_symbol, año_actual, precio_actual, es_peniques_uk, fd_info)
        )

    if fuente_div_opt == "Manual" and div_manual_val is not None and div_manual_val > 0:
        forward_dividend = float(div_manual_val)
    elif fuente_div_opt == "Forward Yahoo" and fd_yahoo_raw > 0:
        forward_dividend = float(fd_yahoo_raw)

    nombre_frecuencia = {1: "anual", 2: "semestral", 4: "trimestral", 12: "mensual"}.get(pagos_por_año, "periódico")

    # Serie diaria de dividendo anual y bandas de Geraldine Weiss
    historial_analisis["Year"] = historial_analisis.index.year
    historial_analisis["Div_Anual"] = historial_analisis["Year"].map(divs_para_bandas)
    historial_analisis.loc[historial_analisis["Year"] == año_actual, "Div_Anual"] = forward_dividend
    historial_analisis["Div_Anual"] = historial_analisis["Div_Anual"].bfill().ffill()
    historial_analisis["Yield_Diario"] = (historial_analisis["Div_Anual"] / historial_analisis["Close"]) * 100.0
    historial_analisis.replace([np.inf, -np.inf], np.nan, inplace=True)

    yields_validos = historial_analisis["Yield_Diario"].dropna()
    yields_validos = yields_validos[yields_validos > 0]
    if yields_validos.empty:
        st.error("❌ No se pudo calcular el histórico de Dividend Yield para construir las bandas de Weiss.")
        return

    if percentil_extremo == 0:
        yield_infravalorado = float(yields_validos.max())
        yield_sobrevalorado = float(yields_validos.min())
        etiqueta_ext = "Mín–Máx"
    else:
        yield_infravalorado = float(yields_validos.quantile(1.0 - percentil_extremo / 100.0))
        yield_sobrevalorado = float(yields_validos.quantile(percentil_extremo / 100.0))
        etiqueta_ext = f"P{100 - percentil_extremo}/P{percentil_extremo:02d}"

    yield_acumulacion = float(yields_validos.quantile(0.90))
    yield_medio = float(yields_validos.mean()) if tipo_media == "Media aritmética" else float(yields_validos.median())
    yield_actual = (forward_dividend / precio_actual) * 100.0 if precio_actual > 0 else 0.0
    percentil_yield_actual = float((yields_validos < yield_actual).mean() * 100.0)

    # Precios de los canales Weiss
    precio_compra = (forward_dividend / yield_infravalorado) * 100.0 if yield_infravalorado > 0 else 0.0
    precio_acumulacion = (forward_dividend / yield_acumulacion) * 100.0 if yield_acumulacion > 0 else 0.0
    precio_justo = (forward_dividend / yield_medio) * 100.0 if yield_medio > 0 else 0.0
    precio_venta = (forward_dividend / yield_sobrevalorado) * 100.0 if yield_sobrevalorado > 0 else 0.0

    pct_actual_vs_media = ((precio_actual - precio_justo) / precio_justo) * 100.0 if precio_justo > 0 else 0.0
    pct_infra_vs_media = ((precio_compra - precio_justo) / precio_justo) * 100.0 if precio_justo > 0 else 0.0
    pct_acum_vs_media = ((precio_acumulacion - precio_justo) / precio_justo) * 100.0 if precio_justo > 0 else 0.0
    pct_sobre_vs_media = ((precio_venta - precio_justo) / precio_justo) * 100.0 if precio_justo > 0 else 0.0
    dist_suelo_pct = ((precio_actual - precio_compra) / precio_compra) * 100.0 if precio_compra > 0 else 0.0
    caida_necesaria_suelo_pct = ((precio_actual - precio_compra) / precio_actual) * 100.0 if precio_actual > 0 else 0.0

    # --- EXTRACCIÓN FORENSE DE ESTADOS FINANCIEROS ---
    shares = get_safe("sharesOutstanding", 0.0)
    if shares <= 0 and shares_fast:
        shares = shares_fast
    if shares <= 0:
        shares = ultimo_valor_tabla(inc_stmt, ["Diluted Average Shares", "Basic Average Shares"])

    s_rev = serie_historica_tabla(inc_stmt, ["Total Revenue", "Operating Revenue"], fx_rate)
    s_ebit = serie_historica_tabla(inc_stmt, ["Operating Income", "EBIT"], fx_rate)
    s_ebitda = serie_historica_tabla(inc_stmt, ["EBITDA", "Normalized EBITDA", "Operating Income"], fx_rate)
    s_net_inc = serie_historica_tabla(inc_stmt, ["Net Income", "Net Income Common Stockholders"], fx_rate)
    s_eps = serie_historica_tabla(inc_stmt, ["Diluted EPS", "Basic EPS"], fx_rate)
    s_shares = serie_historica_tabla(inc_stmt, ["Diluted Average Shares", "Basic Average Shares"], 1.0)
    s_ocf = serie_historica_tabla(cf_stmt, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"], fx_rate)
    s_fcf = serie_historica_tabla(cf_stmt, ["Free Cash Flow"], fx_rate)
    s_capex = serie_historica_tabla(cf_stmt, ["Capital Expenditure", "Capital Expenditures"], fx_rate)
    s_div_cf = abs(serie_historica_tabla(cf_stmt, ["Cash Dividends Paid", "Dividends Paid", "Common Stock Dividend Paid"], fx_rate))
    s_debt = serie_historica_tabla(bs_stmt, ["Total Debt", "Long Term Debt And Capital Lease Obligation", "Long Term Debt"], fx_rate)
    s_cash = serie_historica_tabla(bs_stmt, ["Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents", "Cash"], fx_rate)
    s_equity = serie_historica_tabla(bs_stmt, ["Stockholders Equity", "Total Stockholder Equity", "Common Stock Equity"], fx_rate)

    if s_fcf.empty and not s_ocf.empty and not s_capex.empty:
        common_cf = s_ocf.index.intersection(s_capex.index)
        if not common_cf.empty:
            s_fcf = s_ocf.loc[common_cf] - s_capex.loc[common_cf].abs()

    # Acciones históricas ajustadas por splits (evita falsas diluciones en empresas con splits como MKC)
    shares_yearly = s_shares.copy()
    if len(shares_yearly) < 2 and shares_hist is not None and len(shares_hist) > 1:
        try:
            sh_adj = shares_hist.copy().astype(float)
            sh_adj.index = sh_adj.index.tz_localize(None).normalize()
            sh_adj = sh_adj[sh_adj > 0].sort_index()
            if "Stock Splits" in historial_completo.columns:
                splits_s = historial_completo["Stock Splits"]
                splits_s = splits_s[splits_s > 0]
                for sp_dt, sp_val in splits_s.items():
                    if sp_val > 0 and sp_val != 1.0:
                        sh_adj.loc[sh_adj.index < sp_dt] = sh_adj.loc[sh_adj.index < sp_dt] * float(sp_val)
            sh_sub = sh_adj[sh_adj.index >= (hoy_ts - pd.DateOffset(years=años_analisis + 3))]
            sy = sh_sub.groupby(sh_sub.index.year).median().sort_index()
            sy = sy[sy > 0]
            if len(sy) >= 2:
                shares_yearly = sy
        except Exception:
            pass

    if s_shares.empty and not shares_yearly.empty:
        s_shares = shares_yearly.copy()

    if s_eps.empty and not s_net_inc.empty:
        if not s_shares.empty:
            common_eps = s_net_inc.index.intersection(s_shares.index)
            if len(common_eps) >= 2:
                s_eps = (s_net_inc.loc[common_eps] / s_shares.loc[common_eps]).sort_index()
        if s_eps.empty and shares > 0:
            s_eps = (s_net_inc / shares).sort_index()

    bpa_trailing = get_safe("trailingEps", 0.0)
    if bpa_trailing == 0 and not s_eps.empty:
        bpa_trailing = float(s_eps.iloc[-1])

    per_actual = get_safe("trailingPE", 0.0)
    if per_actual <= 0 and bpa_trailing > 0:
        per_actual = precio_actual / bpa_trailing

    market_cap = get_safe("marketCap", 0.0) * fx_rate
    if market_cap <= 0 and mcap_fast:
        market_cap = mcap_fast * fx_rate
    if market_cap <= 0 and shares > 0:
        market_cap = precio_actual * shares

    respaldo_institucional = get_safe("heldPercentInstitutions", 0.0) * 100.0

    payout_ratio = get_safe("payoutRatio", 0.0) * 100.0
    if (payout_ratio <= 0 or payout_ratio > 300) and bpa_trailing > 0:
        payout_ratio = (forward_dividend / bpa_trailing) * 100.0

    total_debt = get_safe("totalDebt", 0.0) * fx_rate
    if total_debt <= 0 and not s_debt.empty:
        total_debt = float(s_debt.iloc[-1])

    total_cash = get_safe("totalCash", 0.0) * fx_rate
    if total_cash <= 0 and not s_cash.empty:
        total_cash = float(s_cash.iloc[-1])

    ebitda = get_safe("ebitda", 0.0) * fx_rate
    if ebitda <= 0 and not s_ebitda.empty:
        ebitda = float(s_ebitda.iloc[-1])

    fcf_raw = get_safe("freeCashflow", 0.0) * fx_rate
    if fcf_raw == 0 and not s_fcf.empty:
        fcf_raw = float(s_fcf.iloc[-1])

    ocf_raw = get_safe("operatingCashflow", 0.0) * fx_rate
    if ocf_raw == 0 and not s_ocf.empty:
        ocf_raw = float(s_ocf.iloc[-1])

    flujo_caja_referencia = ocf_raw if (es_reit_puro and ocf_raw > fcf_raw) else fcf_raw
    etiqueta_fcf = "FFO" if (es_reit_puro and ocf_raw > fcf_raw) else "FCF"

    total_equity_raw = get_safe("totalStockholderEquity", 0.0) * fx_rate
    if total_equity_raw == 0 and not s_equity.empty:
        total_equity_raw = float(s_equity.iloc[-1])

    net_inc_val = float(s_net_inc.iloc[-1]) if not s_net_inc.empty else (get_safe("netIncomeToCommon", 0.0) * fx_rate)
    roe = get_safe("returnOnEquity", 0.0) * 100.0
    if roe == 0 and total_equity_raw > 0 and net_inc_val > 0:
        roe = (net_inc_val / total_equity_raw) * 100.0

    ebit_tabla = float(s_ebit.iloc[-1]) if not s_ebit.empty else (get_safe("operatingIncome", 0.0) * fx_rate)
    rev_tabla = float(s_rev.iloc[-1]) if not s_rev.empty else (get_safe("totalRevenue", 0.0) * fx_rate)
    operating_margins = get_safe("operatingMargins", 0.0) * 100.0
    if operating_margins == 0 and rev_tabla > 0 and ebit_tabla > 0:
        operating_margins = (ebit_tabla / rev_tabla) * 100.0

    fcf_margin_pct = (flujo_caja_referencia / rev_tabla) * 100.0 if (rev_tabla > 0 and flujo_caja_referencia != 0) else None
    cash_conversion_pct = (ocf_raw / net_inc_val) * 100.0 if (net_inc_val > 0 and ocf_raw > 0) else None

    price_to_book = get_safe("priceToBook", -1.0)
    if price_to_book <= 0 and total_equity_raw > 0 and shares > 0:
        price_to_book = precio_actual / (total_equity_raw / shares)

    current_ratio = get_safe("currentRatio", 0.0)
    if current_ratio <= 0 and not bs_stmt.empty:
        ca = ultimo_valor_tabla(bs_stmt, ["Current Assets", "Total Current Assets"])
        cl = ultimo_valor_tabla(bs_stmt, ["Current Liabilities", "Total Current Liabilities"])
        if cl > 0:
            current_ratio = ca / cl

    es_quasi_reit_o_recompras = (
        (not es_reit_puro)
        and (not es_financiera)
        and (operating_margins >= 22.0)
        and (total_equity_raw <= 0 or price_to_book < 0)
    )
    es_regulada_o_reit = es_reit_puro or es_utility_pura or es_quasi_reit_o_recompras

    payout_limite_fcf = 75.0 if es_regulada_o_reit else 55.0
    payout_amarillo_fcf = 90.0 if es_regulada_o_reit else 80.0

    deuda_neta = max(0.0, total_debt - total_cash)
    deuda_ebitda = (deuda_neta / ebitda) if ebitda > 0 else (999.0 if (total_debt > 0 and not es_financiera) else 0.0)

    # Crecimientos fundamentales 3A
    crecimiento_bpa_3y = None
    años_crecimiento_bpa, total_años_bpa_datos = 0, 0
    if len(s_eps) >= 2:
        diffs_eps = s_eps.diff().dropna()
        años_crecimiento_bpa = int((diffs_eps > 0).sum())
        total_años_bpa_datos = len(diffs_eps)
    if len(s_eps) >= 4 and s_eps.iloc[-4] > 0 and s_eps.iloc[-1] > 0:
        crecimiento_bpa_3y = (((float(s_eps.iloc[-1]) / float(s_eps.iloc[-4])) ** (1 / 3)) - 1) * 100.0
    elif len(s_eps) >= 2 and s_eps.iloc[0] > 0 and s_eps.iloc[-1] > 0:
        n_e = max(1, int(s_eps.index[-1] - s_eps.index[0]))
        crecimiento_bpa_3y = (((float(s_eps.iloc[-1]) / float(s_eps.iloc[0])) ** (1 / n_e)) - 1) * 100.0

    crecimiento_fcf_sh_3y = None
    s_caja_base = s_ocf if es_reit_puro else s_fcf
    if not s_caja_base.empty and not s_shares.empty:
        common_idx = s_caja_base.index.intersection(s_shares.index)
        if len(common_idx) >= 2:
            caja_sh = (s_caja_base.loc[common_idx] / s_shares.loc[common_idx]).sort_index()
            if caja_sh.iloc[0] > 0 and caja_sh.iloc[-1] > 0:
                n_c = max(1, int(caja_sh.index[-1] - caja_sh.index[0]))
                crecimiento_fcf_sh_3y = (((float(caja_sh.iloc[-1]) / float(caja_sh.iloc[0])) ** (1 / n_c)) - 1) * 100.0

    roic = None
    try:
        inv_cap = (total_debt + max(0.0, total_equity_raw)) - total_cash
        if inv_cap <= 0 and not bs_stmt.empty and "Total Assets" in bs_stmt.index:
            tot_assets = float(bs_stmt.loc["Total Assets"].dropna().iloc[-1]) * fx_rate
            curr_liab = (
                float(bs_stmt.loc["Current Liabilities"].dropna().iloc[-1]) * fx_rate
                if "Current Liabilities" in bs_stmt.index
                else 0.0
            )
            inv_cap = tot_assets - curr_liab - total_cash
        if inv_cap > 0 and ebit_tabla > 0:
            roic = ((ebit_tabla * 0.79) / inv_cap) * 100.0
    except Exception:
        pass

    estabilidad_margen_ok = True
    if not s_ebit.empty and not s_rev.empty:
        idx_m = s_ebit.index.intersection(s_rev.index)
        if len(idx_m) >= 3:
            s_margenes = (s_ebit.loc[idx_m] / s_rev.loc[idx_m]) * 100.0
            if float(s_margenes.iloc[-1] - s_margenes.iloc[0]) < -4.0:
                estabilidad_margen_ok = False

    revenue_cagr_3y = None
    if len(s_rev) >= 4 and s_rev.iloc[-4] > 0 and s_rev.iloc[-1] > 0:
        revenue_cagr_3y = (((float(s_rev.iloc[-1]) / float(s_rev.iloc[-4])) ** (1 / 3)) - 1) * 100.0
    elif len(s_rev) >= 2 and s_rev.iloc[0] > 0 and s_rev.iloc[-1] > 0:
        n_r = max(1, int(s_rev.index[-1] - s_rev.index[0]))
        revenue_cagr_3y = (((float(s_rev.iloc[-1]) / float(s_rev.iloc[0])) ** (1 / n_r)) - 1) * 100.0

    cobertura_intereses = None
    if not inc_stmt.empty:
        try:
            ebit_cov, int_exp = None, None
            claves_op = ["EBITDA", "Normalized EBITDA", "Operating Income"] if es_reit_puro else ["Operating Income", "EBIT"]
            for k in claves_op:
                if k in inc_stmt.index:
                    ebit_cov = float(inc_stmt.loc[k].dropna().iloc[-1])
                    break
            for k in ["Interest Expense", "Interest Expense Non Operating"]:
                if k in inc_stmt.index:
                    int_exp = abs(float(inc_stmt.loc[k].dropna().iloc[-1]))
                    break
            if ebit_cov is not None and int_exp is not None and int_exp > 0:
                cobertura_intereses = ebit_cov / int_exp
        except Exception:
            pass

    payout_fcf, p_fcf, fcf_yield, deuda_fcf = -1.0, -1.0, 0.0, -1.0
    if flujo_caja_referencia != 0 and shares > 0:
        fcf_per_share = flujo_caja_referencia / shares
        if fcf_per_share > 0:
            payout_fcf = (forward_dividend / fcf_per_share) * 100.0
            p_fcf = precio_actual / fcf_per_share
            fcf_yield = (fcf_per_share / precio_actual) * 100.0
        else:
            payout_fcf = 999.0
    if flujo_caja_referencia > 0:
        deuda_fcf = total_debt / flujo_caja_referencia

    meses_caja_div = None
    gasto_anual_div = forward_dividend * shares
    if gasto_anual_div > 0 and total_cash > 0:
        meses_caja_div = (total_cash / gasto_anual_div) * 12.0

    # --- DIVIDENDOS ANUALES, DGR, RACHA Y REGULARIDAD ---
    dividendos_barras = divs_para_bandas.copy()
    dividendos_barras.loc[año_actual] = forward_dividend
    dividendos_barras = dividendos_barras.sort_index()

    años_pagando = int(año_actual - dividendos_barras.index[0]) if not dividendos_barras.empty else 0
    divs_recientes = dividendos_barras.tail(años_analisis + 1)
    incrementos_dividendo = int((divs_recientes.diff().dropna() > 0).sum())

    dgr_1y, dgr_3y, dgr_5y, dgr_10y, dgr_periodo = None, None, None, None, None
    if len(dividendos_barras) >= 2 and dividendos_barras.iloc[-2] > 0:
        dgr_1y = ((dividendos_barras.iloc[-1] / dividendos_barras.iloc[-2]) - 1.0) * 100.0
    if len(dividendos_barras) >= 4 and dividendos_barras.iloc[-4] > 0:
        dgr_3y = ((dividendos_barras.iloc[-1] / dividendos_barras.iloc[-4]) ** (1 / 3) - 1.0) * 100.0
    if len(dividendos_barras) >= 6 and dividendos_barras.iloc[-6] > 0:
        dgr_5y = ((dividendos_barras.iloc[-1] / dividendos_barras.iloc[-6]) ** (1 / 5) - 1.0) * 100.0
    if len(dividendos_barras) >= 11 and dividendos_barras.iloc[-11] > 0:
        dgr_10y = ((dividendos_barras.iloc[-1] / dividendos_barras.iloc[-11]) ** (1 / 10) - 1.0) * 100.0
    if len(dividendos_barras) >= (años_analisis + 1) and dividendos_barras.iloc[-(años_analisis + 1)] > 0:
        dgr_periodo = ((dividendos_barras.iloc[-1] / dividendos_barras.iloc[-(años_analisis + 1)]) ** (1 / años_analisis) - 1.0) * 100.0

    regularidad_div_r2 = 0.0
    try:
        div_rec = dividendos_barras.tail(min(11, len(dividendos_barras)))
        div_pos = div_rec[div_rec > 0]
        if len(div_pos) >= 5:
            x_v = np.arange(len(div_pos))
            y_v = np.log(div_pos.values.astype(float))
            if np.std(y_v) > 1e-6:
                corr_m = np.corrcoef(x_v, y_v)[0, 1]
                if corr_m > 0:
                    regularidad_div_r2 = float(corr_m ** 2) * 100.0
    except Exception:
        regularidad_div_r2 = 50.0

    dgr_base_largo = dgr_5y if dgr_5y is not None else dgr_periodo
    ratio_aceleracion_div = (
        (dgr_1y / dgr_base_largo) if (dgr_1y is not None and dgr_base_largo is not None and dgr_base_largo > 1.5) else 1.0
    )
    fatiga_dividendo = bool(
        dgr_1y is not None and dgr_base_largo is not None and dgr_base_largo > 2.5 and (dgr_1y / dgr_base_largo) < 0.48
    )

    racha_sin_recortes, racha_incrementos_puros = 0, 0
    if len(dividendos_barras) > 1:
        for i in range(1, len(dividendos_barras)):
            if dividendos_barras.iloc[-i] >= dividendos_barras.iloc[-(i + 1)] * 0.98:
                racha_sin_recortes += 1
            else:
                break
        for i in range(1, len(dividendos_barras)):
            if dividendos_barras.iloc[-i] > dividendos_barras.iloc[-(i + 1)] * 1.002:
                racha_incrementos_puros += 1
            else:
                break

    # Variación de acciones (usando la serie ya ajustada por splits)
    variacion_acciones, recompras_anualizadas = None, 0.0
    if len(shares_yearly) >= 2:
        # Filtrar saltos artificiales por datos incompletos de Yahoo (>75% en 1 solo año)
        sy_clean = shares_yearly.copy()
        pct_sh = sy_clean.pct_change().fillna(0.0)
        if (pct_sh.abs() > 0.75).any():
            ult_salto = pct_sh[pct_sh.abs() > 0.75].index[-1]
            sy_clean = sy_clean[sy_clean.index >= ult_salto]
        if len(sy_clean) >= 2:
            acc_ini, acc_fin = float(sy_clean.iloc[0]), float(sy_clean.iloc[-1])
            n_anios_sh = max(1, int(sy_clean.index[-1] - sy_clean.index[0]))
            if acc_ini > 0:
                variacion_acciones = ((acc_fin / acc_ini) - 1.0) * 100.0
                recompras_anualizadas = -(((acc_fin / acc_ini) ** (1 / n_anios_sh)) - 1.0) * 100.0
                shares_yearly = sy_clean
    recompras_anualizadas = max(-8.0, min(8.0, recompras_anualizadas))
    shareholder_yield = (
        yield_actual if (es_reit_puro and recompras_anualizadas < 0) else (yield_actual + recompras_anualizadas)
    )

    # --- BPA Y PER FORWARD BLINDADOS ---
    bpa_forward = get_safe("forwardEps", 0.0) or get_safe("epsForward", 0.0)
    origen_fwd = "Consenso analistas (próx. 12M)"
    if bpa_forward == 0 and earnings_est is not None and not earnings_est.empty:
        try:
            for p_col in ["+1y", "0y", "+1q"]:
                if p_col in earnings_est.index and "avg" in earnings_est.columns:
                    val_e = earnings_est.loc[p_col, "avg"]
                    if pd.notna(val_e) and float(val_e) != 0:
                        bpa_forward = float(val_e)
                        origen_fwd = f"Consenso analistas ({p_col})"
                        break
        except Exception:
            pass
    if bpa_forward == 0 and eps_trend is not None and not eps_trend.empty:
        try:
            for p_col in ["+1y", "0y"]:
                if p_col in eps_trend.index and "current" in eps_trend.columns:
                    val_e = eps_trend.loc[p_col, "current"]
                    if pd.notna(val_e) and float(val_e) != 0:
                        bpa_forward = float(val_e)
                        origen_fwd = f"Tendencia EPS ({p_col})"
                        break
        except Exception:
            pass

    per_forward_raw = get_safe("forwardPE", 0.0)
    if bpa_forward == 0 and per_forward_raw > 0 and precio_actual > 0:
        bpa_forward = precio_actual / per_forward_raw
        origen_fwd = "Derivado de PER Forward"
    if bpa_forward == 0 and bpa_trailing > 0:
        cands = []
        if crecimiento_bpa_3y is not None and -20 < crecimiento_bpa_3y < 35:
            cands.append(crecimiento_bpa_3y)
        if revenue_cagr_3y is not None and -15 < revenue_cagr_3y < 25:
            cands.append(revenue_cagr_3y)
        if dgr_5y is not None and 0 < dgr_5y < 20:
            cands.append(dgr_5y)
        tasa_f = max(-10.0, min(18.0, float(np.median(cands)) if cands else 4.0))
        bpa_forward = bpa_trailing * (1.0 + tasa_f / 100.0)
        origen_fwd = f"Estimación DGI ({tasa_f:+.1f}% s/ histórico)"
    if bpa_forward != 0 and fx_rate != 1.0 and origen_fwd.startswith("Consenso"):
        bpa_forward = bpa_forward * fx_rate

    per_forward = per_forward_raw if per_forward_raw > 0 else (precio_actual / bpa_forward if bpa_forward > 0 else 0.0)
    per = per_actual if per_actual > 0 else per_forward
    payout_forward = (forward_dividend / bpa_forward) * 100.0 if bpa_forward > 0 else -1.0

    # ==========================================================================
    # MOTOR ÚNICO DE PUNTUACIÓN (10 PTS CALIDAD + 10 PTS VALORACIÓN = 20 PTS)
    # ==========================================================================
    if es_reit_puro:
        lim_deuda_optima, lim_deuda_aceptable = 5.2, 6.8
    elif es_utility_pura or es_quasi_reit_o_recompras:
        lim_deuda_optima, lim_deuda_aceptable = 3.5, 5.0
    elif es_defensivo or es_telecom:
        lim_deuda_optima, lim_deuda_aceptable = 2.5, 3.8
    else:
        lim_deuda_optima, lim_deuda_aceptable = 1.8, 3.2

    # Pilar 1: Solidez de Balance y Solvencia (Máx 2.0)
    if es_financiera:
        pts_deuda_base = interpolar_puntos(roe, 14.5, 8.0, 1.5, 0.3, inverso=False)
        pts_cob_base = 0.5 if (current_ratio >= 1.0 or roe >= 11.0) else 0.1
    else:
        pts_deuda_base = interpolar_puntos(deuda_ebitda, lim_deuda_optima, lim_deuda_aceptable, 1.4, 0.25, inverso=True)
        u_cob_max = 3.2 if es_reit_puro else 7.5
        u_cob_min = 1.8 if es_reit_puro else 3.0
        pts_cob_base = (
            interpolar_puntos(cobertura_intereses, u_cob_max, u_cob_min, 0.6, 0.1, inverso=False)
            if cobertura_intereses is not None
            else (0.6 if deuda_neta == 0 else 0.15)
        )
    pilar1_pts = min(2.0, round(pts_deuda_base + pts_cob_base, 2))

    # Pilar 2: Cobertura de Caja y Calidad del Beneficio (Máx 2.5)
    if es_financiera and payout_fcf == -1:
        pts_payout_caja = interpolar_puntos(payout_ratio, 45.0, 75.0, 1.6, 0.3, inverso=True) if payout_ratio > 0 else 0.0
    else:
        pts_payout_caja = (
            interpolar_puntos(payout_fcf, payout_limite_fcf, payout_amarillo_fcf, 1.6, 0.3, inverso=True)
            if 0 < payout_fcf < 500
            else 0.0
        )

    if es_reit_puro:
        pts_calidad_beneficio = 0.9 if (0 < payout_fcf <= 82.0) else (0.45 if (0 < payout_fcf <= 92.0) else 0.0)
    else:
        pts_eps_payout = (
            interpolar_puntos(
                payout_ratio,
                55.0 if not es_utility_pura else 72.0,
                82.0 if not es_utility_pura else 90.0,
                0.5,
                0.1,
                inverso=True,
            )
            if payout_ratio > 0
            else 0.0
        )
        pts_conv = (
            interpolar_puntos(cash_conversion_pct, 105.0, 80.0, 0.4, 0.1, inverso=False)
            if cash_conversion_pct is not None
            else 0.2
        )
        pts_calidad_beneficio = pts_eps_payout + pts_conv
    pilar2_pts = min(2.5, round(pts_payout_caja + pts_calidad_beneficio, 2))

    # Pilar 3: Foso Económico (Moat), ROIC y Márgenes (Máx 2.0)
    metrica_rentabilidad = roe if (es_financiera or (roic is None and roe > 0)) else roic
    if es_reit_puro:
        pts_roic_sub = interpolar_puntos(operating_margins, 35.0, 20.0, 0.9, 0.25, inverso=False)
        pts_margen_sub = (
            interpolar_puntos(fcf_margin_pct, 25.0, 12.0, 0.5, 0.15, inverso=False)
            if fcf_margin_pct is not None
            else 0.25
        )
    else:
        pts_roic_sub = (
            interpolar_puntos(metrica_rentabilidad, 15.5, 7.5, 0.9, 0.2, inverso=False)
            if metrica_rentabilidad is not None
            else 0.0
        )
        pts_margen_sub = interpolar_puntos(
            fcf_margin_pct if fcf_margin_pct is not None else operating_margins, 15.0, 6.0, 0.5, 0.1, inverso=False
        )
    pts_rev_sub = interpolar_puntos(revenue_cagr_3y, 5.0, 1.0, 0.6, 0.1, inverso=False) if revenue_cagr_3y is not None else 0.0
    if not estabilidad_margen_ok:
        pts_rev_sub = max(0.0, pts_rev_sub - 0.25)
    pilar3_pts = min(2.0, round(pts_roic_sub + pts_margen_sub + pts_rev_sub, 2))

    # Pilar 4: Historial Weiss, DGR y Consistencia (Máx 2.0)
    racha_efectiva = racha_sin_recortes + (4 if años_pagando >= 25 else (2 if años_pagando >= 15 else 0))
    pts_racha = interpolar_puntos(racha_efectiva, 20.0, 6.0, 1.0, 0.25, inverso=False)
    pts_dgr_base = interpolar_puntos(dgr_5y if dgr_5y is not None else dgr_3y, 7.5, 2.5, 0.7, 0.15, inverso=False)
    pts_reg_r2 = interpolar_puntos(regularidad_div_r2, 88.0, 55.0, 0.3, 0.05, inverso=False)
    pilar4_pts = min(2.0, round(pts_racha + pts_dgr_base + pts_reg_r2, 2))
    if fatiga_dividendo:
        pilar4_pts = max(0.0, round(pilar4_pts - 0.35, 2))

    # Pilar 5: Asignación de Capital y Crecimiento/Acción (Máx 1.5)
    if es_reit_puro:
        crec_reit_ref = crecimiento_fcf_sh_3y if crecimiento_fcf_sh_3y is not None else (dgr_5y or 0.0)
        pilar5_pts = interpolar_puntos(crec_reit_ref, 4.5, 1.0, 1.5, 0.35, inverso=False)
    else:
        pts_rec_sub = interpolar_puntos(recompras_anualizadas, 2.2, 0.2, 0.65, 0.15, inverso=False)
        crec_ps_ref = (
            crecimiento_fcf_sh_3y if (crecimiento_fcf_sh_3y is not None and crecimiento_bpa_3y is None) else crecimiento_bpa_3y
        )
        if crecimiento_bpa_3y is not None and crecimiento_fcf_sh_3y is not None:
            crec_ps_ref = max(crecimiento_bpa_3y, crecimiento_fcf_sh_3y * 0.85)
        pts_bpa_sub = interpolar_puntos(crec_ps_ref, 7.0, 2.0, 0.85, 0.2, inverso=False) if crec_ps_ref is not None else 0.0
        pilar5_pts = min(1.5, round(pts_rec_sub + pts_bpa_sub, 2))

    # Banderas Rojas y Penalizaciones
    banderas_rojas = []
    penalizacion_calidad = 0.0

    if not es_financiera and payout_fcf > 100.0:
        banderas_rojas.append(
            f"🚨 **Dividendo No Cubierto por Caja (Payout {etiqueta_fcf}: {f_num(payout_fcf, 0)}%):** "
            "Reparte más de lo que genera en caja libre."
        )
        penalizacion_calidad += 1.0
    elif not es_financiera and payout_fcf > payout_amarillo_fcf:
        banderas_rojas.append(
            f"⚠️ **Payout {etiqueta_fcf} Ajustado ({f_num(payout_fcf, 0)}%):** Margen estrecho ante desaceleración."
        )
        penalizacion_calidad += 0.3

    crec_fund_comp = crecimiento_fcf_sh_3y if es_reit_puro else crecimiento_bpa_3y
    if dgr_5y is not None and crec_fund_comp is not None and dgr_5y > 4.0 and (dgr_5y - crec_fund_comp) > 5.5 and payout_fcf > 68.0:
        banderas_rojas.append(
            f"⚠️ **Crecimiento por Expansión de Payout:** El dividendo sube al {f_num(dgr_5y, 1)}%/año "
            f"frente a un crecimiento operativo del {f_num(crec_fund_comp, 1)}%/año."
        )
        penalizacion_calidad += 0.4

    if dgr_1y is not None and dgr_1y < -0.5:
        banderas_rojas.append(
            f"🚨 **Recorte o Merma Reciente del Dividendo ({f_num(dgr_1y, 1)}%):** Ruptura de la regla de oro de Weiss."
        )
        penalizacion_calidad += 1.2
    elif fatiga_dividendo:
        banderas_rojas.append(
            f"⚠️ **Fatiga del Dividendo:** Última subida ({f_num(dgr_1y, 1)}%) inferior a la mitad de su media 5A ({f_num(dgr_5y, 1)}%)."
        )

    if not es_reit_puro and recompras_anualizadas < -1.8:
        banderas_rojas.append(
            f"⚠️ **Dilución del Accionista (+{f_num(-recompras_anualizadas, 1)}%/año de acciones):** Emisión recurrente."
        )
        penalizacion_calidad += 0.4
    elif es_reit_puro and recompras_anualizadas < -4.0 and (crecimiento_fcf_sh_3y is not None and crecimiento_fcf_sh_3y < 0.5):
        banderas_rojas.append(
            f"🚨 **Dilución Destructiva en REIT:** Emite capital al {f_num(-recompras_anualizadas, 1)}%/año sin crecer FFO/acción."
        )
        penalizacion_calidad += 0.8

    if not es_financiera and cobertura_intereses is not None and cobertura_intereses < (1.6 if es_reit_puro else 2.5):
        banderas_rojas.append(
            f"🚨 **Presión Financiera (Cobertura Intereses {f_num(cobertura_intereses, 1)}x):** Coste elevado de deuda."
        )
        penalizacion_calidad += 0.7

    score_calidad = max(1.0, min(10.0, round(pilar1_pts + pilar2_pts + pilar3_pts + pilar4_pts + pilar5_pts - penalizacion_calidad, 1)))

    # Safety Score (0-100)
    safety_pts = int(
        round(
            (pilar1_pts / 2.0) * 30.0
            + (pilar2_pts / 2.5) * 35.0
            + (pilar4_pts / 2.0) * 20.0
            + (pilar3_pts / 2.0) * 15.0
            - (penalizacion_calidad * 12.0)
        )
    )
    safety_score = max(5, min(99, safety_pts))
    if safety_score >= 81:
        safety_label, safety_color, safety_cls = "MUY SEGURO", "#21c354", "badge-verde"
    elif safety_score >= 61:
        safety_label, safety_color, safety_cls = "SEGURO", "#00d4ff", "badge-azul"
    elif safety_score >= 41:
        safety_label, safety_color, safety_cls = "VIGILAR", "#faca2b", "badge-ambar"
    else:
        safety_label, safety_color, safety_cls = "RIESGO RECORTE", "#ff4b4b", "badge-rojo"

    # Estatus histórico y Arquetipo DGI
    if racha_sin_recortes >= 45 or años_pagando >= 50:
        estatus_div_txt = "👑 Dividend King / Histórico"
    elif racha_sin_recortes >= 25:
        estatus_div_txt = "🛡️ Dividend Aristocrat (25+ Años)"
    elif racha_sin_recortes >= 10:
        estatus_div_txt = "⚔️ Dividend Contender (10-24A)"
    elif racha_sin_recortes >= 5:
        estatus_div_txt = "🌱 Dividend Challenger (5-9A)"
    else:
        estatus_div_txt = "🔄 Racha Corta (<5A)"

    dgr_ref_arq = dgr_5y if dgr_5y is not None else (dgr_3y or 0.0)
    if yield_actual < 2.4 and dgr_ref_arq >= 8.5 and score_calidad >= 7.0:
        arquetipo_dgi = "🚀 Compounder Alto Crecimiento"
        arquetipo_desc = "Yield inicial contenido pero alta velocidad de capitalización y reinversión."
    elif 2.2 <= yield_actual <= 4.8 and dgr_ref_arq >= 4.5 and score_calidad >= 6.5:
        arquetipo_dgi = "💎 Core Blue-Chip (Zona Dulce Weiss)"
        arquetipo_desc = "Equilibrio óptimo entre renta actual sólida y crecimiento compuesto superior a la inflación."
    elif yield_actual > 4.2 and dgr_ref_arq >= 1.5 and safety_score >= 55:
        arquetipo_dgi = "🐄 Vaca Lechera (Renta Alta)"
        arquetipo_desc = "Prioriza generación inmediata de cashflow con subidas moderadas."
    else:
        arquetipo_dgi = "⚠️ Cíclica / Crecimiento Lento"
        arquetipo_desc = "Exige comprar exclusivamente con amplio margen de seguridad en el Suelo P95."

    # --- SCORE DE VALORACIÓN (10 PTS) ---
    if yield_actual >= yield_infravalorado:
        pts_yield = 4.0
    elif yield_actual >= yield_medio:
        pts_yield = interpolar_puntos(yield_actual, yield_infravalorado, yield_medio, 4.0, 1.8, inverso=False)
    elif yield_actual >= yield_sobrevalorado:
        pts_yield = interpolar_puntos(yield_actual, yield_medio, yield_sobrevalorado, 1.8, 0.0, inverso=False)
    else:
        pts_yield = 0.0

    tasas_crec_negocio = [x for x in [dgr_5y, revenue_cagr_3y, crecimiento_bpa_3y] if x is not None]
    crec_negocio_val = float(np.median(tasas_crec_negocio)) if tasas_crec_negocio else 2.0
    if revenue_cagr_3y is not None and revenue_cagr_3y < 0.5:
        crec_negocio_val = min(crec_negocio_val, 1.5)

    prima_calidad = 1.5 if score_calidad >= 8.0 else (0.0 if score_calidad >= 6.5 else -1.5)
    mult_optimo = float(np.clip(8.5 + max(0.0, crec_negocio_val) * 0.9 + prima_calidad, 8.0, 18.5))
    mult_aceptable = mult_optimo + 7.0

    if es_financiera and p_fcf <= 0:
        pts_pfcf = interpolar_puntos(price_to_book, 1.1, 2.0, 2.5, 0.4, inverso=True) if price_to_book > 0 else 0.0
    else:
        pts_pfcf = (
            interpolar_puntos(p_fcf, 15.0 if es_reit_puro else mult_optimo, 22.0 if es_reit_puro else mult_aceptable, 2.5, 0.4, inverso=True)
            if p_fcf > 0
            else 0.0
        )

    multiplo_per_eval = p_fcf if (es_reit_puro and p_fcf > 0) else per
    pts_per = (
        interpolar_puntos(multiplo_per_eval, mult_optimo + 0.5, mult_aceptable + 1.0, 2.0, 0.3, inverso=True)
        if multiplo_per_eval > 0
        else 0.0
    )

    if (es_utility_pura or es_telecom or es_reit_puro) and yield_actual > 4.0:
        chowder_target = 8.0
        criterio_chowder_txt = "Sector Regulado / REIT / Utility con Yield > 4,0% (Meta ≥ 8,0)"
    elif yield_actual >= 3.0:
        chowder_target = 12.0
        criterio_chowder_txt = "Yield Inicial ≥ 3,0% (Meta estándar ≥ 12,0)"
    else:
        chowder_target = 15.0
        criterio_chowder_txt = "Yield Inicial < 3,0% (Meta exigente ≥ 15,0 por alto crecimiento)"

    chowder_5y = (yield_actual + dgr_5y) if dgr_5y is not None else None
    chowder_neto = ((yield_actual * net_mult) + dgr_5y) if dgr_5y is not None else None
    yield_req_chowder = (chowder_target - dgr_5y) if dgr_5y is not None else None
    precio_obj_chowder = (forward_dividend / yield_req_chowder) * 100.0 if (yield_req_chowder and yield_req_chowder > 0) else None

    if dgr_5y is not None:
        if dgr_5y < 1.5 or (dgr_1y is not None and dgr_1y <= 0):
            pts_chowder = 0.0
        else:
            pts_chowder = interpolar_puntos(min(yield_actual, 6.5) + dgr_5y, chowder_target, chowder_target - 3.0, 1.5, 0.3, inverso=False)
    else:
        pts_chowder = 0.0

    score_val = min(10.0, round(pts_yield + pts_pfcf + pts_per + pts_chowder, 1))
    score_total_20 = round(score_calidad + score_val, 1)

    posible_trampa_valor = (precio_actual <= precio_acumulacion) and (
        score_calidad < 5.5
        or safety_score < 45
        or (not es_financiera and payout_fcf > 95.0)
        or (dgr_1y is not None and dgr_1y < -2.0)
    )

    # Disciplina de Precio Máximo de Entrada según Calidad (Geraldine Weiss)
    if score_calidad >= 8.0 and safety_score >= 70:
        precio_objetivo_calidad = precio_acumulacion
        regla_entrada_calidad = "Calidad Élite (≥8,0): Máximo entrada en Zona Acumulación (P90). Nunca a Precio Justo."
    elif score_calidad >= 6.5 and safety_score >= 55:
        precio_objetivo_calidad = round((precio_acumulacion + precio_compra) / 2.0, 2)
        regla_entrada_calidad = "Calidad Sólida (6,5–7,9): Entrada óptima entre P90 y Suelo Estricto P95."
    else:
        precio_objetivo_calidad = precio_compra
        regla_entrada_calidad = "Calidad Moderada (<6,5): Exige Margen de Seguridad Máximo en Suelo Estricto (P95)."

    dist_obj_calidad_pct = ((precio_actual - precio_objetivo_calidad) / precio_objetivo_calidad) * 100.0 if precio_objetivo_calidad > 0 else 0.0

    # --- AUDITORÍA YAHOO ---
    alertas_yahoo = (
        []
        if manual_activo
        else auditar_integridad_yahoo(divs_para_bandas[divs_para_bandas.index < año_actual], forward_dividend, fd_yahoo_raw, tr_yahoo_raw, sym)
    )

    # --- MOTOR BOGLE-WEISS (5A) Y SIMULACIÓN DE ORDEN ---
    candidatos_bogle = [x for x in [dgr_5y, dgr_periodo, crecimiento_bpa_3y] if x is not None]
    crec_bogle = max(-5.0, min(14.0, float(np.median(candidatos_bogle)) if candidatos_bogle else 3.0))
    reversion_weiss = (((precio_justo / precio_actual) ** (1 / 5)) - 1.0) * 100.0 if (precio_actual > 0 and precio_justo > 0) else 0.0
    reversion_weiss_acotada = max(-15.0, min(20.0, reversion_weiss))
    retorno_bogle_bruto = yield_actual + crec_bogle + reversion_weiss_acotada
    retorno_bogle_neto = (yield_actual * net_mult) + crec_bogle + reversion_weiss_acotada

    acc_hoy = capital_simulado / precio_actual if precio_actual > 0 else 0.0
    acc_enteras_hoy = int(capital_simulado // precio_actual) if precio_actual > 0 else 0
    sobrante_hoy = capital_simulado - (acc_enteras_hoy * precio_actual)
    div_bruto_hoy = acc_hoy * forward_dividend
    div_neto_hoy = div_bruto_hoy * net_mult
    cobro_pago_hoy = div_neto_hoy / pagos_por_año

    acc_suelo = capital_simulado / precio_compra if precio_compra > 0 else 0.0
    acc_enteras_suelo = int(capital_simulado // precio_compra) if precio_compra > 0 else 0
    div_bruto_suelo = acc_suelo * forward_dividend
    div_neto_suelo = div_bruto_suelo * net_mult
    cobro_pago_suelo = div_neto_suelo / pagos_por_año
    extra_anual_esperar = div_neto_suelo - div_neto_hoy
    anios_recup_1_pago = (cobro_pago_hoy / extra_anual_esperar) if extra_anual_esperar > 0.05 else 99.0

    divs_netos_5a = sum(div_neto_hoy * ((1 + max(0.0, crec_bogle) / 100.0) ** a) for a in range(1, 6))
    val_5a_sin_rev = capital_simulado * ((1 + crec_bogle / 100.0) ** 5)
    precio_5a_weiss = precio_justo * ((1 + crec_bogle / 100.0) ** 5)
    val_5a_con_rev = acc_hoy * precio_5a_weiss

    # ==========================================================================
    # CABECERA EJECUTIVA + NAVEGACIÓN INTERNA + VEREDICTO
    # ==========================================================================
    if es_reit_puro:
        tipo_empresa_txt = "🏢 REIT / Inmobiliario (FFO)"
    elif es_quasi_reit_o_recompras:
        tipo_empresa_txt = "🍔 Franquicia / Recompras"
    elif es_financiera:
        tipo_empresa_txt = "🏦 Financiero / Seguros (ROE)"
    elif es_regulada_o_reit:
        tipo_empresa_txt = "⚡ Regulado / Utility"
    else:
        tipo_empresa_txt = "🏭 Industrial / General"

    txt_exdiv = f"Últ. Ex-Div: {dividendos.index[-1].strftime('%d/%m/%Y')}" if not dividendos.empty else "Sin fecha Ex-Div"
    ex_div_ts = info.get("exDividendDate")
    if pd.notna(ex_div_ts) and ex_div_ts is not None:
        try:
            ex_dt = pd.to_datetime(ex_div_ts, unit="s").tz_localize(None).normalize()
            dias_ex = (ex_dt - hoy_ts).days
            if dias_ex > 0:
                txt_exdiv = f"📅 Ex-Div en {dias_ex}d ({ex_dt.strftime('%d/%m/%Y')})"
            elif dias_ex == 0:
                txt_exdiv = f"🚨 HOY Ex-Div ({ex_dt.strftime('%d/%m/%Y')})"
            else:
                txt_exdiv = f"Ex-Div: {ex_dt.strftime('%d/%m/%Y')} (hace {abs(dias_ex)}d)"
        except Exception:
            pass

    aviso_fx = f" · 💱 FX {curr_fin}→{currency} ({f_num(fx_rate, 3)})" if fx_rate != 1.0 else ""
    hora_str = ahora_madrid.strftime("%H:%M")

    st.markdown(
        f"""
        <div class="notranslate" translate="no" style="background:#16191F; border:1px solid #2A2F3A; border-radius:12px; padding:14px 18px; margin-bottom:10px;">
            <div style="display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:8px; margin-bottom:6px;">
                <div style="font-size:1.38rem; font-weight:800; color:#f9fafb; line-height:1.2;">
                    {nombre_empresa} <span style="color:#00d4ff;">({ticker_symbol})</span>
                </div>
                <div style="display:flex; gap:6px; flex-wrap:wrap; align-items:center;">
                    <span class="badge-azul">{tipo_empresa_txt}</span>
                    <span class="badge-morado">{arquetipo_dgi}</span>
                    <span class="{safety_cls}">🛡️ Cupón: {safety_score}/100 ({safety_label})</span>
                </div>
            </div>
            <div style="font-size:0.84rem; color:#9ca3af; line-height:1.5;">
                <strong style="color:#e5e7eb;">{sector_final}</strong> · {estatus_div_txt} ·
                Dividendo anual: <strong style="color:#f9fafb;">{f_num(forward_dividend, 2, sym)}</strong> ({nombre_frecuencia}) ·
                <span style="color:#e040fb; font-weight:600;">{txt_exdiv}</span> ·
                Shareholder Yield: <strong style="color:#21c354;">{f_num(shareholder_yield, 2, '%')}</strong> ·
                Fiscalidad ({pais_nombre}): <strong style="color:#e5e7eb;">{f_num(fiscal['efectivo'], 1, '%')}</strong> ({fiscal['etiqueta_corta']}) ·
                Cierre {fecha_ultimo_str} ({hora_str}h){aviso_fx}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Navegación rápida dentro de la página única
    st.markdown(
        """
        <div class="quick-nav notranslate" translate="no">
            <a href="#sec-entrada">1. 🎯 Entrada Weiss & Plan</a>
            <a href="#sec-calidad">2. 🛡️ Calidad Blue-Chip (5 Pilares)</a>
            <a href="#sec-salud">3. 📊 Salud Financiera & Gráficos</a>
            <a href="#sec-chowder">4. 🥣 Chowder & Proyección 15A</a>
            <a href="#sec-tecnico">5. 🔎 Timing Técnico (Francotirador)</a>
            <a href="#sec-datos">6. 📋 Auditoría, Fiscalidad & CSV</a>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 4 Tarjetas Ejecutivas de Decisión Instantánea
    c_cal = "#21c354" if score_calidad >= 8.0 else ("#faca2b" if score_calidad >= 6.0 else "#ff4b4b")
    c_val = "#21c354" if score_val >= 7.0 else ("#faca2b" if score_val >= 4.2 else "#ff4b4b")
    c_obj = "#21c354" if precio_actual <= precio_objetivo_calidad else ("#faca2b" if precio_actual <= precio_objetivo_calidad * 1.07 else "#ff4b4b")
    c_tot = "#21c354" if score_total_20 >= 14.5 else ("#00d4ff" if score_total_20 >= 11.5 else ("#faca2b" if score_total_20 >= 9.0 else "#ff4b4b"))

    st.markdown(
        f"""
        <div class="exec-grid notranslate" translate="no">
            <div class="card-kpi" style="--accent:{c_cal}; --val-color:{c_cal};">
                <div class="card-kpi-label">🛡️ Calidad Blue-Chip Weiss</div>
                <div class="card-kpi-val">{f_num(score_calidad, 1)} / 10</div>
                <div class="card-kpi-mid">Seguridad cupón: <strong style="color:{safety_color};">{safety_score}/100</strong></div>
                <div class="card-kpi-sub">{'Negocio sobresaliente' if score_calidad >= 8 else ('Sólido con buen precio' if score_calidad >= 6 else 'Calidad débil / vigilar')}</div>
            </div>
            <div class="card-kpi" style="--accent:{c_val}; --val-color:{c_val};">
                <div class="card-kpi-label">🏷️ Valoración & Entrada DGI</div>
                <div class="card-kpi-val">{f_num(score_val, 1)} / 10</div>
                <div class="card-kpi-mid">Yield Perc. <strong>{f_num(percentil_yield_actual, 0)}%</strong> · Chowder: <strong>{f_num(chowder_5y, 1) if chowder_5y is not None else 'N/D'}</strong></div>
                <div class="card-kpi-sub">{'Oportunidad clara' if score_val >= 7 else ('Valoración razonable' if score_val >= 4.2 else 'Cotización exigente')}</div>
            </div>
            <div class="card-kpi" style="--accent:{c_obj}; --val-color:{c_obj};">
                <div class="card-kpi-label">🎯 Precio Máximo de Entrada</div>
                <div class="card-kpi-val">{f_num(precio_objetivo_calidad, 2, sym)}</div>
                <div class="card-kpi-mid">Hoy: <strong>{f_num(precio_actual, 2, sym)}</strong> ({f_num(dist_obj_calidad_pct, 1, '%', True)})</div>
                <div class="card-kpi-sub">{'✅ En zona de entrada Weiss' if precio_actual <= precio_objetivo_calidad else '⏳ Esperar corrección'}</div>
            </div>
            <div class="card-kpi" style="--accent:{c_tot}; --val-color:{c_tot};">
                <div class="card-kpi-label">⭐ Nota Global DGI</div>
                <div class="card-kpi-val">{f_num(score_total_20, 1)} / 20</div>
                <div class="card-kpi-mid">Bogle 5A: <strong>{f_num(retorno_bogle_neto, 1, '%/año', True)}</strong> neto</div>
                <div class="card-kpi-sub">Calidad ({f_num(score_calidad, 1)}) + Valoración ({f_num(score_val, 1)})</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Veredicto Principal Geraldine Weiss
    if posible_trampa_valor:
        st.error(
            "🚨 **VEREDICTO WEISS — ALERTA DE TRAMPA DE VALOR (VALUE TRAP):** "
            f"Cotiza con Yield alto ({f_num(yield_actual, 2, '%')}), pero su Calidad Blue-Chip es baja ({f_num(score_calidad, 1)}/10) "
            "o la cobertura de caja está comprometida. Riesgo real de recorte del dividendo."
        )
    elif precio_actual <= precio_compra and score_calidad >= 7.5:
        st.success(
            f"💎 **VEREDICTO WEISS — COMPRA FUERTE (CONVICCIÓN MÁXIMA):** Empresa Blue-Chip ({f_num(score_calidad, 1)}/10) "
            f"cotizando un {f_num(abs(dist_suelo_pct), 1)}% por debajo de su Suelo Estricto ({f_num(precio_compra, 2, sym)})."
        )
    elif precio_actual <= precio_acumulacion and score_calidad >= 7.5:
        st.success(
            f"🟢 **VEREDICTO WEISS — ZONA DE ACUMULACIÓN BLUE-CHIP:** Alta calidad ({f_num(score_calidad, 1)}/10) "
            f"dentro del percentil 90 de Yield histórico ({f_num(precio_acumulacion, 2, sym)}). Margen de seguridad sólido para entrar por tramos."
        )
    elif precio_actual <= precio_compra:
        st.warning(
            f"🟡 **VEREDICTO WEISS — EN SUELO DE COMPRA (CALIDAD MODERADA {f_num(score_calidad, 1)}/10):** "
            f"Cotiza bajo su Suelo ({f_num(precio_compra, 2, sym)}), pero revisa los pilares de deuda, payout y crecimiento antes de entrar."
        )
    elif precio_actual <= precio_justo and score_calidad >= 8.0:
        st.info(
            f"⏳ **VEREDICTO WEISS — ESPERAR DESCUENTO REAL:** Cotiza bajo su Precio Justo ({f_num(precio_justo, 2, sym)}), "
            f"pero la disciplina Weiss exige descuento contrastado. Tu techo de entrada es **{f_num(precio_objetivo_calidad, 2, sym)}** (P90)."
        )
    elif precio_actual >= precio_venta:
        st.error(
            f"🔴 **VEREDICTO WEISS — SOBREVALORACIÓN EXTREMA:** Supera el Techo Histórico ({f_num(precio_venta, 2, sym)}). "
            "No comprar; valorar rotación si el negocio pierde tracción."
        )
    else:
        st.info(
            f"⏳ **VEREDICTO WEISS — MANTENER / PACIENCIA:** Cotiza a **{f_num(precio_actual, 2, sym)}** "
            f"({f_num(pct_actual_vs_media, 1, '%', True)} vs Precio Justo). Precio objetivo ajustado por calidad: **{f_num(precio_objetivo_calidad, 2, sym)}**."
        )

    # Alertas solo si existen (sin ruido visual cuando todo está limpio)
    if alertas_yahoo:
        st.markdown(
            "<div class='data-warning'>🚨 <b>Posible histórico incompleto en Yahoo Finance:</b><br>"
            + "<br>".join(f"• {a}" for a in alertas_yahoo)
            + "<br><i>Solución: ⚙️ Ajustes → Sustituir histórico anual de dividendos.</i></div>",
            unsafe_allow_html=True,
        )
    if fiscal["exceso_no_deducible"] > 0.01:
        st.markdown(
            f"<div class='tax-warning'>⚠️ <b>Doble retención en origen ({pais_nombre}):</b> retiene <b>{ret_origen:g}%</b> "
            f"(deducible CDI: <b>{fiscal['deducible_cdi']:g}%</b> · merma no recuperada: <b>{fiscal['exceso_no_deducible']:g}%</b>). "
            f"Carga efectiva: <b>{f_num(fiscal['efectivo'], 2, '%')}</b> ({fiscal['etiqueta_corta']}).</div>",
            unsafe_allow_html=True,
        )
    if banderas_rojas:
        for rf in banderas_rojas:
            st.warning(rf)

    # ==========================================================================
    # SECCIÓN 1: PUNTOS DE ENTRADA — ESTRATEGIA GERALDINE WEISS
    # ==========================================================================
    section_header(
        "sec-entrada",
        "SECCIÓN 1",
        "🎯 Puntos de Entrada — Canales de Geraldine Weiss",
        f"Ventana {años_analisis} años · Extremos {etiqueta_ext} · Dividendo {f_num(forward_dividend, 2, sym)}",
    )

    color_actual = (
        "#21c354"
        if precio_actual <= precio_compra
        else ("#00d4ff" if precio_actual <= precio_acumulacion else ("#ff4b4b" if precio_actual >= precio_venta else "#faca2b"))
    )
    txt_vs_media = (
        f"Descuento {f_num(abs(pct_actual_vs_media), 1)}% vs Media"
        if pct_actual_vs_media <= 0
        else f"Sobreprecio +{f_num(pct_actual_vs_media, 1)}% vs Media"
    )

    st.markdown(
        f"""
        <div class="grid-precios-weiss notranslate" translate="no">
            <div class="card-kpi" style="--accent:{color_actual}; --val-color:{color_actual};">
                <div class="card-kpi-label">Cotización en Vivo</div>
                <div class="card-kpi-val">{f_num(precio_actual, 2, sym)}</div>
                <div class="card-kpi-mid" style="color:{color_actual}; font-weight:700;">Yield: {f_num(yield_actual, 2, '%')} bruto</div>
                <div class="card-kpi-sub">Neto: {f_num(yield_actual * net_mult, 2, '%')} · {txt_vs_media}</div>
            </div>
            <div class="card-kpi" style="--accent:#21c354; --val-color:#21c354;">
                <div class="card-kpi-label">Suelo Estricto (P95)</div>
                <div class="card-kpi-val">{f_num(precio_compra, 2, sym)}</div>
                <div class="card-kpi-mid" style="color:#21c354; font-weight:700;">Yield: {f_num(yield_infravalorado, 2, '%')} bruto</div>
                <div class="card-kpi-sub">Neto: {f_num(yield_infravalorado * net_mult, 2, '%')} · {f_num(pct_infra_vs_media, 1, '%')} vs Media</div>
            </div>
            <div class="card-kpi" style="--accent:#00d4ff; --val-color:#00d4ff;">
                <div class="card-kpi-label">Acumulación (P90)</div>
                <div class="card-kpi-val">{f_num(precio_acumulacion, 2, sym)}</div>
                <div class="card-kpi-mid" style="color:#00d4ff; font-weight:700;">Yield: {f_num(yield_acumulacion, 2, '%')} bruto</div>
                <div class="card-kpi-sub">Neto: {f_num(yield_acumulacion * net_mult, 2, '%')} · Entrada Blue-Chips ({f_num(pct_acum_vs_media, 1, '%')})</div>
            </div>
            <div class="card-kpi" style="--accent:#faca2b; --val-color:#faca2b;">
                <div class="card-kpi-label">Precio Justo ({años_analisis}A)</div>
                <div class="card-kpi-val">{f_num(precio_justo, 2, sym)}</div>
                <div class="card-kpi-mid" style="color:#faca2b; font-weight:700;">Yield: {f_num(yield_medio, 2, '%')} bruto</div>
                <div class="card-kpi-sub">Neto: {f_num(yield_medio * net_mult, 2, '%')} · Imán Reversión Media</div>
            </div>
            <div class="card-kpi" style="--accent:#ff4b4b; --val-color:#ff4b4b;">
                <div class="card-kpi-label">Techo Venta (P05)</div>
                <div class="card-kpi-val">{f_num(precio_venta, 2, sym)}</div>
                <div class="card-kpi-mid" style="color:#ff4b4b; font-weight:700;">Yield: {f_num(yield_sobrevalorado, 2, '%')} bruto</div>
                <div class="card-kpi-sub">Neto: {f_num(yield_sobrevalorado * net_mult, 2, '%')} · +{f_num(pct_sobre_vs_media, 1, '%')} vs Media</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Termómetro del Canal de Weiss
    if precio_venta > precio_compra:
        pos_canal = ((precio_actual - precio_compra) / (precio_venta - precio_compra)) * 100.0
        pos_clamp = max(2.0, min(98.0, pos_canal))
        if pos_canal > 100:
            etiq_pos, borde_b = f"📍 <strong style='color:#ff4b4b;'>{f_num(pos_canal, 0)}% (Sobre Techo)</strong>", "#ff4b4b"
        elif pos_canal < 0:
            etiq_pos, borde_b = f"📍 <strong style='color:#21c354;'>{f_num(pos_canal, 0)}% (Bajo Suelo Compra)</strong>", "#21c354"
        else:
            etiq_pos, borde_b = f"📍 <strong>Posición en Canal: {f_num(pos_canal, 0)}%</strong>", color_actual

        st.markdown(
            f"""
            <div class="notranslate" translate="no" style="background:#16191F; border:1px solid #2A2F3A; padding:10px 14px; border-radius:10px; margin-bottom:14px;">
                <div style="display:flex; justify-content:space-between; flex-wrap:wrap; gap:6px; font-size:0.80rem; color:#bbb; margin-bottom:7px;">
                    <span>🟢 Suelo P95 ({f_num(precio_compra, 2, sym)})</span>
                    <span>🔵 Acumulación P90 ({f_num(precio_acumulacion, 2, sym)})</span>
                    <span>{etiq_pos}</span>
                    <span>🟡 Justo ({f_num(precio_justo, 2, sym)})</span>
                    <span>🔴 Techo P05 ({f_num(precio_venta, 2, sym)})</span>
                </div>
                <div style="position:relative; height:10px; border-radius:5px; background:linear-gradient(90deg, #21c354 0%, #00d4ff 22%, #faca2b 50%, #ff9100 78%, #ff4b4b 100%);">
                    <div style="position:absolute; left:{pos_clamp:.1f}%; top:-5px; width:20px; height:20px; background:white; border:4px solid {borde_b}; border-radius:50%; transform:translateX(-50%); box-shadow:0 0 6px rgba(0,0,0,0.6);"></div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Gráfico Principal: Bandas Históricas de Geraldine Weiss
    col_gw_t, col_gw_r = st.columns([2.6, 1.1])
    with col_gw_t:
        st.markdown(f"#### 📈 Bandas Históricas de Valoración Weiss ({años_analisis} Años)")
    with col_gw_r:
        modo_graf_weiss = st.radio(
            "Modo gráfico Weiss",
            options=["📈 Línea", "📊 Barras"],
            index=0,
            horizontal=True,
            key=f"modo_w_{ticker_symbol}",
            label_visibility="collapsed",
        )

    df_graf = historial_analisis[["Close", "Div_Anual"]].copy()
    df_graf["Banda_Compra"] = (df_graf["Div_Anual"] / yield_infravalorado) * 100.0
    df_graf["Banda_Acum"] = (df_graf["Div_Anual"] / yield_acumulacion) * 100.0
    df_graf["Banda_Justo"] = (df_graf["Div_Anual"] / yield_medio) * 100.0
    df_graf["Banda_Venta"] = (df_graf["Div_Anual"] / yield_sobrevalorado) * 100.0

    fig_weiss = go.Figure()
    fig_weiss.add_trace(
        go.Scatter(x=df_graf.index, y=df_graf["Banda_Compra"], name=f"Suelo Compra ({f_num(yield_infravalorado, 2, '%')})", line=dict(color="#21c354", width=2.0, shape="hv"))
    )
    fig_weiss.add_trace(
        go.Scatter(x=df_graf.index, y=df_graf["Banda_Acum"], name=f"Acumulación P90 ({f_num(yield_acumulacion, 2, '%')})", line=dict(color="#00d4ff", width=1.2, dash="dot", shape="hv"))
    )
    fig_weiss.add_trace(
        go.Scatter(
            x=df_graf.index,
            y=df_graf["Banda_Justo"],
            name=f"Precio Justo ({f_num(yield_medio, 2, '%')})",
            line=dict(color="rgba(255,255,255,0.55)", width=1.4, dash="dash", shape="hv"),
            fill="tonexty",
            fillcolor="rgba(33, 195, 84, 0.08)",
        )
    )
    fig_weiss.add_trace(
        go.Scatter(
            x=df_graf.index,
            y=df_graf["Banda_Venta"],
            name=f"Techo Venta ({f_num(yield_sobrevalorado, 2, '%')})",
            line=dict(color="#ff4b4b", width=2.0, shape="hv"),
            fill="tonexty",
            fillcolor="rgba(255, 75, 75, 0.08)",
        )
    )

    if "Barras" in modo_graf_weiss and {"Open", "High", "Low", "Close"}.issubset(historial_analisis.columns):
        fig_weiss.add_trace(
            go.Ohlc(
                x=historial_analisis.index,
                open=historial_analisis["Open"],
                high=historial_analisis["High"],
                low=historial_analisis["Low"],
                close=historial_analisis["Close"],
                name="Cotización (Barras OHLC)",
                increasing_line_color="#21c354",
                decreasing_line_color="#ff4b4b",
            )
        )
    else:
        fig_weiss.add_trace(
            go.Scatter(x=df_graf.index, y=df_graf["Close"], name="Cotización Real", line=dict(color="#faca2b", width=2.6))
        )

    fig_weiss.update_layout(
        template="plotly_dark",
        yaxis_title=f"Precio ({sym})",
        yaxis_type="log" if escala_log else "linear",
        height=430,
        margin=dict(l=0, r=0, t=12, b=0),
        hovermode="x unified",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis_rangeslider_visible=False,
        legend=dict(orientation="h", yanchor="top", y=-0.12, xanchor="center", x=0.5),
    )
    fig_weiss.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])])
    st.plotly_chart(fig_weiss, use_container_width=True)

    # Estadísticas de toques históricos
    is_compra = df_graf["Close"] <= df_graf["Banda_Compra"]
    toques_compra = int((is_compra & ~is_compra.shift(1, fill_value=False)).sum())
    is_venta = df_graf["Close"] >= df_graf["Banda_Venta"]
    toques_venta = int((is_venta & ~is_venta.shift(1, fill_value=False)).sum())

    def _format_last(series_bool, active_col):
        if series_bool.sum() == 0:
            return "Nunca", "#aaa"
        if series_bool.iloc[-1]:
            return "Ahora", active_col
        days_d = (hoy_ts - series_bool[series_bool].index[-1]).days
        if days_d < 30:
            return f"hace {days_d} días", "#ddd"
        if days_d < 365:
            return f"hace {days_d // 30} meses", "#ddd"
        return f"hace {f_num(days_d / 365.25, 1)} años", "#ddd"

    str_ult_c, col_ult_c = _format_last(is_compra, "#21c354")
    str_ult_v, col_ult_v = _format_last(is_venta, "#ff4b4b")
    dist_txt = (
        f"ya cotiza un <strong>{f_num(abs(dist_suelo_pct), 1)}% por debajo del Suelo P95</strong>"
        if dist_suelo_pct <= 0
        else f"necesita corregir un <strong>-{f_num(caida_necesaria_suelo_pct, 1)}%</strong> para tocar el Suelo P95 ({f_num(precio_compra, 2, sym)})"
    )
    st.markdown(
        f"""
        <div class="explicacion-graf notranslate" translate="no">
            <div style="display:flex; justify-content:space-between; flex-wrap:wrap; gap:10px; border-bottom:1px solid rgba(255,255,255,0.1); padding-bottom:6px; margin-bottom:6px;">
                <span>🟢 <strong>Toques Suelo Compra ({años_analisis}A):</strong> <strong style="color:#21c354;">{toques_compra} veces</strong> (Última: <strong style="color:{col_ult_c};">{str_ult_c}</strong>)</span>
                <span>🔴 <strong>Toques Techo Venta ({años_analisis}A):</strong> <strong style="color:#ff4b4b;">{toques_venta} veces</strong> (Última: <strong style="color:{col_ult_v};">{str_ult_v}</strong>)</span>
            </div>
            💡 <strong>Lectura Weiss:</strong> Cotiza a <strong>{f_num(precio_actual, 2, sym)}</strong> ({txt_vs_media}) y {dist_txt}. Su Yield ({f_num(yield_actual, 2, '%')} bruto) supera al <strong>{f_num(percentil_yield_actual, 1)}%</strong> de las sesiones de los últimos {años_analisis} años.
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Plan Táctico de Ejecución (Simulación de Orden + Bogle 5A + 3 Tramos)
    b_tot_cls = "badge-verde" if retorno_bogle_bruto >= 10.0 else ("badge-ambar" if retorno_bogle_bruto >= 6.0 else "badge-rojo")
    if dist_suelo_pct <= 0:
        consejo_ord = f"🟢 <strong>Disparo Directo:</strong> Ya cotiza en Suelo Estricto ({f_num(precio_actual, 2, sym)} ≤ {f_num(precio_compra, 2, sym)})."
    elif caida_necesaria_suelo_pct <= 5.0:
        consejo_ord = (
            f"⚡ <strong>Coste de Esperar:</strong> A solo <strong>-{f_num(caida_necesaria_suelo_pct, 1)}%</strong> del suelo "
            f"(+{f_num(extra_anual_esperar, 2, sym)}/año extra). Perder 1 cobro ({f_num(cobro_pago_hoy, 2, sym)} netos) tarda <strong>{f_num(anios_recup_1_pago, 1)} años</strong> en recuperarse."
        )
    else:
        pct_extra_renta = ((div_neto_suelo / div_neto_hoy) - 1.0) * 100.0 if div_neto_hoy > 0 else 0.0
        consejo_ord = (
            f"⏳ <strong>Entrar por Tramos:</strong> Esperar al suelo ({f_num(precio_compra, 2, sym)}) mejora la renta perpetua en "
            f"<strong>+{f_num(pct_extra_renta, 1)}%</strong> (+{f_num(extra_anual_esperar, 2, sym)}/año netos)."
        )

    col_o1, col_o2 = st.columns(2)
    with col_o1:
        st.markdown(
            f"""
            <div class="card-dgi notranslate" translate="no">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                    <span style="color:#00d4ff; font-weight:700; font-size:0.92rem;">🧮 Simulación de Orden ({f_num(capital_simulado, 0, sym)})</span>
                    <span class="badge-azul">Pago {nombre_frecuencia} ({pagos_por_año}/año)</span>
                </div>
                <div style="font-size:0.86rem; color:#ddd; line-height:1.55;">
                    <div style="background:rgba(255,255,255,0.03); padding:7px 10px; border-radius:6px; margin-bottom:6px;">
                        • <strong>HOY ({f_num(precio_actual, 2, sym)}):</strong> <strong>{f_num(acc_hoy, 2)} títulos</strong> <em>({acc_enteras_hoy} enteras + {f_num(sobrante_hoy, 0, sym)})</em><br>
                        &nbsp;&nbsp;➔ <strong style="color:#00d4ff;">{f_num(div_neto_hoy, 2, sym)}/año netos</strong> ({f_num(div_bruto_hoy, 2, sym)} brutos · {f_num(cobro_pago_hoy, 2, sym)}/cobro).
                    </div>
                    <div style="background:rgba(33,195,84,0.06); padding:7px 10px; border-radius:6px; margin-bottom:7px;">
                        • <strong>SUELO WEISS ({f_num(precio_compra, 2, sym)}):</strong> <strong>{f_num(acc_suelo, 2)} títulos</strong> <em>({acc_enteras_suelo} enteras)</em><br>
                        &nbsp;&nbsp;➔ <strong style="color:#21c354;">{f_num(div_neto_suelo, 2, sym)}/año netos</strong> ({f_num(extra_anual_esperar, 2, sym, True)}/año · {f_num(cobro_pago_suelo, 2, sym)}/cobro).
                    </div>
                    <div style="font-size:0.81rem; color:#ccc;">{consejo_ord}</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_o2:
        st.markdown(
            f"""
            <div class="card-dgi notranslate" translate="no">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                    <span style="color:#faca2b; font-weight:700; font-size:0.92rem;">📐 Retorno Estimado 5 Años (Bogle-Weiss)</span>
                    <span class="{b_tot_cls}">{f_num(retorno_bogle_neto, 1, '%/año', True)} neto</span>
                </div>
                <div style="font-size:0.98rem; margin-bottom:8px; background:rgba(255,255,255,0.03); padding:6px 10px; border-radius:6px;">
                    <strong style="color:#00d4ff;">{f_num(yield_actual * net_mult, 2, '%')}</strong> <span style="font-size:0.75rem; color:#999;">(Yield neto)</span> +
                    <strong style="color:#faca2b;">{f_num(crec_bogle, 1, '%', True)}</strong> <span style="font-size:0.75rem; color:#999;">(Crec.)</span>
                    <strong style="color:{'#21c354' if reversion_weiss_acotada >= 0 else '#ff4b4b'};"> {f_num(reversion_weiss_acotada, 1, '%', True)}</strong> <span style="font-size:0.75rem; color:#999;">(Reversión)</span>
                </div>
                <div style="font-size:0.85rem; color:#ddd; line-height:1.58;">
                    Tus <strong>{f_num(capital_simulado, 0, sym)}</strong> en 5 años:<br>
                    1. 💵 <strong>Dividendos netos cobrados:</strong> <strong style="color:#00d4ff;">+{f_num(divs_netos_5a, 2, sym)}</strong>.<br>
                    2. 📈 <strong>Acciones (sin cambio de múltiplo):</strong> <strong>{f_num(val_5a_sin_rev, 0, sym)}</strong>.<br>
                    3. 🎯 <strong>Acciones (si revierte a Media Weiss):</strong> <strong style="color:{'#21c354' if val_5a_con_rev >= capital_simulado else '#ff4b4b'};">{f_num(val_5a_con_rev, 0, sym)}</strong> <em>(objetivo {f_num(precio_5a_weiss, 2, sym)})</em>.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Plan en 3 Tramos
    p_t1 = min(precio_actual, precio_objetivo_calidad)
    p_t2 = min(p_t1 * 0.95, precio_acumulacion)
    p_t3 = min(p_t2 * 0.94, precio_compra)
    y_t1 = (forward_dividend / p_t1) * 100.0 if p_t1 > 0 else 0.0
    y_t2 = (forward_dividend / p_t2) * 100.0 if p_t2 > 0 else 0.0
    y_t3 = (forward_dividend / p_t3) * 100.0 if p_t3 > 0 else 0.0

    st.markdown(
        f"""
        <div class="explicacion-graf notranslate" translate="no" style="margin-top:0;">
            🎯 <strong>Plan de Entrada en 3 Tramos ({f_num(capital_simulado, 0, sym)} · Anti-FOMO):</strong> &nbsp;
            <strong>Tramo 1 (35% · {f_num(capital_simulado * 0.35, 0, sym)}):</strong> {f_num(p_t1, 2, sym)} ({f_num(y_t1, 2, '%')} bruto / {f_num(y_t1 * net_mult, 2, '%')} neto) &nbsp;|&nbsp;
            <strong>Tramo 2 (35% · {f_num(capital_simulado * 0.35, 0, sym)}):</strong> {f_num(p_t2, 2, sym)} ({f_num(y_t2, 2, '%')} bruto / {f_num(y_t2 * net_mult, 2, '%')} neto) &nbsp;|&nbsp;
            <strong>Tramo 3 (30% · {f_num(capital_simulado * 0.30, 0, sym)}):</strong> {f_num(p_t3, 2, sym)} ({f_num(y_t3, 2, '%')} bruto / {f_num(y_t3 * net_mult, 2, '%')} neto).
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ==========================================================================
    # SECCIÓN 2: CALIDAD BLUE-CHIP Y SEGURIDAD DEL DIVIDENDO (5 PILARES)
    # ==========================================================================
    section_header(
        "sec-calidad",
        "SECCIÓN 2",
        "🛡️ Calidad Blue-Chip y Seguridad del Dividendo",
        f"Score Calidad {f_num(score_calidad, 1)}/10 · Safety Score {safety_score}/100 · Global {f_num(score_total_20, 1)}/20",
    )

    col_q1, col_q2 = st.columns([1.2, 1.0])
    with col_q1:
        def _barra_pilar(titulo, pts, max_pts, izq, der):
            pct = max(4.0, min(100.0, (pts / max_pts) * 100.0)) if max_pts > 0 else 0.0
            col_b = "#21c354" if pct >= 75 else ("#faca2b" if pct >= 50 else "#ff4b4b")
            return (
                f'<div class="pilar-box notranslate" translate="no">'
                f'<div style="display:flex; justify-content:space-between; font-size:0.86rem; font-weight:700;">'
                f'<span style="color:#eee;">{titulo}</span><span style="color:{col_b};">{f_num(pts, 2)} / {f_num(max_pts, 1)} pts</span></div>'
                f'<div class="barra-fondo"><div style="width:{pct:.1f}%; height:100%; background:{col_b}; border-radius:4px;"></div></div>'
                f'<div style="display:flex; justify-content:space-between; flex-wrap:wrap; gap:6px; font-size:0.78rem; color:#aaa;">'
                f'<span>{izq}</span><span>{der}</span></div></div>'
            )

        c_deuda = "#21c354" if deuda_ebitda <= lim_deuda_optima else ("#faca2b" if deuda_ebitda <= lim_deuda_aceptable else "#ff4b4b")
        c_cob = "#21c354" if (cobertura_intereses is None and deuda_neta == 0) or ((cobertura_intereses or 0) >= (3.2 if es_reit_puro else 6.0)) else ("#faca2b" if (cobertura_intereses or 0) >= (1.8 if es_reit_puro else 2.8) else "#ff4b4b")
        c_cr = "#21c354" if current_ratio >= 1.3 else ("#faca2b" if current_ratio >= 1.0 else "#ff4b4b")
        c_roe = "#21c354" if roe >= 14.0 else ("#faca2b" if roe >= 8.5 else "#ff4b4b")
        p1_izq = (
            f"Deuda Neta/EBITDA: <strong style='color:{c_deuda};'>{f_num(deuda_ebitda, 2, 'x') if deuda_ebitda < 900 else 'N/D'}</strong> <em>(≤{f_num(lim_deuda_optima, 1)}x)</em>"
            if not es_financiera
            else f"ROE Financiero: <strong style='color:{c_roe};'>{f_num(roe, 1, '%')}</strong>"
        )
        p1_der = f"Cob. Intereses: <strong style='color:{c_cob};'>{f_num(cobertura_intereses, 1, 'x') if cobertura_intereses else ('Sin Deuda' if deuda_neta == 0 else 'N/D')}</strong> · Liquidez: <strong style='color:{c_cr};'>{f_num(current_ratio, 2, 'x') if current_ratio > 0 else 'N/D'}</strong>"

        c_pfcf = "#21c354" if (0 < payout_fcf <= payout_limite_fcf) else ("#faca2b" if (0 < payout_fcf <= payout_amarillo_fcf) else "#ff4b4b")
        c_pbpa = "#21c354" if (0 < payout_ratio <= (55.0 if not es_utility_pura else 72.0)) else ("#faca2b" if (0 < payout_ratio <= (80.0 if not es_utility_pura else 88.0)) else "#ff4b4b")
        c_conv = "#21c354" if (cash_conversion_pct or 0) >= 95.0 else ("#faca2b" if (cash_conversion_pct or 0) >= 80.0 else "#ff4b4b")
        p2_izq = f"Payout {etiqueta_fcf}: <strong style='color:{c_pfcf};'>{f_num(payout_fcf, 1, '%') if 0 < payout_fcf < 500 else 'N/D'}</strong> <em>(<{f_num(payout_limite_fcf, 0)}%)</em>"
        p2_der = f"Payout BPA: <strong style='color:{c_pbpa};'>{f_num(payout_ratio, 1, '%') if payout_ratio > 0 else 'N/D'}</strong> · Conv. Caja: <strong style='color:{c_conv};'>{f_num(cash_conversion_pct, 0, '%') if cash_conversion_pct else 'N/D'}</strong>"

        c_moat = "#21c354" if (metrica_rentabilidad or 0) >= (30.0 if es_reit_puro else 14.5) else ("#faca2b" if (metrica_rentabilidad or 0) >= (18.0 if es_reit_puro else 8.0) else "#ff4b4b")
        c_mop = "#21c354" if operating_margins >= 18.0 else ("#faca2b" if operating_margins >= 10.0 else "#ff4b4b")
        c_v3 = "#21c354" if (revenue_cagr_3y or 0) >= 4.5 else ("#faca2b" if (revenue_cagr_3y or 0) >= 1.0 else "#ff4b4b")
        p3_izq = f"{'ROE' if es_financiera else 'ROIC'}: <strong style='color:{c_moat};'>{f_num(metrica_rentabilidad, 1, '%') if metrica_rentabilidad else 'N/D'}</strong> · Margen EBIT: <strong style='color:{c_mop};'>{f_num(operating_margins, 1, '%')}</strong>"
        p3_der = f"Margen {etiqueta_fcf}: <strong>{f_num(fcf_margin_pct, 1, '%') if fcf_margin_pct is not None else 'N/D'}</strong> · Ventas 3A: <strong style='color:{c_v3};'>{f_num(revenue_cagr_3y, 1, '%', True) if revenue_cagr_3y is not None else 'N/D'}</strong>"

        c_racha = "#21c354" if racha_sin_recortes >= 20 else ("#00d4ff" if racha_sin_recortes >= 10 else ("#faca2b" if racha_sin_recortes >= 5 else "#ff4b4b"))
        c_dg5 = "#21c354" if (dgr_5y or 0) >= 6.0 else ("#faca2b" if (dgr_5y or 0) >= 2.5 else "#ff4b4b")
        c_r2 = "#21c354" if regularidad_div_r2 >= 85.0 else ("#faca2b" if regularidad_div_r2 >= 65.0 else "#ff4b4b")
        p4_izq = f"Sin recortes: <strong style='color:{c_racha};'>{racha_sin_recortes}A</strong> ({racha_incrementos_puros}A subidas · {años_pagando}A pagando)"
        p4_der = f"DGR 5A: <strong style='color:{c_dg5};'>{f_num(dgr_5y, 1, '%', True) if dgr_5y is not None else 'N/D'}</strong> · Regularidad R²: <strong style='color:{c_r2};'>{f_num(regularidad_div_r2, 0, '%')}</strong>"

        c_rec = "#21c354" if recompras_anualizadas >= 0.5 else ("#faca2b" if recompras_anualizadas >= -0.5 else "#ff4b4b")
        c_bpa = "#21c354" if (crecimiento_bpa_3y or 0) >= 6.5 else ("#faca2b" if (crecimiento_bpa_3y or 0) >= 2.0 else "#ff4b4b")
        c_csh = "#21c354" if (crecimiento_fcf_sh_3y or 0) >= 6.0 else ("#faca2b" if (crecimiento_fcf_sh_3y or 0) >= 1.5 else "#ff4b4b")
        p5_izq = f"Recompras Netas: <strong style='color:{c_rec};'>{f_num(recompras_anualizadas, 2, '%/año', True)}</strong>"
        p5_der = f"BPA 3A: <strong style='color:{c_bpa};'>{f_num(crecimiento_bpa_3y, 1, '%', True) if crecimiento_bpa_3y is not None else 'N/D'}</strong> · {etiqueta_fcf}/acc 3A: <strong style='color:{c_csh};'>{f_num(crecimiento_fcf_sh_3y, 1, '%', True) if crecimiento_fcf_sh_3y is not None else 'N/D'}</strong>"

        st.markdown(
            _barra_pilar("1️⃣ Balance y Solvencia de Deuda", pilar1_pts, 2.0, p1_izq, p1_der)
            + _barra_pilar("2️⃣ Cobertura por Caja y Calidad Contable", pilar2_pts, 2.5, p2_izq, p2_der)
            + _barra_pilar("3️⃣ Foso Económico (Moat), ROIC y Márgenes", pilar3_pts, 2.0, p3_izq, p3_der)
            + _barra_pilar("4️⃣ Historial Weiss y Consistencia del Cupón", pilar4_pts, 2.0, p4_izq, p4_der)
            + _barra_pilar("5️⃣ Asignación de Capital y Crecimiento/Acción", pilar5_pts, 1.5, p5_izq, p5_der),
            unsafe_allow_html=True,
        )

    with col_q2:
        # Huella Pentagonal DGI (sincronizada 100% con los mismos scores)
        p_yield_pct = (pts_yield / 4.0) * 100.0
        p_mult_pct = ((pts_pfcf + pts_per + pts_chowder) / 6.0) * 100.0
        p_caja_pct = (pilar2_pts / 2.5) * 100.0
        p_solv_pct = ((pilar1_pts + pilar5_pts) / 3.5) * 100.0
        p_foso_pct = ((pilar3_pts + pilar4_pts) / 4.0) * 100.0

        cats_rad = [
            f"Yield Weiss ({f_num(p_yield_pct, 0)}%)",
            f"Múltiplos ({f_num(p_mult_pct, 0)}%)",
            f"Caja ({f_num(p_caja_pct, 0)}%)",
            f"Solv./Cap. ({f_num(p_solv_pct, 0)}%)",
            f"Foso/Hist. ({f_num(p_foso_pct, 0)}%)",
        ]
        vals_rad = [p_yield_pct, p_mult_pct, p_caja_pct, p_solv_pct, p_foso_pct]

        fig_rad = go.Figure()
        fig_rad.add_trace(
            go.Scatterpolar(
                r=vals_rad + [vals_rad[0]],
                theta=cats_rad + [cats_rad[0]],
                fill="toself",
                fillcolor="rgba(0, 212, 255, 0.22)",
                line=dict(color="#00d4ff", width=2.4),
                marker=dict(size=6, color="#00d4ff"),
            )
        )
        fig_rad.update_layout(
            template="plotly_dark",
            polar=dict(
                radialaxis=dict(visible=True, range=[0, 100], ticksuffix="%", gridcolor="rgba(255,255,255,0.12)"),
                angularaxis=dict(rotation=90, direction="clockwise", tickfont=dict(size=11, color="#ddd")),
                bgcolor="rgba(0,0,0,0)",
            ),
            margin=dict(l=45, r=45, t=22, b=16),
            height=260,
            paper_bgcolor="rgba(0,0,0,0)",
            showlegend=False,
        )
        st.plotly_chart(fig_rad, use_container_width=True, config={"staticPlot": True, "displayModeBar": False})

        # Checklist Clásico de Geraldine Weiss (Blue-Chip) + Regla de entrada
        es_bc_size = market_cap >= 10e9
        es_inst_ok = respaldo_institucional >= 50.0
        st.markdown(
            f"""
            <div class="card-dgi notranslate" translate="no" style="margin-top:-8px;">
                <div style="font-size:0.84rem; color:#00d4ff; font-weight:700; margin-bottom:6px;">🏛️ Filtros Clásicos Blue-Chip (Geraldine Weiss)</div>
                <div style="font-size:0.82rem; color:#d1d5db; line-height:1.58;">
                    • <strong>Tamaño Blue-Chip (≥10 MM):</strong> <strong style="color:{'#21c354' if es_bc_size else '#faca2b'};">{f_millones(market_cap, sym)}</strong><br>
                    • <strong>Respaldo Institucional (≥50%):</strong> <strong style="color:{'#21c354' if es_inst_ok else '#faca2b'};">{f_num(respaldo_institucional, 1, '%')}</strong><br>
                    • <strong>Consistencia ({años_analisis}A):</strong> {incrementos_dividendo} subidas de dividendo{f' · BPA creció {años_crecimiento_bpa}/{total_años_bpa_datos} cierres' if total_años_bpa_datos > 0 else ''}<br>
                    • <strong>Regla de Entrada:</strong> <span style="color:#bbb;">{regla_entrada_calidad}</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Desglose completo de los 20 puntos (en expander para mantener limpieza visual)
    with st.expander(f"📋 Ver desglose detallado de los 20 puntos del Decálogo DGI ({f_num(score_total_20, 1)} / 20,0 pts)", expanded=False):
        def _audit_row(titulo, val_txt, pts, pts_m, desc):
            pct = (pts / pts_m * 100.0) if pts_m > 0 else 0.0
            cls = "badge-verde" if pct >= 75 else ("badge-ambar" if pct >= 40 else "badge-rojo")
            return (
                f'<div class="pilar-box notranslate" translate="no">'
                f'<div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">'
                f'<span style="font-size:0.86rem; font-weight:600; color:#eee;">{titulo}: <strong style="color:#00d4ff;">{val_txt}</strong></span>'
                f'<span class="{cls}">+{f_num(pts, 2)} / {f_num(pts_m, 1)}</span></div>'
                f'<div style="font-size:0.78rem; color:#aaa; margin-top:3px;">{desc}</div></div>'
            )

        da1, da2 = st.columns(2)
        with da1:
            st.markdown(f"**🏷️ Valoración ({f_num(score_val, 1)} / 10,0 pts)**")
            st.markdown(
                _audit_row("Canal Yield Weiss", f"{f_num(yield_actual, 2, '%')} (Perc. {f_num(percentil_yield_actual, 0)}%)", pts_yield, 4.0, f"Máx. 4,0 pts en Suelo P95 ≤ {f_num(precio_compra, 2, sym)}.")
                + _audit_row(f"Precio / {etiqueta_fcf}" if not (es_financiera and p_fcf <= 0) else "Precio / Libro (P/B)", f"{f_num(p_fcf, 1, 'x')}" if p_fcf > 0 else f"{f_num(price_to_book, 2, 'x')}", pts_pfcf, 2.5, f"Múltiplo óptimo exigido: ≤ {f_num(15.0 if es_reit_puro else mult_optimo, 1, 'x')}.")
                + _audit_row("PER / P-FFO", f"{f_num(multiplo_per_eval, 1, 'x')}" if multiplo_per_eval > 0 else "N/D", pts_per, 2.0, f"Techo justo ajustado por crecimiento: ≤ {f_num(mult_optimo + 0.5, 1, 'x')}.")
                + _audit_row("Regla de Chowder", f"{f_num(chowder_5y, 1)} pts" if chowder_5y is not None else "N/D", pts_chowder, 1.5, f"Objetivo ≥ {f_num(chowder_target, 0)} pts con crecimiento activo."),
                unsafe_allow_html=True,
            )
        with da2:
            st.markdown(f"**🛡️ Calidad Blue-Chip ({f_num(score_calidad, 1)} / 10,0 pts)**")
            st.markdown(
                _audit_row("Pilar 1 · Balance y Solvencia", f"Deuda/EBITDA {f_num(deuda_ebitda, 2, 'x') if deuda_ebitda < 900 else 'N/D'}", pilar1_pts, 2.0, f"Límite sectorial ≤ {f_num(lim_deuda_optima, 1, 'x')} y cobertura intereses holgada.")
                + _audit_row(f"Pilar 2 · Cobertura {etiqueta_fcf}", f"Payout {f_num(payout_fcf, 1, '%') if 0 < payout_fcf < 500 else 'N/D'}", pilar2_pts, 2.5, f"Óptimo ≤ {f_num(payout_limite_fcf, 0, '%')} + conversión contable a caja.")
                + _audit_row("Pilar 3 · Foso (ROIC y Márgenes)", f"{f_num(metrica_rentabilidad, 1, '%') if metrica_rentabilidad else 'N/D'} · Ventas {f_num(revenue_cagr_3y, 1, '%', True) if revenue_cagr_3y is not None else 'N/D'}", pilar3_pts, 2.0, "Rentabilidad sobre capital + expansión de ventas sin erosión de margen.")
                + _audit_row("Pilar 4 · Historial y Consistencia", f"{racha_sin_recortes}A sin recorte · DGR5 {f_num(dgr_5y, 1, '%')}", pilar4_pts, 2.0, f"Regularidad exponencial R²={f_num(regularidad_div_r2, 0, '%')}.")
                + _audit_row("Pilar 5 · Asignación de Capital", f"Recompras {f_num(recompras_anualizadas, 1, '%/a', True)}", pilar5_pts, 1.5, f"Creación de valor por acción (BPA 3A y {etiqueta_fcf}/acc)." + (f" Penalización banderas rojas: -{f_num(penalizacion_calidad, 1)} pts." if penalizacion_calidad > 0 else "")),
                unsafe_allow_html=True,
            )

    # ==========================================================================
    # SECCIÓN 3: SALUD FINANCIERA Y GRÁFICOS FUNDAMENTALES (SIN REDUNDANCIAS)
    # ==========================================================================
    section_header(
        "sec-salud",
        "SECCIÓN 3",
        "📊 Salud Financiera, Crecimiento y Solvencia",
        "BPA & PER futuro · Crecimiento DGR · Caja, márgenes y vencimientos de deuda",
    )

    # Fila de KPIs complementarios (NO repetidos de los 5 Pilares)
    col_s1, col_s2, col_s3, col_s4 = st.columns(4)
    with col_s1:
        var_bpa = ((bpa_forward - bpa_trailing) / abs(bpa_trailing) * 100.0) if (bpa_trailing != 0 and bpa_forward != 0) else None
        c_bpa_k = "#21c354" if (var_bpa or 0) >= 4.0 else ("#faca2b" if (var_bpa or 0) >= 0 else "#ff4b4b")
        st.markdown(
            f'<div class="card-kpi notranslate" translate="no" style="--accent:{c_bpa_k}; --val-color:{c_bpa_k};">'
            f'<div class="card-kpi-label">💵 BPA Actual → 12M</div>'
            f'<div class="card-kpi-val" style="font-size:1.28rem;">{f_num(bpa_trailing, 2, sym)} → {f_num(bpa_forward, 2, sym)}</div>'
            f'<div class="card-kpi-mid">Variación: <strong>{f_num(var_bpa, 1, "%", True) if var_bpa is not None else "N/D"}</strong></div>'
            f'<div class="card-kpi-sub">{origen_fwd}</div></div>',
            unsafe_allow_html=True,
        )
    with col_s2:
        var_per = ((per_forward - per_actual) / per_actual * 100.0) if (per_actual > 0 and per_forward > 0) else None
        if var_per is not None and var_per > 2.0:
            c_per_k = "#ff4b4b"
            txt_var_per = f"Variación: <strong style='color:#ff4b4b;'>{f_num(var_per, 1, '%', True)} (Se encarece)</strong>"
        elif var_per is not None and var_per < -2.0 and per_forward <= 22.0:
            c_per_k = "#21c354"
            txt_var_per = f"Variación: <strong style='color:#21c354;'>{f_num(var_per, 1, '%', True)} (Se abarata)</strong>"
        elif 0 < per_forward <= 16.0:
            c_per_k = "#21c354"
            txt_var_per = f"Variación: <strong>{f_num(var_per, 1, '%', True) if var_per is not None else 'Estable'}</strong>"
        elif 0 < per_forward <= 22.0:
            c_per_k = "#faca2b"
            txt_var_per = f"Variación: <strong>{f_num(var_per, 1, '%', True) if var_per is not None else 'Neutro'}</strong>"
        else:
            c_per_k = "#ff4b4b"
            txt_var_per = f"Variación: <strong>{f_num(var_per, 1, '%', True) if var_per is not None else 'Exigente'}</strong>"
        extra_reit = f" · P/FFO {f_num(p_fcf, 1, 'x')}" if (es_reit_puro and p_fcf > 0) else ""
        st.markdown(
            f'<div class="card-kpi notranslate" translate="no" style="--accent:{c_per_k}; --val-color:{c_per_k};">'
            f'<div class="card-kpi-label">🏷️ PER Actual → Futuro</div>'
            f'<div class="card-kpi-val" style="font-size:1.28rem;">{f_num(per_actual, 1, "x") if per_actual > 0 else "N/D"} → {f_num(per_forward, 1, "x") if per_forward > 0 else "N/D"}</div>'
            f'<div class="card-kpi-mid">{txt_var_per}</div>'
            f'<div class="card-kpi-sub">P/{etiqueta_fcf}: <strong>{f_num(p_fcf, 1, "x") if p_fcf > 0 else "N/D"}</strong>{extra_reit} · Techo DGI: ≤ {f_num(mult_optimo, 1, "x")}</div></div>',
            unsafe_allow_html=True,
        )
    with col_s3:
        c_caj_k = "#21c354" if (meses_caja_div or 0) >= 12.0 else ("#faca2b" if (meses_caja_div or 0) >= 6.0 else "#ff4b4b")
        st.markdown(
            f'<div class="card-kpi notranslate" translate="no" style="--accent:{c_caj_k}; --val-color:{c_caj_k};">'
            f'<div class="card-kpi-label">💰 Colchón de Caja Divs</div>'
            f'<div class="card-kpi-val" style="font-size:1.28rem;">{f_num(meses_caja_div, 1) + " Meses" if meses_caja_div is not None else "N/D"}</div>'
            f'<div class="card-kpi-mid">Tesorería: <strong>{f_millones(total_cash, sym)}</strong></div>'
            f'<div class="card-kpi-sub">Deuda Total/{etiqueta_fcf}: {f_num(deuda_fcf, 1, "A") if deuda_fcf > 0 else "N/D"}</div></div>',
            unsafe_allow_html=True,
        )
    with col_s4:
        acel_lbl = "⚡ Acelerando" if ratio_aceleracion_div >= 1.05 else ("➡️ Estable" if ratio_aceleracion_div >= 0.65 else "⚠️ Frenando")
        c_dgr_k = "#21c354" if (dgr_5y or 0) >= 5.0 else ("#faca2b" if (dgr_5y or 0) >= 2.5 else "#ff4b4b")
        st.markdown(
            f'<div class="card-kpi notranslate" translate="no" style="--accent:{c_dgr_k}; --val-color:{c_dgr_k};">'
            f'<div class="card-kpi-label">🚀 Ritmo Dividendo (DGR)</div>'
            f'<div class="card-kpi-val" style="font-size:1.28rem;">5A: {f_num(dgr_5y, 1, "%")} · 1A: {f_num(dgr_1y, 1, "%", True)}</div>'
            f'<div class="card-kpi-mid">3A: {f_num(dgr_3y, 1, "%")} · 10A: {f_num(dgr_10y, 1, "%")}</div>'
            f'<div class="card-kpi-sub">Inercia: <strong>{acel_lbl}</strong></div></div>',
            unsafe_allow_html=True,
        )

    # --- FILA DE GRÁFICOS 1: ESCALERA DE DIVIDENDOS + RESPALDO POR ACCIÓN ---
    g1_c1, g1_c2 = st.columns(2)
    with g1_c1:
        st.markdown(f"#### 💰 Escalera de Dividendos ({años_analisis} Años · R²={f_num(regularidad_div_r2, 0, '%')})")
        divs_plot = dividendos_barras[dividendos_barras.index >= (año_actual - años_analisis)].copy()
        if not divs_plot.empty:
            c_bars = ["#00d4ff" if y < año_actual else "#21c354" for y in divs_plot.index]
            x_lbls = []
            for idx_y, y in enumerate(divs_plot.index):
                y_s = f"{y}*" if y in anios_norm else (f"{y} (Est.)" if y == año_actual else str(y))
                val_y = float(divs_plot.loc[y])
                prev_v = dividendos_barras.get(y - 1, float(divs_plot.iloc[idx_y - 1]) if idx_y > 0 else None)
                if prev_v and prev_v > 0:
                    inc = ((val_y / prev_v) - 1.0) * 100.0
                    c_p = "#21c354" if inc > 0.05 else ("#ff4b4b" if inc < -0.05 else "#faca2b")
                    x_lbls.append(f"{y_s}<br><span style='color:{c_p}; font-size:11px; font-weight:bold;'>{f_num(inc, 1, '%', True)}</span>")
                else:
                    x_lbls.append(f"{y_s}<br><span style='color:#888; font-size:11px;'>Base</span>")

            fig_div = go.Figure(
                go.Bar(
                    x=x_lbls,
                    y=divs_plot.values,
                    marker_color=c_bars,
                    text=[f_num(v, 2) for v in divs_plot.values],
                    textposition="outside",
                )
            )
            fig_div.update_layout(
                template="plotly_dark",
                height=320,
                margin=dict(l=0, r=0, t=22, b=50),
                yaxis_title=f"Dividendo ({sym})",
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                showlegend=False,
            )
            st.plotly_chart(fig_div, use_container_width=True)

    with g1_c2:
        st.markdown(f"#### 💵 Sostenibilidad: {etiqueta_fcf} vs Dividendos Pagados")
        fcf_s = s_ocf if es_reit_puro else s_fcf
        years_sost = sorted(list(set(fcf_s.index) & set(s_div_cf.index)))
        if years_sost:
            payout_recom = 75.0 if es_regulada_o_reit else 55.0
            x_y = [str(y) for y in years_sost]
            fcf_v = [float(fcf_s[y]) for y in years_sost]
            div_v = [float(s_div_cf[y]) for y in years_sost]
            pay_v = [(d / f) * 100.0 if f > 0 else 100.0 for f, d in zip(fcf_v, div_v)]

            fig_sost = make_subplots(specs=[[{"secondary_y": True}]])
            fig_sost.add_trace(go.Bar(x=x_y, y=fcf_v, name=etiqueta_fcf, marker_color="#00d4ff"), secondary_y=False)
            fig_sost.add_trace(go.Bar(x=x_y, y=div_v, name="Dividendos", marker_color="#ff9800"), secondary_y=False)
            fig_sost.add_trace(
                go.Scatter(
                    x=x_y,
                    y=pay_v,
                    name="Payout Caja %",
                    mode="lines+markers+text",
                    text=[f_num(v, 0, "%") for v in pay_v],
                    textposition="top center",
                    line=dict(color="#ff4b4b", width=2.2),
                ),
                secondary_y=True,
            )
            fig_sost.add_hline(
                y=payout_recom,
                line_dash="dash",
                line_color="#21c354",
                annotation_text=f"Meta ≤{payout_recom:.0f}%",
                annotation_position="bottom right",
                secondary_y=True,
            )
            fig_sost.update_layout(
                template="plotly_dark",
                height=320,
                barmode="group",
                hovermode="x unified",
                margin=dict(l=0, r=0, t=22, b=50),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                legend=dict(orientation="h", yanchor="top", y=-0.18, xanchor="center", x=0.5),
            )
            fig_sost.update_yaxes(title_text=f"Importe ({sym})", secondary_y=False)
            fig_sost.update_yaxes(title_text="Payout %", secondary_y=True, showgrid=False, range=[0, max(max(pay_v) * 1.25, payout_recom * 1.35)])
            st.plotly_chart(fig_sost, use_container_width=True)
        else:
            st.info("Datos de flujo de caja y dividendos anuales insuficientes en Yahoo Finance.")

    # --- FILA DE GRÁFICOS 2: YIELD & YOC HISTÓRICO UNIFICADO + DRAWDOWN ---
    g2_c1, g2_c2 = st.columns(2)
    with g2_c1:
        st.markdown("#### ⏳ Histórico de Dividend Yield y Yield on Cost (YoC)")
        df_yy = historial_analisis[["Close", "Yield_Diario"]].dropna().copy()
        df_yy["YoC_Hist"] = (forward_dividend / df_yy["Close"]) * 100.0
        df_yy.replace([np.inf, -np.inf], np.nan, inplace=True)
        df_yy = df_yy.dropna()

        fig_yy = go.Figure()
        fig_yy.add_trace(
            go.Scatter(x=df_yy.index, y=df_yy["Yield_Diario"], mode="lines", name=f"Yield ({f_num(yield_actual, 2, '%')})", line=dict(color="#00d4ff", width=2.0), fill="tozeroy", fillcolor="rgba(0,212,255,0.07)")
        )
        fig_yy.add_trace(
            go.Scatter(x=df_yy.index, y=df_yy["YoC_Hist"], mode="lines", name="YoC Hoy (según fecha compra)", line=dict(color="#faca2b", width=2.0))
        )
        fig_yy.add_hline(y=yield_infravalorado, line_dash="dot", line_color="#21c354", opacity=0.75)
        fig_yy.add_hline(y=yield_medio, line_dash="dash", line_color="rgba(255,255,255,0.45)", opacity=0.65)
        fig_yy.add_hline(y=yield_sobrevalorado, line_dash="dot", line_color="#ff4b4b", opacity=0.75)
        if precio_compra_yoc > 0:
            mi_yoc = (forward_dividend / precio_compra_yoc) * 100.0
            fig_yy.add_hline(
                y=mi_yoc,
                line_dash="dashdot",
                line_color="#e040fb",
                annotation_text=f"Mi YoC: {f_num(mi_yoc, 2, '%')}",
                annotation_position="top right",
            )
        fig_yy.update_layout(
            template="plotly_dark",
            height=310,
            margin=dict(l=0, r=0, t=14, b=46),
            yaxis_title="Rentabilidad (%)",
            hovermode="x unified",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            legend=dict(orientation="h", yanchor="top", y=-0.18, xanchor="center", x=0.5),
        )
        fig_yy.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])])
        st.plotly_chart(fig_yy, use_container_width=True)

        if not df_yy.empty:
            st.caption(
                f"Quien compró hace {años_analisis} años empezó con Yield del {f_num(df_yy['Yield_Diario'].iloc[0], 2, '%')} "
                f"y hoy cobra un YoC del {f_num(df_yy['YoC_Hist'].iloc[0], 2, '%')}."
            )

    with g2_c2:
        st.markdown("#### 📉 Drawdown Histórico (Caída desde Máximos)")
        df_dd = historial_analisis[["Close"]].copy()
        df_dd["Max"] = df_dd["Close"].cummax()
        df_dd["Drawdown"] = (df_dd["Close"] - df_dd["Max"]) / df_dd["Max"] * 100.0
        dd_act = float(df_dd["Drawdown"].iloc[-1])
        dd_min = float(df_dd["Drawdown"].min())
        dd_fecha = df_dd["Drawdown"].idxmin().strftime("%m/%Y")

        fig_dd = go.Figure(
            go.Scatter(
                x=df_dd.index,
                y=df_dd["Drawdown"],
                fill="tozeroy",
                mode="lines",
                line=dict(color="#ff4b4b", width=1.6),
                fillcolor="rgba(255, 75, 75, 0.20)",
                name="Drawdown %",
            )
        )
        fig_dd.update_layout(
            template="plotly_dark",
            height=310,
            margin=dict(l=0, r=0, t=14, b=46),
            yaxis=dict(title="Caída desde Máximos (%)", ticksuffix="%"),
            hovermode="x unified",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            showlegend=False,
        )
        st.plotly_chart(fig_dd, use_container_width=True)
        st.caption(
            f"Caída actual desde máximos de {años_analisis}A ({f_num(df_dd['Max'].iloc[-1], 2, sym)}): "
            f"{f_num(dd_act, 1, '%')} · Peor caída histórica: {f_num(dd_min, 1, '%')} ({dd_fecha})."
        )

    # --- FILA DE GRÁFICOS 3: INGRESOS/MARGEN + RECOMPRAS/DILUCIÓN ---
    g3_c1, g3_c2 = st.columns(2)
    with g3_c1:
        st.markdown("#### 📊 Ingresos vs Beneficio Neto y Margen")
        years_rev = sorted(list(set(s_rev.index) & set(s_net_inc.index)))
        if years_rev:
            x_rv = [str(y) for y in years_rev]
            rv_v = [float(s_rev[y]) for y in years_rev]
            nt_v = [float(s_net_inc[y]) for y in years_rev]
            mg_v = [(n / r) * 100.0 if r > 0 else 0.0 for r, n in zip(rv_v, nt_v)]

            fig_ing = make_subplots(specs=[[{"secondary_y": True}]])
            fig_ing.add_trace(go.Bar(x=x_rv, y=rv_v, name="Ingresos", marker_color="#21c354"), secondary_y=False)
            fig_ing.add_trace(go.Bar(x=x_rv, y=nt_v, name="B. Neto", marker_color="#faca2b"), secondary_y=False)
            fig_ing.add_trace(
                go.Scatter(
                    x=x_rv,
                    y=mg_v,
                    name="Margen Neto %",
                    mode="lines+markers+text",
                    text=[f_num(v, 1, "%") for v in mg_v],
                    textposition="top center",
                    line=dict(color="#00d4ff", width=2.2),
                ),
                secondary_y=True,
            )
            fig_ing.update_layout(
                template="plotly_dark",
                height=310,
                barmode="group",
                hovermode="x unified",
                margin=dict(l=0, r=0, t=16, b=48),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                legend=dict(orientation="h", yanchor="top", y=-0.18, xanchor="center", x=0.5),
            )
            fig_ing.update_yaxes(title_text=f"Importe ({sym})", secondary_y=False)
            fig_ing.update_yaxes(title_text="Margen %", secondary_y=True, showgrid=False)
            st.plotly_chart(fig_ing, use_container_width=True)
        else:
            st.info("Datos insuficientes para Ingresos y Beneficio Neto.")

    with g3_c2:
        st.markdown("#### 🔄 Variación Anual de Acciones (Recompras / Dilución)")
        if not shares_yearly.empty and len(shares_yearly) > 1:
            yoy_sh = (shares_yearly.pct_change().dropna() * 100.0).tail(años_analisis)
            col_sh = ["#21c354" if v < -0.1 else ("#ff4b4b" if v > 1.0 else "#faca2b") for v in yoy_sh.values]
            fig_sh = go.Figure(
                go.Bar(
                    x=yoy_sh.index.astype(str),
                    y=yoy_sh.values,
                    marker_color=col_sh,
                    text=[f_num(v, 1, "%", True) for v in yoy_sh.values],
                    textposition="auto",
                )
            )
            fig_sh.update_layout(
                template="plotly_dark",
                height=310,
                margin=dict(l=0, r=0, t=16, b=48),
                yaxis_title="Variación Anual (%)",
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig_sh, use_container_width=True)
        else:
            st.info("Sin historial anual suficiente de acciones en circulación.")

    # --- FILA DE GRÁFICOS 4: SOLVENCIA (DEUDA NETA/FCF + LIQUIDEZ VS CORTO/LARGO PLAZO) ---
    g4_c1, g4_c2 = st.columns(2)
    with g4_c1:
        st.markdown(f"#### 🛡️ Solvencia: Deuda Neta vs {etiqueta_fcf} (Años para Pagar)")
        years_d = sorted(list(set(fcf_s.index) & set(s_debt.index)))
        if years_d:
            u_anios_d = 5.0 if es_regulada_o_reit else 3.0
            u_anios_max = 6.5 if es_regulada_o_reit else 4.2
            x_d = [str(y) for y in years_d]
            f_d = [float(fcf_s[y]) for y in years_d]
            nd_d = [float(max(0.0, s_debt.get(y, 0.0) - s_cash.get(y, 0.0))) for y in years_d]
            rat_d = [(nd / f) if f > 0 else 0.0 for nd, f in zip(nd_d, f_d)]

            fig_d = make_subplots(specs=[[{"secondary_y": True}]])
            fig_d.add_trace(go.Bar(x=x_d, y=f_d, name=etiqueta_fcf, marker_color="#0288d1"), secondary_y=False)
            fig_d.add_trace(go.Bar(x=x_d, y=nd_d, name="Deuda Neta", marker_color="#ff9800"), secondary_y=False)
            fig_d.add_trace(
                go.Scatter(
                    x=x_d,
                    y=rat_d,
                    name="Años Deuda/Caja",
                    mode="lines+markers+text",
                    text=[f_num(v, 1, "A") for v in rat_d],
                    textposition="top center",
                    line=dict(color="#ff4b4b", width=2.2),
                ),
                secondary_y=True,
            )
            fig_d.add_hline(
                y=u_anios_d,
                line_dash="dash",
                line_color="#21c354",
                annotation_text=f"Máx. DGI ≤{u_anios_d:.0f}A",
                annotation_position="bottom right",
                secondary_y=True,
            )
            fig_d.update_layout(
                template="plotly_dark",
                height=310,
                barmode="group",
                hovermode="x unified",
                margin=dict(l=0, r=0, t=16, b=48),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                legend=dict(orientation="h", yanchor="top", y=-0.18, xanchor="center", x=0.5),
            )
            fig_d.update_yaxes(title_text=f"Importe ({sym})", secondary_y=False)
            fig_d.update_yaxes(title_text="Años de Caja", secondary_y=True, showgrid=False, range=[0, max(max(rat_d) * 1.25, u_anios_d * 1.4)])
            st.plotly_chart(fig_d, use_container_width=True)

            ult_rat_d = rat_d[-1]
            eval_d = "✅ BALANCE BLINDADO" if ult_rat_d <= u_anios_d else ("🟡 APALANCAMIENTO MANEJABLE" if ult_rat_d <= u_anios_max else "🚨 EXCESO DE DEUDA")
            st.markdown(
                f'<div class="explicacion-graf notranslate" translate="no">'
                f'💡 <strong>Diagnóstico Deuda Neta:</strong> Deuda Neta de <strong>{f_millones(nd_d[-1], sym)}</strong> frente a <strong>{f_millones(f_d[-1], sym)}</strong> de {etiqueta_fcf} anual. '
                f'Tardaría <strong style="color:{"#21c354" if ult_rat_d <= u_anios_d else "#ff4b4b"};">{f_num(ult_rat_d, 2)} años</strong> de caja en cancelarla ({eval_d}).</div>',
                unsafe_allow_html=True,
            )
        else:
            st.info("Datos insuficientes para el ratio Deuda Neta / Caja.")

    with g4_c2:
        st.markdown("#### ⏳ Liquidez vs Vencimientos de Deuda (Corto y Largo Plazo)")
        if not bs_stmt.empty:
            st_debt = ultimo_valor_tabla(bs_stmt, ["Current Debt", "Current Debt And Capital Lease Obligation", "Short Long Term Debt", "Short Term Debt"]) * fx_rate
            lt_debt = ultimo_valor_tabla(bs_stmt, ["Long Term Debt", "Long Term Debt And Capital Lease Obligation"]) * fx_rate
            caja_bs = ultimo_valor_tabla(bs_stmt, ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments", "Cash"]) * fx_rate or total_cash

            if st_debt > 0 or lt_debt > 0 or caja_bs > 0:
                fig_v = go.Figure()
                fig_v.add_trace(go.Bar(y=["Balance Actual"], x=[caja_bs], name="Liquidez (Caja)", orientation="h", marker_color="#21c354", text=f_millones(caja_bs, sym), textposition="inside"))
                fig_v.add_trace(go.Bar(y=["Balance Actual"], x=[st_debt], name="Deuda Corto (< 1 Año)", orientation="h", marker_color="#ff9800", text=f_millones(st_debt, sym), textposition="inside"))
                fig_v.add_trace(go.Bar(y=["Balance Actual"], x=[lt_debt], name="Deuda Largo (> 1 Año)", orientation="h", marker_color="#ff4b4b", text=f_millones(lt_debt, sym), textposition="inside"))
                fig_v.update_layout(
                    barmode="stack",
                    template="plotly_dark",
                    height=310,
                    margin=dict(l=0, r=0, t=20, b=66),
                    hovermode="y unified",
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    legend=dict(orientation="h", yanchor="top", y=-0.24, xanchor="center", x=0.5),
                    xaxis=dict(showticklabels=False, title=""),
                )
                st.plotly_chart(fig_v, use_container_width=True)

                cob_cp = (caja_bs / st_debt * 100.0) if st_debt > 0 else 999.0
                tot_deuda_plazos = st_debt + lt_debt
                peso_cp = (st_debt / tot_deuda_plazos * 100.0) if tot_deuda_plazos > 0 else 0.0
                peso_lp = (lt_debt / tot_deuda_plazos * 100.0) if tot_deuda_plazos > 0 else 0.0
                eval_liq = (
                    "✅ EXCELENTE LIQUIDEZ (cubre ≥100% sin refinanciar)"
                    if cob_cp >= 100.0
                    else ("🟡 COBERTURA SUFICIENTE" if cob_cp >= 60.0 else "⚠️ RIESGO DE REFINANCIACIÓN A CORTO PLAZO")
                )
                c_liq = "#21c354" if cob_cp >= 100.0 else ("#faca2b" if cob_cp >= 60.0 else "#ff4b4b")

                st.markdown(
                    f'<div class="explicacion-graf notranslate" translate="no">'
                    f'💡 <strong>Desglose de Deuda ({ticker_symbol}):</strong> '
                    f'Caja: <strong style="color:#21c354;">{f_millones(caja_bs, sym)}</strong> · '
                    f'Corto plazo (&lt;1A): <strong style="color:#ff9800;">{f_millones(st_debt, sym)} ({f_num(peso_cp, 1, "%")})</strong> · '
                    f'Largo plazo (&gt;1A): <strong style="color:#ff4b4b;">{f_millones(lt_debt, sym)} ({f_num(peso_lp, 1, "%")})</strong>.<br>'
                    f'Cobertura de vencimientos a corto plazo con caja: <strong style="color:{c_liq};">{f_num(cob_cp, 0, "%")}</strong> ➔ <strong>{eval_liq}</strong> '
                    f'<em>(Criterio DGI: caja ≥ 100% deuda corto plazo y corto plazo &lt; 25% del pasivo)</em>.</div>',
                    unsafe_allow_html=True,
                )
            else:
                st.info("No hay desglose de deuda a corto/largo plazo en Yahoo Finance para esta empresa.")
        else:
            st.info("Balance no disponible en Yahoo Finance para desglosar deuda por plazos.")

    # Múltiplos empresariales adicionales (EV/FCF y EV/EBITDA)
    with st.expander("🔬 Ver múltiplos empresariales históricos: EV / FCF y EV / EBITDA", expanded=False):
        yearly_closes = historial_completo["Close"].resample("YE").last()
        yearly_closes.index = yearly_closes.index.year

        ex_c3, ex_c4 = st.columns(2)
        with ex_c3:
            st.markdown(f"##### ⚖️ Múltiplo Empresarial: EV / {etiqueta_fcf}")
            years_ev = sorted(list(set(fcf_s.index) & set(s_shares.index) & set(yearly_closes.index)))
            if years_ev:
                u_evf = 15.0 if es_reit_puro else 16.0
                x_ev = [str(y) for y in years_ev]
                ev_vals = [float(yearly_closes[y] * s_shares[y] + s_debt.get(y, 0.0) - s_cash.get(y, 0.0)) for y in years_ev]
                f_vals = [float(fcf_s[y]) for y in years_ev]
                r_vals = [(ev / f) if f > 0 else 0.0 for ev, f in zip(ev_vals, f_vals)]
                fig_ev = go.Figure(go.Scatter(x=x_ev, y=r_vals, mode="lines+markers+text", text=[f_num(v, 1, "x") for v in r_vals], textposition="top center", line=dict(color="#00d4ff", width=2.4)))
                fig_ev.add_hline(y=u_evf, line_dash="dash", line_color="#21c354", annotation_text=f"Meta ≤{u_evf:.0f}x")
                fig_ev.update_layout(template="plotly_dark", height=240, margin=dict(l=0, r=0, t=18, b=10), yaxis_title=f"EV/{etiqueta_fcf} (x)", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
                st.plotly_chart(fig_ev, use_container_width=True)
            else:
                st.info("Datos insuficientes para EV/FCF.")

        with ex_c4:
            st.markdown("##### 🏢 Múltiplo Operativo: EV / EBITDA")
            years_eb = sorted(list(set(s_ebitda.index) & set(s_shares.index) & set(yearly_closes.index)))
            if years_eb:
                u_eve = 13.0 if (es_reit_puro or es_utility_pura) else 11.0
                x_eb = [str(y) for y in years_eb]
                ev_eb = [float(yearly_closes[y] * s_shares[y] + s_debt.get(y, 0.0) - s_cash.get(y, 0.0)) for y in years_eb]
                eb_vals = [float(s_ebitda[y]) for y in years_eb]
                r_eb = [(ev / eb) if eb > 0 else 0.0 for ev, eb in zip(ev_eb, eb_vals)]
                fig_eb = go.Figure(go.Scatter(x=x_eb, y=r_eb, mode="lines+markers+text", text=[f_num(v, 1, "x") for v in r_eb], textposition="top center", line=dict(color="#faca2b", width=2.4)))
                fig_eb.add_hline(y=u_eve, line_dash="dash", line_color="#21c354", annotation_text=f"Meta ≤{u_eve:.0f}x")
                fig_eb.update_layout(template="plotly_dark", height=240, margin=dict(l=0, r=0, t=18, b=10), yaxis_title="EV/EBITDA (x)", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
                st.plotly_chart(fig_eb, use_container_width=True)
            else:
                st.info("Datos insuficientes para EV/EBITDA.")

    # ==========================================================================
    # SECCIÓN 4: REGLA DE CHOWDER Y PROYECCIÓN DE RENTA A 15 AÑOS (DRIP)
    # ==========================================================================
    section_header(
        "sec-chowder",
        "SECCIÓN 4",
        "🥣 Regla de Chowder y Proyección de Renta a 15 Años",
        f"Orden simulada: {f_num(capital_simulado, 0, sym)} · {'DRIP Activo ❄️' if activar_drip else 'Sin DRIP'}",
    )

    tasas_disp = [t for t in [dgr_5y, dgr_periodo, dgr_3y] if t is not None]
    dgr_conservador = min(tasas_disp) if tasas_disp else (dgr_1y if dgr_1y is not None else 0.0)
    if dgr_1y is not None and dgr_1y < (dgr_conservador * 0.6):
        dgr_conservador = (dgr_conservador + max(0.0, dgr_1y)) / 2.0
    yield_topado = min(yield_actual, 6.5)
    chowder_cons = (yield_topado + dgr_conservador) if tasas_disp else None

    ch1, ch2, ch3 = st.columns(3)
    with ch1:
        if chowder_5y is not None:
            diff_5 = chowder_5y - chowder_target
            ok_5 = chowder_5y >= chowder_target
            c_b5 = "#21c354" if ok_5 else ("#faca2b" if diff_5 >= -1.5 else "#ff4b4b")
            b_5 = "badge-verde" if ok_5 else ("badge-ambar" if diff_5 >= -1.5 else "badge-rojo")
            pct_5 = min(100.0, max(0.0, (chowder_5y / chowder_target) * 100.0))
            st.markdown(
                f'<div class="card-dgi notranslate" translate="no">'
                f'<div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:5px;">'
                f'<span style="color:#aaa; font-size:0.83rem;">🥣 Chowder Clásico (DGR 5A)</span>'
                f'<span class="{b_5}">{f_num(diff_5, 1, " pts", True)}</span></div>'
                f'<div style="font-size:1.0rem; color:#ccc; margin-bottom:6px;">'
                f'<strong style="color:#00d4ff;">{f_num(yield_actual, 2, "%")}</strong> + <strong style="color:#faca2b;">{f_num(dgr_5y, 2, "%")}</strong> = '
                f'<strong style="font-size:1.4rem; color:#fff;">{f_num(chowder_5y, 1)}</strong> <span style="font-size:0.8rem; color:#888;">(Meta ≥{f_num(chowder_target, 0)})</span></div>'
                f'<div class="barra-fondo"><div style="width:{pct_5:.1f}%; height:100%; background:{c_b5};"></div></div>'
                f'<div style="font-size:0.74rem; color:#888;">{criterio_chowder_txt}</div></div>',
                unsafe_allow_html=True,
            )
        else:
            st.info("Sin historial de 5 años completo para Chowder Clásico.")

    with ch2:
        if chowder_cons is not None:
            diff_c = chowder_cons - chowder_target
            ok_c = (chowder_cons >= chowder_target) and (dgr_conservador >= 2.0)
            c_bc = "#21c354" if ok_c else ("#faca2b" if diff_c >= -1.5 and dgr_conservador >= 1.5 else "#ff4b4b")
            b_c = "badge-verde" if ok_c else ("badge-ambar" if diff_c >= -1.5 else "badge-rojo")
            pct_c = min(100.0, max(0.0, (chowder_cons / chowder_target) * 100.0))
            st.markdown(
                f'<div class="card-dgi notranslate" translate="no">'
                f'<div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:5px;">'
                f'<span style="color:#aaa; font-size:0.83rem;">🛡️ Chowder Estricto (Conservador)</span>'
                f'<span class="{b_c}">{f_num(diff_c, 1, " pts", True)}</span></div>'
                f'<div style="font-size:1.0rem; color:#ccc; margin-bottom:6px;">'
                f'<strong style="color:#00d4ff;">{f_num(yield_topado, 2, "%")}</strong> + <strong style="color:#b388ff;">{f_num(dgr_conservador, 2, "%")}</strong> = '
                f'<strong style="font-size:1.4rem; color:#fff;">{f_num(chowder_cons, 1)}</strong> <span style="font-size:0.8rem; color:#888;">(Meta ≥{f_num(chowder_target, 0)})</span></div>'
                f'<div class="barra-fondo"><div style="width:{pct_c:.1f}%; height:100%; background:{c_bc};"></div></div>'
                f'<div style="font-size:0.74rem; color:#888;">Usa DGR mínimo entre 3A/5A/{años_analisis}A e inercia (Yield topado 6,5%).</div></div>',
                unsafe_allow_html=True,
            )

    with ch3:
        if chowder_5y is not None:
            if chowder_5y >= chowder_target or (yield_req_chowder is not None and yield_req_chowder <= 0):
                st.markdown(
                    f'<div class="card-dgi notranslate" translate="no">'
                    f'<span style="color:#aaa; font-size:0.83rem;">🎯 Precio Objetivo Chowder</span>'
                    f'<div style="display:flex; justify-content:space-between; align-items:baseline; margin:8px 0;">'
                    f'<strong style="font-size:1.35rem; color:#21c354;">Cumple hoy</strong><span class="badge-verde">En Precio</span></div>'
                    f'<div style="font-size:0.75rem; color:#888;">Suelo Estricto Weiss sigue marcando {f_num(precio_compra, 2, sym)}.</div></div>',
                    unsafe_allow_html=True,
                )
            elif precio_obj_chowder:
                dist_ch = ((precio_actual - precio_obj_chowder) / precio_obj_chowder) * 100.0
                st.markdown(
                    f'<div class="card-dgi notranslate" translate="no">'
                    f'<div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">'
                    f'<span style="color:#aaa; font-size:0.83rem;">🎯 Precio Objetivo Chowder</span>'
                    f'<span class="badge-rojo">{f_num(dist_ch, 1, "%", True)}</span></div>'
                    f'<div style="font-size:1.4rem; font-weight:800; color:#e040fb; margin-bottom:4px;">{f_num(precio_obj_chowder, 2, sym)}</div>'
                    f'<div style="font-size:0.75rem; color:#888;">Exige Yield inicial del {f_num(yield_req_chowder, 2, "%")} para sumar {f_num(chowder_target, 0)}.</div></div>',
                    unsafe_allow_html=True,
                )

    # Proyección a 15 Años (DRIP vs Sin DRIP)
    dgr_proy = max(0.0, min(14.0, dgr_conservador))
    años_proy = list(range(1, 16))
    acc_ini_p = capital_simulado / precio_actual if precio_actual > 0 else 0.0
    acc_drip = acc_ini_p
    renta_sin, renta_con, yoc_sin, yoc_con, real_hoy, div_acc_list, acc_drip_list = [], [], [], [], [], [], []

    for a in años_proy:
        fc = (1.0 + dgr_proy / 100.0) ** a
        d_a = forward_dividend * fc
        p_a = precio_actual * fc
        r_s = acc_ini_p * d_a * net_mult
        r_c = acc_drip * d_a * net_mult
        if p_a > 0:
            acc_drip += r_c / p_a
        r_act = r_c if activar_drip else r_s
        div_acc_list.append(d_a)
        renta_sin.append(r_s)
        renta_con.append(r_c)
        yoc_sin.append((r_s / capital_simulado) * 100.0 if capital_simulado > 0 else 0.0)
        yoc_con.append((r_c / capital_simulado) * 100.0 if capital_simulado > 0 else 0.0)
        acc_drip_list.append(acc_drip)
        real_hoy.append(r_act / ((1.025) ** a))

    s_renta = renta_con if activar_drip else renta_sin
    s_yoc = yoc_con if activar_drip else yoc_sin
    tot_divs_15a = float(np.sum(s_renta))
    payback_15a = (tot_divs_15a / capital_simulado) * 100.0 if capital_simulado > 0 else 0.0
    año_7pct = next((f"Año {a} ({año_actual + a})" for a, yv in zip(años_proy, s_yoc) if yv >= 7.0), "> 15 años")

    cp1, cp2 = st.columns([1.85, 1.0])
    with cp1:
        x_yoc = [f"{año_actual + a}<br><span style='color:#faca2b; font-size:10px'>{f_num(yv, 1, '%')}</span>" for a, yv in zip(años_proy, s_yoc)]
        fig_p15 = make_subplots(specs=[[{"secondary_y": True}]])
        fig_p15.add_trace(
            go.Bar(
                x=x_yoc,
                y=s_renta,
                name=f"Renta Neta ({sym})",
                marker=dict(color="rgba(0, 180, 235, 0.52)", line=dict(color="rgba(0, 212, 255, 0.85)", width=1)),
                text=[f_num(v, 0, sym) for v in s_renta],
                textposition="outside",
                textfont=dict(color="#e5e7eb", size=11),
            ),
            secondary_y=False,
        )
        fig_p15.add_trace(
            go.Scatter(
                x=x_yoc,
                y=yoc_sin,
                name="YoC Neto Sin DRIP",
                mode="lines+markers",
                line=dict(color="#ff4081", width=2.8, dash="dash" if activar_drip else "solid"),
                marker=dict(size=6, color="#ff4081", line=dict(width=1, color="#111827")),
            ),
            secondary_y=True,
        )
        if activar_drip:
            fig_p15.add_trace(
                go.Scatter(
                    x=x_yoc,
                    y=yoc_con,
                    name="YoC Neto Con DRIP",
                    mode="lines+markers",
                    line=dict(color="#faca2b", width=3.0),
                    marker=dict(size=7, color="#faca2b", line=dict(width=1, color="#111827")),
                ),
                secondary_y=True,
            )
        fig_p15.update_layout(
            template="plotly_dark",
            height=330,
            margin=dict(l=0, r=0, t=12, b=40),
            hovermode="x unified",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            legend=dict(orientation="h", yanchor="top", y=-0.18, xanchor="center", x=0.5),
        )
        fig_p15.update_yaxes(title_text=f"Renta Neta ({sym})", secondary_y=False)
        fig_p15.update_yaxes(title_text="YoC Neto (%)", secondary_y=True, showgrid=False)
        st.plotly_chart(fig_p15, use_container_width=True)

    with cp2:
        st.markdown(
            f"""
            <div class="card-dgi notranslate" translate="no">
                <div style="font-size:0.86rem; color:#00d4ff; font-weight:700; margin-bottom:8px;">🔮 Resumen Bola de Nieve (15 Años · DGR {f_num(dgr_proy, 1, '%')})</div>
                <div style="font-size:0.84rem; color:#ddd; line-height:1.68;">
                    • <strong>Renta Neta Año 1 → 15:</strong> <strong>{f_num(s_renta[0], 2, sym)}</strong> → <strong style="color:#21c354;">{f_num(s_renta[-1], 2, sym)}/año</strong><br>
                    • <strong>Poder Adquisitivo (hoy):</strong> {f_num(real_hoy[-1], 2, sym)}/año <em>(-2,5% infl.)</em><br>
                    • <strong>Cobrado Acumulado 15A:</strong> <strong style="color:#00d4ff;">{f_num(tot_divs_15a, 2, sym)}</strong> ({f_num(payback_15a, 1, '%')} capital)<br>
                    • <strong>YoC Neto Año 15:</strong> <strong style="color:#faca2b;">{f_num(s_yoc[-1], 2, '%')}</strong> (Meta 7%: {año_7pct})<br>
                    • <strong>Títulos finales:</strong> {f_num(acc_drip_list[-1] if activar_drip else acc_ini_p, 2)} <em>(inicio: {f_num(acc_ini_p, 2)})</em>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        # Mapa compacto Weiss vs Chowder
        niv_n = ["Hoy", "Suelo Weiss", "Precio Justo"]
        niv_v = [precio_actual, precio_compra, precio_justo]
        niv_c = ["#00d4ff", "#21c354", "#faca2b"]
        if precio_obj_chowder and 0 < precio_obj_chowder < precio_justo * 2.2:
            niv_n.insert(2, "Obj. Chowder")
            niv_v.insert(2, precio_obj_chowder)
            niv_c.insert(2, "#e040fb")
        fig_nv = go.Figure(go.Bar(y=niv_n, x=niv_v, orientation="h", marker_color=niv_c, text=[f_num(v, 2, sym) for v in niv_v], textposition="auto"))
        fig_nv.update_layout(template="plotly_dark", height=165, margin=dict(l=0, r=10, t=8, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", xaxis=dict(showticklabels=False))
        st.plotly_chart(fig_nv, use_container_width=True)

    with st.expander("📅 Ver tabla de hitos (Años 1, 5, 10 y 15)", expanded=False):
        filas_h = []
        for idx in [0, 4, 9, 14]:
            an = años_proy[idx]
            acum = float(np.sum(s_renta[: idx + 1]))
            filas_h.append(
                {
                    "Horizonte": f"Año {an} ({año_actual + an})",
                    f"Div./Acción ({sym})": f_num(div_acc_list[idx], 2, sym),
                    "Títulos": f_num(acc_drip_list[idx] if activar_drip else acc_ini_p, 2),
                    f"Renta Neta ({sym})": f_num(s_renta[idx], 2, sym),
                    f"Real Hoy ({sym})": f_num(real_hoy[idx], 2, sym),
                    "YoC Neto": f_num(s_yoc[idx], 2, "%"),
                    f"Acumulado ({sym})": f"{f_num(acum, 2, sym)} ({f_num((acum / capital_simulado) * 100.0, 1, '%')})",
                }
            )
        st.dataframe(pd.DataFrame(filas_h), use_container_width=True, hide_index=True)

    # ==========================================================================
    # SECCIÓN 5: LUPA DE FRANCOTIRADOR — TIMING TÉCNICO (ÚLTIMOS 2 MESES)
    # ==========================================================================
    section_header(
        "sec-tecnico",
        "SECCIÓN 5",
        "🔎 Lupa de Francotirador — Timing Técnico",
        "Últimos 2 meses · Confluencia Bandas Weiss + SMA 200/1000 + Volumen + RSI + MACD",
    )

    sma_200_full = historial_completo["Close"].rolling(200).mean()
    sma_1000_full = historial_completo["Close"].rolling(1000).mean()
    df_tech_full = historial_analisis[historial_analisis.index >= (hoy_ts - pd.DateOffset(years=1))].copy()

    if len(df_tech_full) > 30:
        df_tech_full["Precio_Compra"] = (df_tech_full["Div_Anual"] / yield_infravalorado) * 100.0
        df_tech_full["Precio_Acum"] = (df_tech_full["Div_Anual"] / yield_acumulacion) * 100.0
        df_tech_full["Precio_Justo"] = (df_tech_full["Div_Anual"] / yield_medio) * 100.0
        df_tech_full["Precio_Venta"] = (df_tech_full["Div_Anual"] / yield_sobrevalorado) * 100.0
        df_tech_full["SMA_200"] = sma_200_full.reindex(df_tech_full.index)
        df_tech_full["SMA_1000"] = sma_1000_full.reindex(df_tech_full.index)

        ema12 = df_tech_full["Close"].ewm(span=12, adjust=False).mean()
        ema26 = df_tech_full["Close"].ewm(span=26, adjust=False).mean()
        df_tech_full["MACD"] = ema12 - ema26
        df_tech_full["Signal"] = df_tech_full["MACD"].ewm(span=9, adjust=False).mean()
        df_tech_full["Histogram"] = df_tech_full["MACD"] - df_tech_full["Signal"]

        delta_p = df_tech_full["Close"].diff()
        gain = delta_p.clip(lower=0).ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
        loss = (-delta_p.clip(upper=0)).ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
        df_tech_full["RSI"] = 100.0 - (100.0 / (1.0 + gain / loss.replace(0, np.nan)))

        df_tech = df_tech_full[df_tech_full.index >= (hoy_ts - pd.DateOffset(months=2))].copy()
        if not df_tech.empty:
            ult_macd = float(df_tech["MACD"].iloc[-1])
            ult_sig = float(df_tech["Signal"].iloc[-1])
            ult_hist = float(df_tech["Histogram"].iloc[-1])
            pen_hist = float(df_tech["Histogram"].iloc[-2]) if len(df_tech) > 1 else 0.0
            ult_rsi = float(df_tech["RSI"].iloc[-1]) if pd.notna(df_tech["RSI"].iloc[-1]) else 50.0
            ult_s200 = float(df_tech["SMA_200"].iloc[-1]) if pd.notna(df_tech["SMA_200"].iloc[-1]) else None
            ult_s1000 = float(df_tech["SMA_1000"].iloc[-1]) if pd.notna(df_tech["SMA_1000"].iloc[-1]) else None

            avg_vol = float(df_tech["Volume"].mean()) if "Volume" in df_tech.columns else 0.0
            ratio_vol = (float(df_tech["Volume"].tail(5).max()) / avg_vol) if avg_vol > 0 else 1.0

            c_rsi = "#21c354" if ult_rsi <= 35 else ("#ff4b4b" if ult_rsi >= 70 else "#faca2b")
            c_macd = "#21c354" if ult_macd > ult_sig else ("#faca2b" if ult_hist > pen_hist else "#ff4b4b")
            est_rsi = "sobreventa (<35)" if ult_rsi <= 35 else ("sobrecompra (>70)" if ult_rsi >= 70 else "neutral")
            est_macd = "cruce alcista" if ult_macd > ult_sig else ("frenada bajista" if ult_hist > pen_hist else "fase bajista")
            txt_s200 = f"SMA 200: <strong>{f_num(ult_s200, 2, sym)}</strong> ({f_num(((precio_actual - ult_s200) / ult_s200) * 100.0, 1, '%', True)})" if ult_s200 else ""
            txt_s1000 = f" · SMA 1000: <strong>{f_num(ult_s1000, 2, sym)}</strong> ({f_num(((precio_actual - ult_s1000) / ult_s1000) * 100.0, 1, '%', True)})" if ult_s1000 else ""
            confluencia = (precio_actual <= precio_acumulacion) and (ult_rsi <= 42 or ult_macd > ult_sig or (ult_s1000 and precio_actual <= ult_s1000 * 1.03))
            msg_conf = " 🎯 <strong style='color:#21c354;'>SEÑAL DE FRANCOTIRADOR ACTIVA (Confluencia Fundamental + Técnica)</strong>" if confluencia else ""

            st.markdown(
                f'<div class="explicacion-graf notranslate" translate="no" style="margin-top:0;">'
                f'🧠 <strong>Lectura Técnica en Vivo ({f_num(precio_actual, 2, sym)}):</strong> {txt_s200}{txt_s1000} · '
                f'RSI: <strong style="color:{c_rsi};">{f_num(ult_rsi, 1)}</strong> ({est_rsi}) · '
                f'MACD: <strong style="color:{c_macd};">{est_macd}</strong> · '
                f'Volumen pico 5d: <strong>{f_num(ratio_vol, 2, "x")}</strong>.{msg_conf}</div>',
                unsafe_allow_html=True,
            )

            col_vol = ["#21c354" if r["Close"] >= r["Open"] else "#ff4b4b" for _, r in df_tech.iterrows()]
            col_hist = ["#21c354" if v >= 0 else "#ff4b4b" for v in df_tech["Histogram"]]

            fig_t = make_subplots(rows=4, cols=1, shared_xaxes=True, vertical_spacing=0.025, row_heights=[0.46, 0.14, 0.20, 0.20])
            fig_t.add_trace(
                go.Ohlc(
                    x=df_tech.index,
                    open=df_tech["Open"],
                    high=df_tech["High"],
                    low=df_tech["Low"],
                    close=df_tech["Close"],
                    name="Precio",
                    increasing_line_color="#21c354",
                    decreasing_line_color="#ff4b4b",
                    showlegend=False,
                ),
                row=1,
                col=1,
            )
            fig_t.add_trace(go.Scatter(x=df_tech.index, y=df_tech["Precio_Venta"], name="Techo P05", line=dict(color="#ff4b4b", width=1.3, dash="dash"), visible="legendonly"), row=1, col=1)
            fig_t.add_trace(go.Scatter(x=df_tech.index, y=df_tech["Precio_Justo"], name="Precio Justo", line=dict(color="rgba(255,255,255,0.45)", width=1.1, dash="dot"), visible="legendonly"), row=1, col=1)
            fig_t.add_trace(go.Scatter(x=df_tech.index, y=df_tech["Precio_Acum"], name="Acumulación P90", line=dict(color="#00d4ff", width=1.4, dash="dot"), visible="legendonly"), row=1, col=1)
            fig_t.add_trace(go.Scatter(x=df_tech.index, y=df_tech["Precio_Compra"], name="Suelo P95", line=dict(color="#21c354", width=1.6, dash="dash")), row=1, col=1)
            fig_t.add_trace(go.Scatter(x=df_tech.index, y=df_tech["SMA_200"], name="SMA 200", line=dict(color="#faca2b", width=1.4, dash="dot"), visible="legendonly"), row=1, col=1)
            fig_t.add_trace(go.Scatter(x=df_tech.index, y=df_tech["SMA_1000"], name="SMA 1000", line=dict(color="#ff9100", width=2.0), visible="legendonly"), row=1, col=1)

            fig_t.add_trace(go.Bar(x=df_tech.index, y=df_tech["Volume"], name="Volumen", marker_color=col_vol, showlegend=False), row=2, col=1)
            fig_t.add_trace(go.Scatter(x=df_tech.index, y=df_tech["RSI"], name="RSI", line=dict(color="#b388ff", width=1.8), showlegend=False), row=3, col=1)
            fig_t.add_hline(y=70, line_dash="dot", line_color="#ff4b4b", row=3, col=1)
            fig_t.add_hline(y=30, line_dash="dot", line_color="#21c354", row=3, col=1)
            fig_t.add_trace(go.Bar(x=df_tech.index, y=df_tech["Histogram"], name="Hist.", marker_color=col_hist, showlegend=False), row=4, col=1)
            fig_t.add_trace(go.Scatter(x=df_tech.index, y=df_tech["MACD"], name="MACD", line=dict(color="#00d4ff", width=1.5), showlegend=False), row=4, col=1)
            fig_t.add_trace(go.Scatter(x=df_tech.index, y=df_tech["Signal"], name="Señal", line=dict(color="#ff9900", width=1.5), showlegend=False), row=4, col=1)

            fig_t.update_yaxes(title_text=f"Precio ({sym})", row=1, col=1)
            fig_t.update_yaxes(title_text="Vol", row=2, col=1)
            fig_t.update_yaxes(title_text="RSI", range=[15, 85], row=3, col=1)
            fig_t.update_yaxes(title_text="MACD", row=4, col=1)
            fig_t.update_layout(
                template="plotly_dark",
                height=720,
                margin=dict(l=0, r=0, t=12, b=0),
                hovermode="x unified",
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                xaxis_rangeslider_visible=False,
                legend=dict(orientation="h", yanchor="top", y=-0.04, xanchor="center", x=0.5),
            )
            fig_t.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])])
            st.plotly_chart(fig_t, use_container_width=True)
    else:
        st.info("Historial reciente insuficiente para construir la Lupa de Francotirador.")

    # ==========================================================================
    # SECCIÓN 6: AUDITORÍA DE DATOS, FISCALIDAD CDI Y EXPORTAR CSV
    # ==========================================================================
    section_header(
        "sec-datos",
        "SECCIÓN 6",
        "📋 Auditoría de Datos, Fiscalidad CDI y Exportar CSV",
        "Resumen tabular, desglose fiscal España, pagos crudos Yahoo y descarga",
    )

    with st.expander("🧾 Ver tablas de bandas, fiscalidad CDI, histórico de dividendos y descarga CSV", expanded=False):
        t_c1, t_c2 = st.columns(2)
        with t_c1:
            st.markdown("##### Resumen de Bandas Weiss")
            st.markdown(
                f"""
                <table class="styled-table">
                    <thead><tr><th>Zona</th><th>Yield Bruto</th><th>Yield Neto</th><th>Precio ({sym})</th></tr></thead>
                    <tbody>
                        <tr><td style="color:#21c354; font-weight:600;">🟢 Suelo P95</td><td>{f_num(yield_infravalorado, 2, '%')}</td><td>{f_num(yield_infravalorado * net_mult, 2, '%')}</td><td><b>{f_num(precio_compra, 2)}</b></td></tr>
                        <tr><td style="color:#00d4ff; font-weight:600;">🔵 Acumulación P90</td><td>{f_num(yield_acumulacion, 2, '%')}</td><td>{f_num(yield_acumulacion * net_mult, 2, '%')}</td><td><b>{f_num(precio_acumulacion, 2)}</b></td></tr>
                        <tr><td style="color:#faca2b; font-weight:600;">🟡 Precio Justo</td><td>{f_num(yield_medio, 2, '%')}</td><td>{f_num(yield_medio * net_mult, 2, '%')}</td><td><b>{f_num(precio_justo, 2)}</b></td></tr>
                        <tr><td style="color:#ff4b4b; font-weight:600;">🔴 Techo P05</td><td>{f_num(yield_sobrevalorado, 2, '%')}</td><td>{f_num(yield_sobrevalorado * net_mult, 2, '%')}</td><td><b>{f_num(precio_venta, 2)}</b></td></tr>
                        <tr><td style="color:{color_actual}; font-weight:700;">● Actual</td><td><b>{f_num(yield_actual, 2, '%')}</b></td><td><b>{f_num(yield_actual * net_mult, 2, '%')}</b></td><td><b>{f_num(precio_actual, 2)}</b></td></tr>
                    </tbody>
                </table>
                """,
                unsafe_allow_html=True,
            )

        with t_c2:
            st.markdown("##### Desglose Fiscal Aplicado (España / CDI)")
            st.markdown(
                f"""
                <table class="styled-table">
                    <thead><tr><th>Concepto</th><th>Valor</th></tr></thead>
                    <tbody>
                        <tr><td>País fiscal detectado</td><td><b>{pais_nombre}</b></td></tr>
                        <tr><td>Retención en origen / Límite CDI</td><td>{ret_origen:g}% / {limite_cdi:g}%</td></tr>
                        <tr><td>Exceso no deducible en Renta</td><td><b>{fiscal['exceso_no_deducible']:g}%</b></td></tr>
                        <tr><td>IRPF base del ahorro (España)</td><td>{impuesto_pct:g}%</td></tr>
                        <tr><td>Carga efectiva tras Renta (Casilla 0588)</td><td><b>{f_num(fiscal['carga_renta'], 2, '%')}</b></td></tr>
                        <tr><td>Carga efectiva en cobro en cascada</td><td>{f_num(fiscal['carga_cascada'], 2, '%')}</td></tr>
                    </tbody>
                </table>
                """,
                unsafe_allow_html=True,
            )

        d_c1, d_c2 = st.columns(2)
        with d_c1:
            st.markdown("##### Histórico Anual de Dividendos")
            yoy_tab = dividendos_barras.pct_change() * 100.0
            filas_div = []
            for yr in sorted(dividendos_barras.index, reverse=True):
                etiq = f"{yr} (Est.)" if yr == año_actual else (f"{yr}*" if yr in anios_norm else str(yr))
                vb = float(divs_por_año.get(yr, dividendos_barras.loc[yr]))
                vn = float(dividendos_barras.loc[yr])
                vy = yoy_tab.loc[yr]
                filas_div.append(
                    {
                        "Año": etiq,
                        f"Bruto Yahoo ({sym})": f_num(vb, 4),
                        f"Usado Weiss ({sym})": f_num(vn, 4),
                        "YoY": "—" if pd.isna(vy) else f_num(vy, 1, "%", True),
                    }
                )
            st.dataframe(pd.DataFrame(filas_div), use_container_width=True, hide_index=True, height=260)

        with d_c2:
            st.markdown("##### Pagos Crudos de Yahoo Finance")
            if not divs_clean.empty:
                df_crudos = pd.DataFrame(
                    {
                        "Fecha Ex-Div": divs_clean.index.strftime("%d/%m/%Y"),
                        f"Importe ({sym})": [f_num(v, 4) for v in divs_clean.values],
                    }
                ).iloc[::-1]
                st.dataframe(df_crudos, use_container_width=True, hide_index=True, height=260)
            else:
                st.info("Sin pagos crudos registrados.")

        df_export = df_graf[["Close", "Div_Anual", "Banda_Compra", "Banda_Acum", "Banda_Justo", "Banda_Venta"]].copy()
        df_export["Yield_Pct"] = historial_analisis["Yield_Diario"]
        st.download_button(
            label=f"📥 Descargar CSV completo ({ticker_symbol} · {años_analisis} años)",
            data=df_export.to_csv(),
            file_name=f"weiss_dgi_{ticker_symbol}_{años_analisis}a.csv",
            mime="text/csv",
            use_container_width=True,
        )


if ticker_symbol:
    try:
        ejecutar_analisis_completo()
    except Exception as e:
        st.error(f"Se ha producido un error al analizar **{ticker_symbol}**: {e}")
