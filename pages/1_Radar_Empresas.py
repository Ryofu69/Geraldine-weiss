
import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import datetime
from zoneinfo import ZoneInfo
import os
import json
import time
import warnings

warnings.filterwarnings('ignore')

st.set_page_config(page_title="Radar Watchlist - Weiss DGI & Chowder", page_icon="📡", layout="wide")

ARCHIVO_WATCHLIST = "watchlist.txt"
ARCHIVO_RATINGS = "ratings_crediticios.json"

_RATING_SCORE = {
    "AAA": 10.0, "AA+": 9.5, "AA": 9.0, "AA-": 8.5,
    "A+": 8.0, "A": 7.5, "A-": 7.0,
    "BBB+": 6.0, "BBB": 5.5, "BBB-": 5.0,
    "BB+": 4.0, "BB": 3.5, "BB-": 3.0,
    "B+": 2.5, "B": 2.0, "B-": 1.5, "CCC": 1.0,
}
_RATING_RANK = ["AAA", "AA+", "AA", "AA-", "A+", "A", "A-", "BBB+", "BBB", "BBB-", "BB+", "BB", "BB-", "B+", "B", "B-", "CCC"]

def _desviacion_rating_radar(real_lbl, sint_lbl):
    r_u = str(real_lbl or "").strip().upper()
    s_u = str(sint_lbl or "").strip().upper()
    if r_u not in _RATING_RANK or s_u not in _RATING_RANK:
        return None, "Sin comp.", "—"
    delta = _RATING_RANK.index(r_u) - _RATING_RANK.index(s_u)
    if delta == 0:
        return 0, "0 esc. (coincide)", f"🧮 {s_u} (0)"
    suf = "esc."
    signo = f"+{delta}" if delta > 0 else f"{delta}"
    return delta, f"{signo} {suf} ({'fórmula +' if delta > 0 else 'fórmula -'})", f"🧮 {s_u} ({signo})"

def _limpiar_dividendos_regulares(divs_raw: pd.Series, pagos_por_año: int, año_actual: int) -> pd.Series:
    """Filtra duplicados de Yahoo, dividendos extraordinarios puntuales (ej. TROW 2021, VID.MC 2024) y desfases 5/3 pagos."""
    s = divs_raw[divs_raw > 0].sort_index().copy()
    if s.empty:
        return pd.Series(dtype=float)
    if len(s) > 2:
        fechas, vals = s.index, s.values
        keep, i = [], 0
        while i < len(vals):
            if i < len(vals) - 1:
                delta_d = (fechas[i + 1] - fechas[i]).days
                diff_rel = abs(vals[i + 1] - vals[i]) / max(vals[i + 1], vals[i])
                if delta_d <= 7 and diff_rel <= 0.05:
                    keep.append(i + 1 if vals[i + 1] >= vals[i] else i)
                    i += 2
                    continue
            keep.append(i)
            i += 1
        s = s.iloc[keep]
    if pagos_por_año >= 3 and len(s) >= 5:
        keep_reg = []
        for idx_p in range(len(s)):
            v_p = float(s.iloc[idx_p])
            dt_p = s.index[idx_p]
            mismo_yr = s[s.index.year == dt_p.year]
            lo_i, hi_i = max(0, idx_p - 4), min(len(s), idx_p + 5)
            vec = [float(s.iloc[k]) for k in range(lo_i, hi_i) if k != idx_p]
            med_v = float(np.median(vec)) if vec else v_p
            cerca_otro = any(abs((s.index[k] - dt_p).days) <= 40 for k in range(lo_i, hi_i) if k != idx_p)
            if len(mismo_yr) > pagos_por_año and med_v > 0 and v_p > med_v * 1.55:
                continue
            if cerca_otro and med_v > 0 and v_p > med_v * 1.65:
                continue
            keep_reg.append(idx_p)
        if keep_reg:
            s = s.iloc[keep_reg]
    divs_anual = s.groupby(s.index.year).sum().sort_index()
    conteo_anual = s.groupby(s.index.year).count()
    if pagos_por_año in (2, 4, 12):
        for yr in list(divs_anual.index):
            if yr >= año_actual:
                continue
            c_yr = int(conteo_anual.get(yr, 0))
            if c_yr > 0 and c_yr != pagos_por_año and abs(c_yr - pagos_por_año) == 1:
                divs_anual.loc[yr] = (float(divs_anual.loc[yr]) / c_yr) * pagos_por_año
    anios_idx = list(divs_anual.index)
    for i in range(1, len(anios_idx) - 1):
        yr = anios_idx[i]
        if yr >= año_actual:
            continue
        v_cur = float(divs_anual.loc[yr])
        v_prev = float(divs_anual.loc[anios_idx[i - 1]])
        v_next = float(divs_anual.loc[anios_idx[i + 1]])
        if v_prev > 0 and v_next > 0 and v_cur > max(v_prev, v_next) * 1.40:
            divs_anual.loc[yr] = (v_prev + v_next) / 2.0
    return divs_anual

@st.cache_data(ttl=3600, show_spinner=False)
def cargar_ratings_verificados_radar():
    for ruta in (ARCHIVO_RATINGS, os.path.join(os.path.dirname(os.path.dirname(__file__)), ARCHIVO_RATINGS)):
        if os.path.exists(ruta):
            try:
                with open(ruta, "r", encoding="utf-8") as f:
                    data = json.load(f)
                return data.get("ratings", {}), data.get("fecha_actualizacion", "")
            except Exception:
                pass
    return {}, ""

def _rating_sintetico_radar(cob_int, dn_eb, es_util_reit, es_fin, roic_roe, tiene_caja_neta):
    """Calcula rating sintético equivalente a S&P (modelo Damodaran: Cobertura + Deuda Neta/EBITDA)."""
    if es_fin:
        if roic_roe is None:
            return None, 0.0
        g = "A+" if roic_roe >= 15 else ("A" if roic_roe >= 12 else ("A-" if roic_roe >= 9.5 else ("BBB+" if roic_roe >= 7.5 else "BBB")))
        return g, _RATING_SCORE[g]
    if tiene_caja_neta:
        if cob_int is None or cob_int >= 12.0:
            return "AA", 9.0
        if cob_int >= 7.0:
            return "AA-", 8.5
        return "A+", 8.0
    pts_cob = None
    if cob_int is not None:
        thresholds_c = (
            [(8.0, 9.0), (5.5, 8.0), (4.0, 7.5), (3.0, 7.0), (2.4, 6.0), (1.9, 5.5), (1.5, 5.0), (1.2, 4.0)]
            if es_util_reit else
            [(12.5, 9.5), (9.5, 9.0), (7.5, 8.0), (6.0, 7.5), (4.5, 7.0), (3.5, 6.0), (2.7, 5.5), (2.0, 5.0), (1.5, 4.0)]
        )
        pts_cob = 3.0
        for lim_c, sc_c in thresholds_c:
            if cob_int >= lim_c:
                pts_cob = sc_c
                break
    pts_lev = None
    if dn_eb is not None and 0 <= dn_eb < 900:
        thresholds_l = (
            [(2.5, 9.0), (3.5, 8.0), (4.5, 7.0), (5.5, 6.0), (6.5, 5.5), (7.5, 5.0), (9.0, 4.0)]
            if es_util_reit else
            [(0.8, 9.5), (1.5, 8.5), (2.0, 8.0), (2.5, 7.5), (3.0, 7.0), (3.6, 6.0), (4.2, 5.5), (5.0, 5.0), (6.0, 4.0)]
        )
        pts_lev = 3.0
        for lim_l, sc_l in thresholds_l:
            if dn_eb <= lim_l:
                pts_lev = sc_l
                break
    if pts_cob is None and pts_lev is None:
        return None, 0.0
    sc_comb = (pts_cob * 0.55 + pts_lev * 0.45) if (pts_cob is not None and pts_lev is not None) else (pts_cob if pts_cob is not None else pts_lev)
    for lim_s, lbl_g in (
        (9.3, "AA+"), (8.8, "AA"), (8.3, "AA-"), (7.8, "A+"), (7.3, "A"), (6.6, "A-"),
        (5.8, "BBB+"), (5.3, "BBB"), (4.7, "BBB-"), (3.8, "BB+"), (3.2, "BB"), (0.0, "B+"),
    ):
        if sc_comb >= lim_s:
            return lbl_g, _RATING_SCORE[lbl_g]
    return "B+", 2.5

def _eval_check(ok_v: bool, warn_v: bool):
    if ok_v:
        return "✅", 1.0
    if warn_v:
        return "⚠️", 0.5
    return "❌", 0.0

def calcular_ciclo_weiss_radar(closes: pd.Series, precio_act: float, p_p95: float, p_p90: float, p_p05: float):
    """
    Clasifica el ciclo Weiss (U, R, O, D) y detecta cuando una empresa en suelo (P95/P90)
    gira al alza (R) y está a punto de perder el suelo antes de que se escape.
    """
    if closes is None or closes.empty or precio_act <= 0 or p_p95 <= 0:
        return "N/D", "ND", "#9ca3af", ""
    c = closes.dropna().astype(float)
    n = len(c)
    sma50 = float(c.tail(50).mean()) if n >= 30 else None
    sma50_prev = float(c.iloc[-70:-20].mean()) if n >= 70 else None
    sma50_sube = bool(sma50 is not None and sma50_prev is not None and sma50 > sma50_prev * 1.002)
    ret_1m = ((precio_act / float(c.iloc[-22])) - 1.0) * 100.0 if n >= 22 and float(c.iloc[-22]) > 0 else None
    ret_3m = ((precio_act / float(c.iloc[-64])) - 1.0) * 100.0 if n >= 64 and float(c.iloc[-64]) > 0 else None
    min_52w = float(c.tail(252).min()) if n >= 20 else precio_act
    rebote_52w = ((precio_act / min_52w) - 1.0) * 100.0 if min_52w > 0 else 0.0

    sobre_sma50 = bool(sma50 is not None and precio_act >= sma50)
    girando_r = sobre_sma50 and ((ret_1m is not None and ret_1m > 1.5) or (ret_3m is not None and ret_3m > 2.0) or sma50_sube)
    fuerte_rebote = (rebote_52w >= 10.0) and (ret_1m is not None and ret_1m > 0.0)
    cayendo_d = (not sobre_sma50) and ((ret_3m is not None and ret_3m <= -3.0) or (ret_1m is not None and ret_1m <= -3.0))

    margen_p95 = ((p_p95 - precio_act) / precio_act) * 100.0
    margen_p90 = ((p_p90 - precio_act) / precio_act) * 100.0 if p_p90 > 0 else margen_p95
    dist_p95_txt = f_num(margen_p95, 1, "%", True)
    dist_p90_txt = f_num(margen_p90, 1, "%", True)
    det = (
        f"SMA50: {'Encima' if sobre_sma50 else 'Debajo'} | "
        f"1M: {f_num(ret_1m, 1, '%', True) if ret_1m is not None else 'N/D'} | "
        f"3M: {f_num(ret_3m, 1, '%', True) if ret_3m is not None else 'N/D'} | "
        f"Rebote mín.52s: +{f_num(rebote_52w, 1, '%')}"
    )

    if precio_act <= p_p95:
        if (girando_r or fuerte_rebote) and margen_p95 <= 7.0:
            return f"🚀 R · Escapa P95 ({dist_p95_txt})", "R_URG", "#ff9800", det
        if girando_r or fuerte_rebote:
            return f"↗️ R · Girando ({dist_p95_txt} a P95)", "R_INI", "#7cfc00", det
        if cayendo_d:
            return f"↘️ D · Cayendo ({dist_p95_txt} a P95)", "D_SUELO", "#00d4ff", det
        return f"🟢 U · Base P95 ({dist_p95_txt})", "U_BASE", "#21c354", det

    if p_p90 > 0 and precio_act <= p_p90:
        if (girando_r or fuerte_rebote) and margen_p90 <= 6.0:
            return f"🚀 R · Escapa P90 ({dist_p90_txt})", "R_URG", "#ff9800", det
        if girando_r or fuerte_rebote:
            return f"↗️ R · Saliendo ({dist_p90_txt} a P90)", "R_INI", "#7cfc00", det
        if cayendo_d:
            return f"↘️ D · Hacia P95 ({dist_p95_txt})", "D_ACERCA", "#00d4ff", det
        return f"🔵 U · Zona P90 ({dist_p90_txt})", "U_P90", "#29b6f6", det

    if p_p05 > 0 and precio_act >= p_p05:
        if cayendo_d:
            return "↘️ D · Desde Techo", "D_TOP", "#ff4b4b", det
        return "🔴 O · Techo P05", "O_TOP", "#ff4b4b", det

    if p_p90 > 0 and precio_act <= p_p90 * 1.05 and (girando_r or sobre_sma50):
        return "↗️ R · Recién salida", "R_MID", "#faca2b", det
    if sobre_sma50 or (ret_3m is not None and ret_3m >= 0):
        return "↗️ R · Alcista", "R_MID", "#21c354", det
    return "↘️ D · Corrigiendo", "D_MID", "#faca2b", det

MERMA_ORIGEN_PAIS = {
    'Switzerland': 20.0, 'Denmark': 12.0, 'Germany': 11.375, 'France': 10.0, 'Ireland': 10.0
}

ARISTOCRATAS_Y_KINGS = {
    'JNJ', 'PG', 'KO', 'PEP', 'MMM', 'LOW', 'CL', 'WMT', 'EMR', 'GPC', 'SYY', 'APD',
    'BDX', 'HRL', 'ITW', 'SWK', 'FRT', 'O', 'ABBV', 'ABT', 'MCD', 'ADP', 'TGT',
    'MKC', 'GD', 'CAT', 'CVX', 'XOM', 'IBM', 'ED', 'AWR', 'CINF', 'DOV', 'PH',
    'PPG', 'LEG', 'SJW', 'ADM', 'CB', 'AFL', 'ROP', 'SHW', 'SPGI', 'ECL', 'CTAS',
    'WPC', 'NNN', 'ESS', 'MAA', 'KMB', 'GIS', 'NDSN', 'CSL', 'BRO', 'GWW', 'NUE'
}

# ==========================================
# PALETA DE COLORES UNIFICADA POR ESTADO
# ==========================================
MAPA_COLORES_ESTADO = {
    "👑 COMPRA FUERTE": "#7cfc00",       # Verde Lima Brillante (P95 + Calidad Élite + Chowder)
    "⭐ COMPRA CALIDAD (P95)": "#2ee88a", # Verde Esmeralda (P95 + Calidad Élite sin Chowder)
    "🟢 COMPRA (P95)": "#21c354",        # Verde Compra P95
    "🔵 ACUMULAR (P90)": "#00d4ff",      # Azul P90 (Acumulación)
    "🟡 MANTENER": "#faca2b",            # Amarillo Mantener
    "⚠️ TRAMPA VALOR": "#ff9800",        # Naranja Alerta (Trampa de Valor)
    "⚪ RIESGO / BAJA CALIDAD": "#9e9e9e",# Gris Baja Calidad
    "🔴 SOBREVALORADA": "#ff4b4b"        # Rojo Sobrevaloración (P05)
}

# ==========================================
# FORMATEO A LA ESPAÑOLA (PUNTOS Y COMAS)
# ==========================================
def f_num(val, dec=2, sufijo="", signo_pos=False):
    if pd.isna(val) or val is None:
        return "N/D"
    try:
        val_f = float(val)
        pref = "+" if (signo_pos and val_f > 0) else ""
        formatted = f"{val_f:,.{dec}f}"
        formatted = formatted.replace(",", "X").replace(".", ",").replace("X", ".")
        return f"{pref}{formatted}{sufijo}"
    except Exception:
        return str(val)

def interpolar_puntos(valor, umbral_max, umbral_med, pts_max, pts_med, inverso=False):
    """Interpolación lineal suave entre umbrales óptimos y medios."""
    if valor is None or pd.isna(valor):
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

def ultimo_valor_tabla(df, claves):
    """Obtiene el último valor no nulo de una fila contable."""
    if df is not None and not df.empty:
        for k in claves:
            if k in df.index:
                s = df.loc[k].dropna()
                if not s.empty:
                    return float(s.iloc[-1])
    return 0.0

def serie_valores_tabla(df, claves, n=4):
    """Extrae los últimos N valores anuales válidos (orden cronológico) para normalizar ciclos."""
    if df is not None and not df.empty:
        for k in claves:
            if k in df.index:
                s = pd.to_numeric(df.loc[k], errors='coerce').dropna()
                if not s.empty:
                    return [float(x) for x in s.iloc[-n:].values]
    return []

@st.cache_data(ttl=86400, show_spinner=False)
def obtener_fx_rate(curr_fin, curr_base):
    if not curr_fin or not curr_base or curr_fin == curr_base:
        return 1.0
    try:
        fx_pair = f"{curr_fin}{curr_base}=X"
        fx_data = yf.Ticker(fx_pair).history(period="5d")
        if not fx_data.empty:
            return float(fx_data['Close'].dropna().iloc[-1])
    except Exception:
        pass
    return 1.0

# ==========================================
# GESTIÓN DEL ARCHIVO PERSISTENTE DE WATCHLIST
# ==========================================
def cargar_watchlist():
    if os.path.exists(ARCHIVO_WATCHLIST):
        try:
            with open(ARCHIVO_WATCHLIST, "r", encoding="utf-8") as f:
                contenido = f.read().strip()
                if contenido:
                    return contenido
        except Exception:
            pass
    return "JNJ, PG, KO, PEP, CL, WMT, MCD, MKC, HSY, MDLZ, HRL, GIS, SYY, TGT, LOW, NKE, ABT, ABBV, BDX, MDT, MRK, BMY, PFE, UNH, LMAT, ACN, ADP, INTU, CSCO, FDS, SPGI, TROW, HIG, HRB, CAT, EMR, GPC, APD, DCI, BMI, UPS, CMCSA, VZ, MO, PM, CVX, XOM, O, VICI, VIS.MC, IBE.MC, ITX.MC, LOG.MC, EBRO.MC, VID.MC, CCEP.MC, MAP.MC, COL.MC, AENA.MC, CIE.MC, FER.MC, REP.MC, ENG.MC, RED.MC, ELE.MC, MC.PA, WKL.AS, AD.AS, ULVR.L, DGE.L, BATS.L, RKT.L, LGEN.L, GAW.L, AZN.L, NOV.DE, LMT, AFL, WM, BLK, V, MSFT, TXN, ALV.DE"

def guardar_watchlist(texto):
    try:
        with open(ARCHIVO_WATCHLIST, "w", encoding="utf-8") as f:
            f.write(texto.strip())
        return True
    except Exception:
        return False

# ==========================================
# MOTOR DE DESCARGA CON CACHÉ EN DISCO PERSISTENTE
# ==========================================
@st.cache_data(persist="disk", ttl=604800, show_spinner=False)
def descargar_fundamentales_persistentes_disco(t_clean):
    """
    Descarga estados contables e info pesada y los guarda en DISCO duro por 7 días.
    Evita bloqueos (rate-limit) de Yahoo Finance.
    """
    ticker = yf.Ticker(t_clean)
    info = {}
    try:
        info = ticker.info or {}
    except Exception:
        info = {}

    dividendos = pd.Series(dtype=float)
    try:
        dividendos = ticker.dividends
    except Exception:
        pass

    historial = pd.DataFrame()
    try:
        historial = ticker.history(period="20y", auto_adjust=False)
    except Exception:
        pass

    inc_stmt, bs_stmt, cf_stmt = pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
    try:
        if ticker.income_stmt is not None and not ticker.income_stmt.empty:
            inc_stmt = ticker.income_stmt.T.sort_index().T
    except Exception:
        pass
    try:
        if ticker.balance_sheet is not None and not ticker.balance_sheet.empty:
            bs_stmt = ticker.balance_sheet.T.sort_index().T
    except Exception:
        pass
    try:
        if ticker.cashflow is not None and not ticker.cashflow.empty:
            cf_stmt = ticker.cashflow.T.sort_index().T
    except Exception:
        pass

    return info, dividendos, historial, inc_stmt, bs_stmt, cf_stmt

@st.cache_data(ttl=60, show_spinner=False)
def obtener_cotizacion_viva_radar(t_clean):
    """Cotización rápida y ligera (renovada cada 60s)."""
    try:
        t = yf.Ticker(t_clean)
        fast = t.fast_info
        if fast is not None and fast.last_price is not None:
            return float(fast.last_price), getattr(fast, 'currency', None), getattr(fast, 'shares', None)
    except Exception:
        pass
    return None, None, None

# ==========================================
# MOTOR DE AUDITORÍA DE CALIDAD Y VALORACIÓN DGI
# ==========================================
def analizar_empresa_rapido(ticker_symbol, años_analisis, impuesto_pct, aplicar_merma_origen, capital_simulado):
    try:
        t_clean = ticker_symbol.strip().upper()
        info, dividendos_raw, historial_raw, inc_stmt, bs_stmt, cf_stmt = descargar_fundamentales_persistentes_disco(t_clean)

        if dividendos_raw.empty or len(historial_raw) < 200:
            return None

        precio_vivo, curr_vivo, shares_vivo = obtener_cotizacion_viva_radar(t_clean)

        def get_safe(key, default=0.0):
            val = info.get(key)
            if val is None:
                return default
            try:
                return float(val)
            except (ValueError, TypeError):
                return default

        currency_raw = curr_vivo or info.get('currency', 'USD')
        es_peniques_uk = (currency_raw == 'GBp')
        currency = 'GBP' if es_peniques_uk else currency_raw
        curr_fin = info.get('financialCurrency', currency) or currency
        if curr_fin == 'GBp':
            curr_fin = 'GBP'
        fx_rate = obtener_fx_rate(curr_fin, currency)

        sym_m = "€" if currency == "EUR" else ("£" if currency == "GBP" else "$")

        historial = historial_raw.copy()
        dividendos = dividendos_raw.copy()
        historial.index = historial.index.tz_localize(None).normalize()
        dividendos.index = dividendos.index.tz_localize(None).normalize()
        dividendos = dividendos.groupby(dividendos.index).sum()

        if precio_vivo is not None and precio_vivo > 0 and not historial.empty:
            historial.iloc[-1, historial.columns.get_loc('Close')] = precio_vivo

        if es_peniques_uk:
            for col in ['Open', 'High', 'Low', 'Close']:
                if col in historial.columns:
                    historial[col] = historial[col] / 100.0
            if dividendos.median() > (historial['Close'].median() * 0.25):
                dividendos = dividendos / 100.0

        ahora_madrid = datetime.now(ZoneInfo("Europe/Madrid"))
        año_actual = ahora_madrid.year
        hoy_ts = pd.Timestamp.now().normalize()

        fecha_corte = hoy_ts - pd.DateOffset(years=años_analisis)
        ha = historial[historial.index >= fecha_corte].copy()
        if ha.empty:
            return None

        precio_actual = float(ha['Close'].dropna().iloc[-1])

        # Clasificación sectorial inteligente
        sector_en = info.get('sector', '') or ''
        industry_en = info.get('industry', '') or ''
        nombre_empresa = info.get('shortName') or info.get('longName') or t_clean
        pais = info.get('country', 'Desconocido')
        if pais == 'Desconocido':
            if t_clean.endswith('.MC'): pais = 'Spain'
            elif t_clean.endswith('.PA'): pais = 'France'
            elif t_clean.endswith('.DE'): pais = 'Germany'
            elif t_clean.endswith('.AS'): pais = 'Netherlands'
            elif t_clean.endswith('.L'): pais = 'United Kingdom'

        es_reit_puro = 'reit' in industry_en.lower() or 'real estate' in sector_en.lower()
        es_utility_pura = 'utility' in sector_en.lower() or 'utilities' in sector_en.lower()
        es_telecom = 'telecom' in industry_en.lower() or 'communication' in sector_en.lower()
        es_financiera = 'financial' in sector_en.lower() or 'bank' in industry_en.lower() or 'insurance' in industry_en.lower()
        es_defensivo = 'consumer defensive' in sector_en.lower() or 'consumer staples' in sector_en.lower() or 'healthcare' in sector_en.lower()
        es_aristocrata_reconocida = t_clean in ARISTOCRATAS_Y_KINGS

        merma_origen_pct = MERMA_ORIGEN_PAIS.get(pais, 0.0) if aplicar_merma_origen else 0.0
        net_mult = (1.0 - (impuesto_pct / 100.0)) * (1.0 - (merma_origen_pct / 100.0))

        # ==========================================
        # MOTOR DE DIVIDENDOS BLINDADO (FILTRA EXTRAORDINARIOS Y DESFASES)
        # ==========================================
        años_div = dividendos.index.year
        conteo_por_año = años_div.value_counts()
        conteo_closed = conteo_por_año[(conteo_por_año.index < año_actual) & (conteo_por_año.index >= año_actual - 5)]
        if conteo_closed.empty:
            conteo_closed = conteo_por_año[conteo_por_año.index < año_actual]
        mediana_pagos_año = float(conteo_closed.median()) if not conteo_closed.empty else 4.0

        if mediana_pagos_año >= 10: pagos_por_año = 12
        elif mediana_pagos_año >= 3: pagos_por_año = 4
        elif mediana_pagos_año >= 1.5: pagos_por_año = 2
        else: pagos_por_año = 1

        divs_por_año = _limpiar_dividendos_regulares(dividendos, pagos_por_año, año_actual)

        ult_fecha_div = dividendos.index[-1]
        if pagos_por_año == 1:
            div_ttm = float(dividendos.iloc[-1])
        elif pagos_por_año == 2 and len(dividendos) >= 2 and (dividendos.index[-1] - dividendos.index[-2]).days >= 90:
            div_ttm = float(dividendos.iloc[-2:].sum())
        else:
            div_ttm = float(dividendos[dividendos.index > (ult_fecha_div - pd.DateOffset(days=362))].sum())
        años_cerrados = divs_por_año[divs_por_año.index < año_actual]
        ultimo_año_completo = float(años_cerrados.iloc[-1]) if not años_cerrados.empty else 0.0

        forward_dividend = get_safe('dividendRate', get_safe('trailingAnnualDividendRate', 0.0))
        if es_peniques_uk and forward_dividend > (precio_actual * 0.25):
            forward_dividend /= 100.0

        ult_cupon = float(dividendos.iloc[-1])
        candidato_fwd = ult_cupon * pagos_por_año

        if div_ttm > 0 and candidato_fwd > (div_ttm * 1.5):
            if abs(ult_cupon * 4 - div_ttm) < abs(candidato_fwd - div_ttm):
                pagos_por_año = 4
                candidato_fwd = ult_cupon * 4
            else:
                candidato_fwd = div_ttm

        if forward_dividend <= 0 or forward_dividend > (max(div_ttm, ultimo_año_completo) * 1.7):
            forward_dividend = candidato_fwd if candidato_fwd > 0 else (div_ttm if div_ttm > 0 else ultimo_año_completo)
        elif pagos_por_año <= 2 and forward_dividend < (div_ttm * 0.65):
            forward_dividend = max(div_ttm, ultimo_año_completo)

        ha['Year'] = ha.index.year
        ha['Div_Anual'] = ha['Year'].map(divs_por_año)
        ha.loc[ha['Year'] == año_actual, 'Div_Anual'] = forward_dividend
        ha['Div_Anual'] = ha['Div_Anual'].bfill().ffill()

        ha['Yield_Diario'] = (ha['Div_Anual'] / ha['Close']) * 100
        ha.replace([np.inf, -np.inf], np.nan, inplace=True)
        yields_validos = ha['Yield_Diario'].dropna()
        yields_validos = yields_validos[yields_validos > 0]

        yield_infravalorado = float(yields_validos.quantile(0.95))
        yield_acumulacion = float(yields_validos.quantile(0.90))
        yield_sobrevalorado = float(yields_validos.quantile(0.05))
        yield_medio = float(yields_validos.mean())

        precio_compra = (forward_dividend / yield_infravalorado) * 100 if yield_infravalorado > 0 else 0.0
        precio_acumulacion = (forward_dividend / yield_acumulacion) * 100 if yield_acumulacion > 0 else 0.0
        precio_justo = (forward_dividend / yield_medio) * 100 if yield_medio > 0 else 0.0
        precio_venta = (forward_dividend / yield_sobrevalorado) * 100 if yield_sobrevalorado > 0 else 0.0

        yield_actual = (forward_dividend / precio_actual) * 100 if precio_actual > 0 else 0.0
        yield_neto = yield_actual * net_mult
        div_neto_absoluto = forward_dividend * net_mult

        # ==========================================
        # EXTRACCIÓN Y NORMALIZACIÓN MULTIANUAL DE BALANCES
        # ==========================================
        shares = get_safe('sharesOutstanding', 0.0)
        if shares <= 0 and shares_vivo:
            shares = shares_vivo
        if shares <= 0:
            shares = ultimo_valor_tabla(inc_stmt, ['Diluted Average Shares', 'Basic Average Shares'])

        # BPA y PER normalizados (con respaldo Net Income / Acciones si Yahoo omite 'Diluted EPS')
        bpa_serie = serie_valores_tabla(inc_stmt, ['Diluted EPS', 'Basic EPS'], n=5)
        if not bpa_serie and inc_stmt is not None and not inc_stmt.empty:
            ni_s_tmp = serie_valores_tabla(inc_stmt, ['Net Income', 'Net Income Common Stockholders', 'Net Income Continuous Operations'], n=5)
            sh_s_tmp = serie_valores_tabla(inc_stmt, ['Diluted Average Shares', 'Basic Average Shares'], n=5)
            if ni_s_tmp and sh_s_tmp and len(ni_s_tmp) == len(sh_s_tmp):
                bpa_serie = [n_v / s_v for n_v, s_v in zip(ni_s_tmp, sh_s_tmp) if s_v and s_v > 0]
            elif ni_s_tmp and shares > 0:
                bpa_serie = [n_v / shares for n_v in ni_s_tmp]
        if es_peniques_uk and bpa_serie and max(abs(x) for x in bpa_serie) > 50:
            bpa_serie = [x / 100.0 for x in bpa_serie]
        bpa_trailing = get_safe('trailingEps', 0.0)
        if bpa_trailing == 0 and bpa_serie:
            bpa_trailing = bpa_serie[-1] * fx_rate
        bpa_mediano_3y = (float(np.median(bpa_serie[-3:])) * fx_rate) if len(bpa_serie) >= 2 else bpa_trailing

        per = get_safe('trailingPE', 0.0)
        if per <= 0 and bpa_trailing > 0 and precio_actual > 0:
            per = precio_actual / bpa_trailing
        if per <= 0:
            per = get_safe('forwardPE', 0.0)

        # Payout BPA (usando BPA actual, pero suavizado con mediana 3Y si hay un bache contable puntual)
        bpa_ref_payout = max(bpa_trailing, bpa_mediano_3y * 0.85) if (bpa_trailing > 0 and bpa_mediano_3y > 0) else (bpa_trailing if bpa_trailing > 0 else bpa_mediano_3y)
        payout_bpa = get_safe('payoutRatio', 0.0) * 100
        if (payout_bpa <= 0 or payout_bpa > 250) and bpa_ref_payout > 0:
            payout_bpa = (forward_dividend / bpa_ref_payout) * 100

        # Deuda y Caja
        total_debt = get_safe('totalDebt', 0.0) * fx_rate
        if total_debt <= 0:
            total_debt = ultimo_valor_tabla(bs_stmt, ['Total Debt', 'Long Term Debt And Capital Lease Obligation', 'Long Term Debt']) * fx_rate

        total_cash = get_safe('totalCash', 0.0) * fx_rate
        if total_cash <= 0:
            total_cash = ultimo_valor_tabla(bs_stmt, ['Cash Cash Equivalents And Short Term Investments', 'Cash And Cash Equivalents', 'Cash']) * fx_rate

        # EBITDA y EBIT (con respaldo de serie histórica)
        ebitda = get_safe('ebitda', 0.0) * fx_rate
        if ebitda <= 0:
            ebitda = ultimo_valor_tabla(inc_stmt, ['EBITDA', 'Normalized EBITDA', 'Operating Income']) * fx_rate

        ebit_serie = [x * fx_rate for x in serie_valores_tabla(inc_stmt, ['Operating Income', 'EBIT'], n=4)]
        ebit_val = get_safe('operatingIncome', 0.0) * fx_rate
        if ebit_val <= 0 and ebit_serie:
            ebit_val = ebit_serie[-1]
        if ebitda <= 0 and ebit_val > 0:
            ebitda = ebit_val * 1.18

        # Flujo de Caja Libre (FCF) y Operativo (OCF) Normalizados (TTM + Mediana 3Y)
        fcf_serie = [x * fx_rate for x in serie_valores_tabla(cf_stmt, ['Free Cash Flow'], n=4)]
        ocf_serie = [x * fx_rate for x in serie_valores_tabla(cf_stmt, ['Operating Cash Flow', 'Cash Flow From Continuing Operating Activities'], n=4)]
        capex_serie = [abs(x) * fx_rate for x in serie_valores_tabla(cf_stmt, ['Capital Expenditure', 'Capital Expenditures'], n=4)]

        if not fcf_serie and ocf_serie and len(ocf_serie) == len(capex_serie):
            fcf_serie = [o - c for o, c in zip(ocf_serie, capex_serie)]

        fcf_ttm = get_safe('freeCashflow', 0.0) * fx_rate
        if fcf_ttm == 0 and fcf_serie:
            fcf_ttm = fcf_serie[-1]

        ocf_ttm = get_safe('operatingCashflow', 0.0) * fx_rate
        if ocf_ttm == 0 and ocf_serie:
            ocf_ttm = ocf_serie[-1]

        if fcf_ttm == 0 and ocf_ttm != 0:
            capex_ult = capex_serie[-1] if capex_serie else 0.0
            fcf_ttm = ocf_ttm - capex_ult

        # Normalización anticíclica: 65% flujo actual + 35% mediana últimos 3 años
        fcf_med_3y = float(np.median(fcf_serie[-3:])) if len(fcf_serie) >= 2 else fcf_ttm
        ocf_med_3y = float(np.median(ocf_serie[-3:])) if len(ocf_serie) >= 2 else ocf_ttm

        fcf_norm = (0.65 * fcf_ttm + 0.35 * fcf_med_3y) if (fcf_ttm != 0 and fcf_med_3y != 0) else (fcf_ttm if fcf_ttm != 0 else fcf_med_3y)
        ocf_norm = (0.65 * ocf_ttm + 0.35 * ocf_med_3y) if (ocf_ttm != 0 and ocf_med_3y != 0) else (ocf_ttm if ocf_ttm != 0 else ocf_med_3y)

        flujo_caja_referencia = ocf_norm if es_reit_puro else fcf_norm

        # Fondos Propios, Activos y ROE/ROIC/CROIC
        total_equity_raw = get_safe('totalStockholderEquity', 0.0) * fx_rate
        if total_equity_raw == 0:
            total_equity_raw = ultimo_valor_tabla(bs_stmt, ['Stockholders Equity', 'Total Stockholder Equity', 'Common Stock Equity']) * fx_rate

        net_inc_serie = [x * fx_rate for x in serie_valores_tabla(inc_stmt, ['Net Income', 'Net Income Common Stockholders'], n=4)]
        net_inc_val = net_inc_serie[-1] if net_inc_serie else 0.0

        roe = get_safe('returnOnEquity', 0.0) * 100
        if roe == 0 and total_equity_raw > 0 and net_inc_val > 0:
            roe = (net_inc_val / total_equity_raw) * 100

        # Ventas y Márgenes Operativos (Nivel + Estabilidad 3A)
        rev_serie = [x * fx_rate for x in serie_valores_tabla(inc_stmt, ['Total Revenue', 'Operating Revenue'], n=4)]
        rev_tabla = rev_serie[-1] if rev_serie else (get_safe('totalRevenue', 0.0) * fx_rate)

        operating_margins = get_safe('operatingMargins', 0.0) * 100
        if operating_margins == 0 and rev_tabla > 0 and ebit_val > 0:
            operating_margins = (ebit_val / rev_tabla) * 100

        # Estabilidad de margen operativo en los últimos 3-4 años
        margen_estable_o_creciente = True
        if len(ebit_serie) >= 3 and len(rev_serie) == len(ebit_serie):
            margenes_hist = [(e / r) * 100 for e, r in zip(ebit_serie, rev_serie) if r > 0]
            if len(margenes_hist) >= 3:
                margen_estable_o_creciente = margenes_hist[-1] >= (np.mean(margenes_hist[:-1]) - 2.0)

        # Conversión de Caja (OCF / Beneficio Neto) y Margen FCF
        fcf_margin = (flujo_caja_referencia / rev_tabla) * 100 if (rev_tabla > 0 and flujo_caja_referencia > 0) else 0.0
        conversion_caja = (ocf_norm / net_inc_val) if (net_inc_val > 0 and ocf_norm > 0) else 1.0

        pb = get_safe('priceToBook', -1.0)
        current_ratio = get_safe('currentRatio', 0.0)
        if current_ratio <= 0 and not bs_stmt.empty:
            ca_v = ultimo_valor_tabla(bs_stmt, ['Current Assets', 'Total Current Assets'])
            cl_v = ultimo_valor_tabla(bs_stmt, ['Current Liabilities', 'Total Current Liabilities'])
            if cl_v > 0:
                current_ratio = ca_v / cl_v

        # Detección de "Cannibal Compounders" (empresas con patrimonio neto negativo o mínimo por recompras masivas: MCD, LOW, PM, ADP, CL...)
        es_canibal_recompras = (not es_reit_puro) and (not es_financiera) and (operating_margins >= 16.0 or fcf_margin >= 12.0) and (total_equity_raw <= 0 or pb < 0 or pb > 18.0)
        es_regulada_o_reit = es_reit_puro or es_utility_pura

        payout_lim_bpa = 85.0 if es_regulada_o_reit else 62.0
        payout_ama_bpa = 95.0 if es_regulada_o_reit else 78.0
        payout_limite_fcf = 80.0 if es_reit_puro else (75.0 if es_utility_pura else 62.0)
        payout_amarillo_fcf = 92.0 if es_regulada_o_reit else 82.0

        # Deuda Neta / EBITDA
        tiene_caja_neta = (total_cash >= total_debt) and (ebitda > 0 or total_cash > 0)
        deuda_neta = max(0.0, total_debt - total_cash)
        if es_financiera:
            deuda_ebitda = -1.0
        elif tiene_caja_neta:
            deuda_ebitda = 0.0
        elif ebitda > 0:
            deuda_ebitda = deuda_neta / ebitda
        elif total_debt > 0:
            deuda_ebitda = 999.0
        else:
            deuda_ebitda = 0.0

        # Payout FCF y P/FCF
        payout_fcf, p_fcf = -1.0, -1.0
        if flujo_caja_referencia != 0 and shares > 0 and forward_dividend > 0:
            fcf_per_share = flujo_caja_referencia / shares
            if fcf_per_share > 0:
                payout_fcf = (forward_dividend / fcf_per_share) * 100
                p_fcf = precio_actual / fcf_per_share
            elif fcf_per_share < 0:
                payout_fcf = 999.0

        # ROIC y CROIC (Cash Return on Invested Capital)
        roic, croic = None, None
        try:
            tot_assets = ultimo_valor_tabla(bs_stmt, ['Total Assets']) * fx_rate
            curr_liab = ultimo_valor_tabla(bs_stmt, ['Current Liabilities', 'Total Current Liabilities']) * fx_rate
            inv_cap_contable = (total_debt + max(0.0, total_equity_raw)) - total_cash
            inv_cap_activos = (tot_assets - curr_liab - total_cash) if tot_assets > curr_liab else 0.0
            inv_cap = max(inv_cap_contable, inv_cap_activos * 0.75) if inv_cap_contable > 0 else inv_cap_activos

            if inv_cap > 0:
                if ebit_val > 0:
                    roic = ((ebit_val * 0.78) / inv_cap) * 100
                if flujo_caja_referencia > 0:
                    croic = (flujo_caja_referencia / inv_cap) * 100
        except Exception:
            pass

        # Selección inteligente de métrica de rentabilidad según estructura de capital
        if es_financiera:
            metrica_rentabilidad = roe if roe > 0 else None
        elif es_reit_puro:
            metrica_rentabilidad = operating_margins if operating_margins > 0 else roic
        else:
            candidatos_rent = [x for x in [roic, croic] if x is not None and 0 < x < 150]
            if es_canibal_recompras and operating_margins > 0:
                candidatos_rent.append(operating_margins * 0.90)
            if not candidatos_rent and 0 < roe < 150:
                candidatos_rent.append(roe)
            metrica_rentabilidad = max(candidatos_rent) if candidatos_rent else None

        # Crecimientos a 3 Años (BPA y Ventas — solo sobre series anuales reales, sin ruido trimestral)
        crecimiento_bpa_3y = None
        if len(bpa_serie) >= 2 and bpa_serie[0] > 0 and bpa_serie[-1] > 0:
            crecimiento_bpa_3y = (((bpa_serie[-1] / bpa_serie[0]) ** (1 / (len(bpa_serie) - 1))) - 1) * 100

        revenue_cagr_3y = None
        if len(rev_serie) >= 4 and rev_serie[0] > 0 and rev_serie[-1] > 0:
            revenue_cagr_3y = (((rev_serie[-1] / rev_serie[0]) ** (1 / (len(rev_serie) - 1))) - 1) * 100
        elif len(rev_serie) >= 3 and rev_serie[0] > 0 and rev_serie[-1] > 0:
            revenue_cagr_3y = (((rev_serie[-1] / rev_serie[0]) ** (1 / 2)) - 1) * 100
        if revenue_cagr_3y is None and info.get('revenueGrowth') is not None:
            revenue_cagr_3y = float(info.get('revenueGrowth')) * 100

        # Cobertura de Intereses
        cobertura_intereses = None
        if tiene_caja_neta:
            cobertura_intereses = 30.0
        elif not inc_stmt.empty:
            try:
                claves_op = ['EBITDA', 'Normalized EBITDA', 'Operating Income'] if es_reit_puro else ['Operating Income', 'EBIT']
                ebit_cov = ultimo_valor_tabla(inc_stmt, claves_op)
                int_exp = abs(ultimo_valor_tabla(inc_stmt, ['Interest Expense', 'Interest Expense Non Operating']))
                if ebit_cov > 0 and int_exp > 0:
                    cobertura_intereses = ebit_cov / int_exp
            except Exception:
                pass
        if cobertura_intereses is None and ebit_val > 0 and total_debt > 0:
            cobertura_intereses = ebit_val / (total_debt * 0.045)

        # ==========================================
        # HISTORIAL DE DIVIDENDOS, RACHA Y DGR 5A
        # ==========================================
        dividendos_barras = divs_por_año.copy()
        if año_actual in dividendos_barras.index:
            dividendos_barras[año_actual] = max(dividendos_barras[año_actual], forward_dividend)
        else:
            dividendos_barras.loc[año_actual] = forward_dividend

        años_pagando = int(año_actual - dividendos_barras.index[0]) if not dividendos_barras.empty else 0
        if es_aristocrata_reconocida:
            años_pagando = max(años_pagando, 25)

        dgr_5y, dgr_periodo, dgr_1y = None, None, None
        if len(dividendos_barras) >= 2 and dividendos_barras.iloc[-2] > 0:
            dgr_1y = ((dividendos_barras.iloc[-1] / dividendos_barras.iloc[-2]) - 1) * 100
        if len(dividendos_barras) >= 6 and dividendos_barras.iloc[-6] > 0:
            dgr_5y = ((dividendos_barras.iloc[-1] / dividendos_barras.iloc[-6]) ** (1 / 5) - 1) * 100
        if len(dividendos_barras) >= (años_analisis + 1) and dividendos_barras.iloc[-(años_analisis + 1)] > 0:
            dgr_periodo = ((dividendos_barras.iloc[-1] / dividendos_barras.iloc[-(años_analisis + 1)]) ** (1 / años_analisis) - 1) * 100

        fatiga_dividendo = bool(dgr_1y is not None and dgr_5y is not None and dgr_5y > 2.5 and (dgr_1y / dgr_5y) < 0.40)

        # Detector de racha sin recortes (con tolerancia a desfase de fecha ex-dividendo en pagos semestrales europeos)
        racha_sin_recortes = 0
        tolerancia_racha = 0.94 if pagos_por_año <= 2 else 0.975
        if len(dividendos_barras) > 1:
            for i in range(1, len(dividendos_barras)):
                actual_d = dividendos_barras.iloc[-i]
                prev_d = dividendos_barras.iloc[-(i + 1)]
                if actual_d >= prev_d * tolerancia_racha:
                    racha_sin_recortes += 1
                elif i + 2 <= len(dividendos_barras) and actual_d >= dividendos_barras.iloc[-(i + 2)] * 0.98:
                    # Si el año anterior tuvo un dividendo extraordinario puntual pero la tendencia base sigue intacta
                    racha_sin_recortes += 1
                else:
                    break
        if es_aristocrata_reconocida and (dgr_1y is None or dgr_1y >= -1.0):
            racha_sin_recortes = max(racha_sin_recortes, 25)

        # Variación de acciones (Recompras netas vs Dilución)
        variacion_acciones, recompras_anualizadas = None, 0.0
        try:
            if not inc_stmt.empty:
                for key in ['Diluted Average Shares', 'Basic Average Shares']:
                    if key in inc_stmt.index:
                        sh_data = pd.to_numeric(inc_stmt.loc[key], errors='coerce').dropna()
                        sh_data = sh_data[sh_data > 0]
                        if len(sh_data) >= 2:
                            sy = sh_data.groupby(pd.to_datetime(sh_data.index).year).last().sort_index()
                            acc_ini, acc_fin = float(sy.iloc[0]), float(sy.iloc[-1])
                            n_anios_sh = max(1, int(sy.index[-1] - sy.index[0]))
                            if acc_ini > 0 and (acc_fin / acc_ini) > 0.10:
                                variacion_acciones = ((acc_fin / acc_ini) - 1) * 100
                                recompras_anualizadas = -(((acc_fin / acc_ini) ** (1 / n_anios_sh)) - 1) * 100
                                break
        except Exception:
            pass
        recompras_anualizadas = max(-6.0, min(8.0, recompras_anualizadas))

        # ==============================================================================
        # 1. AUDITORÍA UNIFICADA: GERALDINE WEISS (6 IQT + 6 COMPRA) + DGI MODERNO (6 FCF + 4 ENTRADA)
        # ==============================================================================
        ratings_map, _ = cargar_ratings_verificados_radar()
        ref_rat_obj = ratings_map.get(t_clean)
        rat_sint_lbl, rat_sint_sc = _rating_sintetico_radar(
            cobertura_intereses,
            deuda_ebitda if not es_financiera else None,
            es_regulada_o_reit,
            es_financiera,
            metrica_rentabilidad,
            tiene_caja_neta,
        )
        if ref_rat_obj:
            rat_lbl_final = str(ref_rat_obj.get("rating", "N/D")).strip().upper()
            rat_sc_final = _RATING_SCORE.get(rat_lbl_final, 0.0)
            rat_agencia_r = ref_rat_obj.get("agencia", "S&P")
            rat_persp_r = ref_rat_obj.get("perspectiva", "Estable")
            rat_fch_r = ref_rat_obj.get("fecha", "")
            rat_txt_col = f"🛡️ {rat_lbl_final} ({rat_agencia_r})"
            delta_r_rad, desv_txt_rad, form_dam_col = _desviacion_rating_radar(rat_lbl_final, rat_sint_lbl)
        elif rat_sint_lbl:
            rat_lbl_final = rat_sint_lbl
            rat_sc_final = rat_sint_sc
            rat_agencia_r, rat_persp_r, rat_fch_r = "Fórmula", "Estimado", ""
            rat_txt_col = f"🧮 {rat_sint_lbl} (Fórm.)"
            delta_r_rad, desv_txt_rad, form_dam_col = None, "Sin rating público", "Solo fórmula"
        else:
            rat_lbl_final, rat_sc_final, rat_txt_col = "N/D", 0.0, "N/D"
            rat_agencia_r, rat_persp_r, rat_fch_r = "N/D", "N/D", ""
            delta_r_rad, desv_txt_rad, form_dam_col = None, "N/D", "N/D"

        # Métricas adicionales exactas de Weiss y DGI Moderno
        subidas_12a = 0
        da_12 = dividendos_barras.tail(13)
        if len(da_12) >= 2:
            arr_12 = list(da_12.values)
            subidas_12a = sum(1 for i_d in range(1, len(arr_12)) if arr_12[i_d] > arr_12[i_d - 1] * 1.005)

        dgr_3y = None
        if len(dividendos_barras) >= 4 and float(dividendos_barras.iloc[-4]) > 0:
            n_dgr_3 = int(dividendos_barras.index[-1] - dividendos_barras.index[-4])
            if n_dgr_3 > 0:
                dgr_3y = (((float(dividendos_barras.iloc[-1]) / float(dividendos_barras.iloc[-4])) ** (1.0 / n_dgr_3)) - 1.0) * 100.0

        dgr_12y, n_dgr_12 = None, 0
        if len(dividendos_barras) >= 13 and float(dividendos_barras.iloc[-13]) > 0:
            n_dgr_12 = int(dividendos_barras.index[-1] - dividendos_barras.index[-13])
            if n_dgr_12 > 0:
                dgr_12y = (((float(dividendos_barras.iloc[-1]) / float(dividendos_barras.iloc[-13])) ** (1.0 / n_dgr_12)) - 1.0) * 100.0
        elif len(dividendos_barras) >= 6 and float(dividendos_barras.iloc[0]) > 0:
            n_dgr_12 = int(dividendos_barras.index[-1] - dividendos_barras.index[0])
            if n_dgr_12 > 0:
                dgr_12y = (((float(dividendos_barras.iloc[-1]) / float(dividendos_barras.iloc[0])) ** (1.0 / n_dgr_12)) - 1.0) * 100.0
        cumple_12a_g = bool(dgr_12y is not None and n_dgr_12 >= 10 and dgr_12y >= 10.0)
        ritmo_reciente_g = bool((dgr_5y is not None and dgr_5y >= 10.0) and (dgr_3y is None or dgr_3y >= 10.0))
        sello_g_tipo = "G" if (cumple_12a_g and ritmo_reciente_g) else ("g" if cumple_12a_g else "")
        es_sello_g = bool(sello_g_tipo in ("G", "g"))
        sello_g_badge = " 🌟G" if sello_g_tipo == "G" else (" 🔸g" if sello_g_tipo == "g" else "")

        # Payout BPA conservador (si TTM está rebajado por un extraordinario, evaluar FY)
        bpa_fy_ult = (bpa_serie[-1] * fx_rate) if bpa_serie else 0.0
        pay_bpa_fy = (forward_dividend / bpa_fy_ult * 100.0) if (bpa_fy_ult > 0 and forward_dividend > 0) else 0.0
        pay_bpa_eval = payout_bpa
        if pay_bpa_fy > 0 and (payout_bpa <= 0 or (pay_bpa_fy > payout_bpa * 1.25 and pay_bpa_fy < 250)):
            pay_bpa_eval = pay_bpa_fy

        # Deuda LP / Capitalización (o sobre Market Cap si patrimonio contable negativo por recompras)
        dlp_raw = ultimo_valor_tabla(bs_stmt, ['Long Term Debt', 'Long Term Debt And Capital Lease Obligation']) * fx_rate
        mcap_v = get_safe('marketCap', 0.0)
        if mcap_v <= 0 and shares > 0 and precio_actual > 0:
            mcap_v = shares * precio_actual
        inst_pct_raw = get_safe('heldPercentInstitutions', 0.0) * 100.0
        patrimonio_neg = (total_equity_raw <= 0)
        dlp_cap_contable = (dlp_raw / (dlp_raw + total_equity_raw) * 100.0) if (dlp_raw > 0 and (dlp_raw + total_equity_raw) > 0) else (0.0 if total_debt <= 0 else None)
        if (patrimonio_neg or (dlp_cap_contable is not None and dlp_cap_contable > 95.0)) and dlp_raw > 0 and mcap_v > 0:
            dlp_cap_eval = (dlp_raw / (dlp_raw + mcap_v)) * 100.0
        else:
            dlp_cap_eval = dlp_cap_contable

        # Tendencia real de BPA (Weiss/IQT: >=7 de 12 años = 58%)
        eps_validos = [float(x) for x in bpa_serie if x is not None and pd.notna(x)]
        eps_trans = max(0, len(eps_validos) - 1)
        eps_subidas_est = sum(1 for i_e in range(1, len(eps_validos)) if eps_validos[i_e] > eps_validos[i_e - 1] * 1.005)
        pct_sub_eps = (eps_subidas_est / eps_trans) if eps_trans > 0 else 0.0
        sin_perdidas_eps = len(eps_validos) >= 1 and all(v > 0 for v in eps_validos[-3:])
        crec_eps_iqt = (len(eps_validos) >= 2 and eps_validos[-1] > eps_validos[0] and sin_perdidas_eps and pct_sub_eps >= 0.58)

        # Métricas DGI FCF (conversión, CapEx/OCF, Deuda Neta/FCF, FCF/acc CAGR, FCF Yield, Shareholder Yield)
        conv_caja_pct = conversion_caja * 100.0 if (net_inc_val > 0 and ocf_norm > 0) else None
        capex_ocf_pct = (capex_serie[-1] / ocf_serie[-1] * 100.0) if (capex_serie and ocf_serie and ocf_serie[-1] > 0) else None
        deuda_neta_fcf = (0.0 if tiene_caja_neta else ((deuda_neta / flujo_caja_referencia) if flujo_caja_referencia > 0 else (99.0 if deuda_neta > 0 else None)))
        fcf_sin_neg = all(v > 0 for v in (ocf_serie[-3:] if es_reit_puro else fcf_serie[-3:])) if (ocf_serie if es_reit_puro else fcf_serie) else (flujo_caja_referencia > 0)
        fcf_yield_hoy = (100.0 / p_fcf) if (p_fcf is not None and p_fcf > 0) else None
        cob_div_fcf = (100.0 / payout_fcf) if (0 < payout_fcf < 500) else None
        sh_yield_hoy = yield_actual + recompras_anualizadas

        flujo_hist_eval = ocf_serie if es_reit_puro else fcf_serie
        cagr_fcf_ps = None
        if len(flujo_hist_eval) >= 2 and flujo_hist_eval[0] > 0 and flujo_hist_eval[-1] > 0:
            n_f_yr = max(1, len(flujo_hist_eval) - 1)
            cagr_fcf_tot = (((flujo_hist_eval[-1] / flujo_hist_eval[0]) ** (1.0 / n_f_yr)) - 1.0) * 100.0
            cagr_fcf_ps = cagr_fcf_tot + recompras_anualizadas

        # Límites sectoriales unificados con 3_Grafico_Weiss_TV.py
        lim_pw_v = 75.0 if es_regulada_o_reit else 50.0
        lim_pw_a = 88.0 if es_regulada_o_reit else 70.0
        lim_dlp_v = 65.0 if es_regulada_o_reit else 50.0
        lim_cr_w = 1.0 if es_regulada_o_reit else 2.0
        lim_pfcf_v = 75.0 if es_regulada_o_reit else 60.0
        lim_pfcf_a = 90.0 if es_regulada_o_reit else 75.0
        lim_mult_fcf_v = 16.0 if es_reit_puro else 20.0
        lim_mult_fcf_a = 22.0 if es_reit_puro else 25.0
        lim_dn_fcf_v = 6.0 if es_regulada_o_reit else 4.0
        lim_dn_fcf_a = 8.5 if es_regulada_o_reit else 6.0
        lim_deuda_optima = 6.0 if es_reit_puro else (4.5 if es_utility_pura else 2.5)
        lim_deuda_aceptable = 8.0 if es_reit_puro else (6.0 if es_utility_pura else 3.8)
        lim_cap_v = 60.0 if es_regulada_o_reit else 35.0
        lim_cob_d_v = 1.3 if es_regulada_o_reit else 1.5
        payout_lim_bpa, payout_ama_bpa = lim_pw_v, lim_pw_a
        payout_limite_fcf, payout_amarillo_fcf = lim_pfcf_v, lim_pfcf_a

        # --- REGLA DE CHOWDER REAL (ESTÁNDAR DGI) ---
        es_sector_regla_8 = bool(es_utility_pura or es_reit_puro or es_telecom)
        if es_sector_regla_8:
            chowder_target = 8.0 if yield_actual >= 3.0 else 12.0
            regla_tipo_str = "REIT/Util/Telco (≥8)" if yield_actual >= 3.0 else "REIT/Util <3% (≥12)"
        elif yield_actual >= 3.0:
            chowder_target = 12.0
            regla_tipo_str = "General ≥3% (≥12)"
        else:
            chowder_target = 15.0
            regla_tipo_str = "General <3% (≥15)"

        chowder_number = (yield_actual + dgr_5y) if dgr_5y is not None else -999.0
        cumple_chowder = bool(
            chowder_number != -999.0
            and dgr_5y is not None
            and dgr_5y > 0
            and (dgr_1y is None or dgr_1y >= -1.0)
            and chowder_number >= chowder_target
        )

        # --- BLOQUE A: 6 CRITERIOS PRINCIPALES WEISS (IQT) ---
        wi1_ic, wi1_pt = _eval_check(años_pagando >= 25 and racha_sin_recortes >= 12 and (dgr_1y is None or dgr_1y >= -1.0), años_pagando >= 12 and racha_sin_recortes >= 5)
        wi2_ic, wi2_pt = _eval_check(subidas_12a >= 5 and (dgr_1y is None or dgr_1y >= -1.0), subidas_12a >= 3)
        wi3_ic, wi3_pt = _eval_check(rat_sc_final >= 7.0, rat_sc_final >= 5.0)
        wi4_ic, wi4_pt = _eval_check((shares >= 5e6) or (shares <= 0 and mcap_v >= 5e9), (shares >= 1e6) or mcap_v >= 1e9)
        wi5_ic, wi5_pt = _eval_check(mcap_v >= 5e9 and (inst_pct_raw >= 30.0 or inst_pct_raw == 0.0), mcap_v >= 1e9 and (inst_pct_raw >= 15.0 or inst_pct_raw == 0.0))
        wi6_ic, wi6_pt = _eval_check(crec_eps_iqt, sin_perdidas_eps and len(eps_validos) >= 2 and (eps_subidas_est >= 1 or eps_validos[-1] >= eps_validos[0] * 0.92))
        score_weiss_iqt = round(wi1_pt + wi2_pt + wi3_pt + wi4_pt + wi5_pt + wi6_pt, 1)

        # --- BLOQUE B: 6 FILTROS SECUNDARIOS WEISS (DIVIDENDS DON'T LIE) ---
        ws1_ic, ws1_pt = _eval_check(precio_actual <= precio_acumulacion, precio_acumulacion < precio_actual < precio_venta)
        ws2_ic, ws2_pt = _eval_check(0 < per <= 20.0, 20.0 < per <= 25.0)
        ws3_ic, ws3_pt = _eval_check(0 < pb <= 2.0, patrimonio_neg or (2.0 < pb <= 4.0))
        ws4_ic, ws4_pt = _eval_check(0 < pay_bpa_eval <= lim_pw_v and (dgr_1y is None or dgr_1y >= -1.0), 0 < pay_bpa_eval <= lim_pw_a)
        if es_financiera:
            ws5_ic, ws5_pt = _eval_check((metrica_rentabilidad or 0) >= 12.0, (metrica_rentabilidad or 0) >= 8.0)
        else:
            dlp_ok_w = (dlp_cap_eval is not None and dlp_cap_eval <= lim_dlp_v) and (deuda_ebitda < 0 or deuda_ebitda <= lim_deuda_aceptable)
            dlp_warn_w = (dlp_cap_eval is not None and dlp_cap_eval <= lim_dlp_v + 15.0) or (0 <= deuda_ebitda <= lim_deuda_aceptable)
            cr_ok_w = (current_ratio >= lim_cr_w)
            cr_warn_w = (current_ratio >= (0.85 if es_regulada_o_reit else 1.0))
            ws5_ic, ws5_pt = _eval_check(dlp_ok_w and cr_ok_w, dlp_ok_w or (dlp_warn_w and (cr_ok_w or cr_warn_w)))
        dgr_eval_ws6 = dgr_12y if dgr_12y is not None else dgr_5y
        ws6_ic, ws6_pt = _eval_check(
            (sello_g_tipo == "G") or (not cumple_12a_g and dgr_eval_ws6 is not None and dgr_eval_ws6 >= 10.0),
            (sello_g_tipo == "g") or (dgr_eval_ws6 is not None and dgr_eval_ws6 >= 5.0),
        )
        score_weiss_sec = round(ws1_pt + ws2_pt + ws3_pt + ws4_pt + ws5_pt + ws6_pt, 1)

        # --- BLOQUE C: 6 CRITERIOS CALIDAD DE CAJA (DGI MODERNO) ---
        dg1_ic, dg1_pt = _eval_check(racha_sin_recortes >= 10 and (dgr_5y is None or dgr_5y >= 5.0) and (dgr_1y is None or dgr_1y >= -1.0), racha_sin_recortes >= 5 and (dgr_5y is None or dgr_5y > 0.0) and (dgr_1y is None or dgr_1y >= -1.0))
        if es_financiera:
            dg2_ic, dg2_pt = _eval_check(0 < pay_bpa_eval <= 50.0, 0 < pay_bpa_eval <= 70.0)
            dg3_ic, dg3_pt = _eval_check(bpa_trailing > 0 and (conv_caja_pct is None or conv_caja_pct >= 85.0), bpa_trailing > 0)
            dg4_ic, dg4_pt = _eval_check((metrica_rentabilidad or 0) >= 12.0, (metrica_rentabilidad or 0) >= 8.0)
            dg5_ic, dg5_pt = _eval_check((metrica_rentabilidad or 0) >= 12.0 and rat_sc_final >= 7.0, (metrica_rentabilidad or 0) >= 8.0 and rat_sc_final >= 5.0)
        else:
            dg2_ic, dg2_pt = _eval_check(fcf_sin_neg and (0 < payout_fcf <= lim_pfcf_v) and (cob_div_fcf is None or cob_div_fcf >= lim_cob_d_v), (0 < payout_fcf <= lim_pfcf_a) and (cob_div_fcf is None or cob_div_fcf >= 1.1))
            dg3_ic, dg3_pt = _eval_check(conv_caja_pct is not None and conv_caja_pct >= 95.0, conv_caja_pct is not None and conv_caja_pct >= 80.0)
            roic_ok_d = (metrica_rentabilidad is None) or (metrica_rentabilidad >= 12.0)
            roic_warn_d = (metrica_rentabilidad is None) or (metrica_rentabilidad >= 8.0)
            marg_ok_d = (fcf_margin >= 10.0)
            marg_warn_d = (fcf_margin >= 6.0)
            cap_ok_d = (capex_ocf_pct is None) or (capex_ocf_pct <= lim_cap_v + 10.0)
            dg4_ic, dg4_pt = _eval_check(roic_ok_d and marg_ok_d and cap_ok_d, (roic_warn_d and marg_warn_d) or (marg_ok_d and cap_ok_d))
            dn_fcf_ok_d = (deuda_neta_fcf is not None and deuda_neta_fcf <= lim_dn_fcf_v)
            dn_fcf_warn_d = (deuda_neta_fcf is not None and deuda_neta_fcf <= lim_dn_fcf_a)
            dn_eb_ok_d = (0 <= deuda_ebitda <= lim_deuda_optima)
            dn_eb_warn_d = (0 <= deuda_ebitda <= lim_deuda_aceptable)
            cob_ok_d = (cobertura_intereses is None) or (cobertura_intereses >= (2.5 if es_reit_puro else 5.0))
            dg5_ic, dg5_pt = _eval_check(dn_fcf_ok_d and dn_eb_ok_d and cob_ok_d, (dn_fcf_warn_d and dn_eb_warn_d) or (dn_eb_ok_d and cob_ok_d))
        if es_reit_puro:
            dg6_ic, dg6_pt = _eval_check(cagr_fcf_ps is not None and cagr_fcf_ps >= 3.0, cagr_fcf_ps is not None and cagr_fcf_ps >= 0.0)
        else:
            dg6_ic, dg6_pt = _eval_check(
                (cagr_fcf_ps is not None and cagr_fcf_ps >= 5.0 and recompras_anualizadas >= -0.5) or ((cagr_fcf_ps or 0) >= 2.0 and recompras_anualizadas >= 0.5),
                cagr_fcf_ps is not None and cagr_fcf_ps >= 0.0 and recompras_anualizadas >= -1.5,
            )
        score_dgi_fcf = round(dg1_pt + dg2_pt + dg3_pt + dg4_pt + dg5_pt + dg6_pt, 1)

        # --- BLOQUE D: 4 FILTROS ENTRADA HOY (DGI MODERNO) ---
        if es_financiera and p_fcf <= 0:
            vd1_ic, vd1_pt = _eval_check(0 < per <= 15.0, 15.0 < per <= 20.0)
        else:
            vd1_ic, vd1_pt = _eval_check(0 < p_fcf <= lim_mult_fcf_v, lim_mult_fcf_v < p_fcf <= lim_mult_fcf_a)
        vd2_ic, vd2_pt = _eval_check(fcf_yield_hoy is not None and fcf_yield_hoy >= max(5.0, yield_actual * 1.3), fcf_yield_hoy is not None and fcf_yield_hoy > yield_actual and fcf_yield_hoy >= 3.5)
        vd3_ic, vd3_pt = _eval_check(cumple_chowder, chowder_number != -999.0 and chowder_number >= (chowder_target - 2.0) and (dgr_5y or 0) > 0)
        vd4_ic, vd4_pt = _eval_check(sh_yield_hoy >= 4.5 and (es_reit_puro or recompras_anualizadas >= -0.5), sh_yield_hoy >= 2.5)
        score_dgi_val = round(vd1_pt + vd2_pt + vd3_pt + vd4_pt, 1)

        # --- DETECTOR FORENSE ANTI-TRAMPAS DE VALOR ---
        alertas_graves = []
        alertas_leves = []
        if dgr_1y is not None and dgr_1y < -3.0 and racha_sin_recortes == 0:
            alertas_graves.append(f"Recorte div. ({f_num(dgr_1y, 1, '%')})")
        if not es_reit_puro and not es_financiera:
            if payout_fcf >= 100.0:
                alertas_graves.append(f"FCF no cubre div. ({'Déficit' if payout_fcf >= 500 else f_num(payout_fcf, 0, '%')})")
            elif payout_fcf > lim_pfcf_a:
                alertas_leves.append(f"Payout FCF alto ({f_num(payout_fcf, 0, '%')})")
            if conv_caja_pct is not None and conv_caja_pct < 75.0:
                alertas_leves.append(f"Baja conv. caja ({f_num(conv_caja_pct, 0, '%')})")
        if rat_sc_final > 0 and rat_sc_final < 5.0:
            alertas_graves.append(f"Rating especulativo ({rat_lbl_final})")
        if not es_financiera:
            if deuda_ebitda > (lim_deuda_aceptable * 1.25) and (cobertura_intereses is not None and cobertura_intereses < 2.8):
                alertas_graves.append(f"Estrés deuda ({f_num(deuda_ebitda, 1, 'x')} / Cob. {f_num(cobertura_intereses, 1, 'x')})")
            elif deuda_neta_fcf is not None and deuda_neta_fcf > (lim_dn_fcf_a + 1.5):
                alertas_leves.append(f"Deuda/FCF alta ({f_num(deuda_neta_fcf, 1, 'A')})")
        if (revenue_cagr_3y is not None and revenue_cagr_3y < -2.0) and (crecimiento_bpa_3y is not None and crecimiento_bpa_3y < -4.0):
            alertas_graves.append("Caída ventas y BPA 3A")
        elif crecimiento_bpa_3y is not None and crecimiento_bpa_3y < -5.0:
            alertas_leves.append(f"BPA 3A negativo ({f_num(crecimiento_bpa_3y, 1, '%')})")
        if fatiga_dividendo:
            alertas_leves.append("Fatiga dividendo")
        if (not es_reit_puro) and variacion_acciones is not None and variacion_acciones > 4.0:
            alertas_leves.append(f"Dilución ({f_num(variacion_acciones, 1, '%', True)})")

        n_graves = len(alertas_graves)
        n_leves = len(alertas_leves)
        todas_alertas = alertas_graves + alertas_leves
        if n_graves >= 2 or (n_graves >= 1 and n_leves >= 2):
            riesgo_trampa_lbl, riesgo_trampa_niv = f"🚨 Alto ({len(todas_alertas)})", 2
        elif n_graves == 1 or n_leves >= 2:
            riesgo_trampa_lbl, riesgo_trampa_niv = f"🟡 Vigilar ({len(todas_alertas)})", 1
        elif n_leves == 1:
            riesgo_trampa_lbl, riesgo_trampa_niv = "🟢 Bajo (1)", 0
        else:
            riesgo_trampa_lbl, riesgo_trampa_niv = "✅ Limpia", 0
        alertas_txt = " · ".join(todas_alertas) if todas_alertas else "Sin alertas"

        # Calidad Global unificada (0 a 10,0): 45% Weiss IQT + 55% DGI FCF - penalización por banderas rojas graves
        penalizacion = round(min(2.5, n_graves * 0.85 + (0.25 if n_leves >= 3 else 0.0)), 2)
        score_calidad = max(1.0, min(10.0, round(((score_weiss_iqt / 6.0) * 4.5 + (score_dgi_fcf / 6.0) * 5.5) - penalizacion, 1)))
        desglose_calidad_str = (
            f"Weiss IQT: {f_num(score_weiss_iqt, 1)}/6 | Weiss Compra: {f_num(score_weiss_sec, 1)}/6 | "
            f"DGI FCF: {f_num(score_dgi_fcf, 1)}/6 | Entrada DGI: {f_num(score_dgi_val, 1)}/4"
            + (f" | Alertas: {alertas_txt}" if todas_alertas else "")
        )

        # ==============================================================================
        # 3. SCORE DE VALORACIÓN UNIFICADO (0 A 10,0 PUNTOS: WEISS COMPRA + ENTRADA DGI)
        # ==============================================================================
        score_val = min(10.0, round((score_weiss_sec / 6.0) * 5.0 + (score_dgi_val / 4.0) * 5.0, 1))
        score_total = round(score_calidad + score_val, 1)
        mult_optimo, mult_aceptable = lim_mult_fcf_v, lim_mult_fcf_a

        # ==============================================================================
        # 4. VEREDICTO Y ESTADO DE LA LISTA (UNIFICADO CON WEISS + DGI + ANTI-TRAMPAS)
        # ==============================================================================
        deterioro_grave = (
            (n_graves >= 2)
            or (score_calidad < 5.0)
            or (score_dgi_fcf < 2.5 and not es_financiera)
            or (not es_reit_puro and not es_financiera and payout_fcf >= 100.0)
            or (dgr_1y is not None and dgr_1y < -3.0 and racha_sin_recortes == 0)
            or (rat_sc_final > 0 and rat_sc_final < 5.0)
        )

        if es_aristocrata_reconocida and score_calidad >= 6.0 and n_graves == 0 and (dgr_1y is None or dgr_1y >= 0.0):
            deterioro_grave = False

        es_trampa_valor = (precio_actual <= precio_acumulacion) and deterioro_grave

        es_calidad_elite_p95 = (
            precio_actual <= precio_compra
            and score_weiss_iqt >= 4.0
            and score_dgi_fcf >= 4.0
            and riesgo_trampa_niv == 0
            and (es_financiera or es_reit_puro or payout_fcf <= 85.0)
        )

        if es_trampa_valor:
            estado = "⚠️ TRAMPA VALOR"
            orden_estado = 6
        elif es_calidad_elite_p95 and cumple_chowder:
            estado = "👑 COMPRA FUERTE"
            orden_estado = 1
        elif es_calidad_elite_p95:
            estado = "⭐ COMPRA CALIDAD (P95)"
            orden_estado = 2
        elif precio_actual <= precio_compra and score_calidad >= 6.0 and n_graves == 0:
            estado = "🟢 COMPRA (P95)"
            orden_estado = 3
        elif precio_actual <= precio_acumulacion and score_calidad >= 6.0 and n_graves == 0:
            estado = "🔵 ACUMULAR (P90)"
            orden_estado = 4
        elif precio_actual >= precio_venta:
            estado = "🔴 SOBREVALORADA"
            orden_estado = 8
        elif deterioro_grave or score_calidad < 5.2:
            estado = "⚪ RIESGO / BAJA CALIDAD"
            orden_estado = 7
        else:
            estado = "🟡 MANTENER"
            orden_estado = 5

        # ==============================================================================
        # 5. PROYECCIÓN BOGLE-WEISS 5A Y SIMULACIÓN DE RENTA
        # ==============================================================================
        horizonte_bogle = 5
        candidatos_crec = [x for x in [dgr_5y, dgr_periodo, crecimiento_bpa_3y] if x is not None]
        crec_bogle = float(np.median(candidatos_crec)) if candidatos_crec else 3.0
        crec_bogle = max(-5.0, min(14.0, crec_bogle))

        if precio_actual > 0 and precio_justo > 0:
            reversion_weiss_anual = (((precio_justo / precio_actual) ** (1 / horizonte_bogle)) - 1) * 100
        else:
            reversion_weiss_anual = 0.0
        reversion_weiss_anual_acotada = max(-15.0, min(20.0, reversion_weiss_anual))

        retorno_bogle_neto = yield_neto + crec_bogle + reversion_weiss_anual_acotada

        acc_compradas = (capital_simulado / precio_actual) if precio_actual > 0 else 0.0
        renta_neta_orden_anual = acc_compradas * forward_dividend * net_mult
        divs_netos_5a = sum([renta_neta_orden_anual * ((1 + max(0.0, crec_bogle) / 100.0) ** a) for a in range(1, 6)])
        precio_est_5a = precio_justo * ((1 + (crec_bogle / 100.0)) ** 5)
        valor_total_5a_weiss = (acc_compradas * precio_est_5a) + divs_netos_5a

        dist_real_suelo = ((precio_actual - precio_compra) / precio_compra) * 100 if precio_compra > 0 else 999.0
        pct_infra_vs_media = ((precio_compra - precio_justo) / precio_justo) * 100 if precio_justo > 0 else 0.0
        pct_acum_vs_media = ((precio_acumulacion - precio_justo) / precio_justo) * 100 if precio_justo > 0 else 0.0
        pct_sobre_vs_media = ((precio_venta - precio_justo) / precio_justo) * 100 if precio_justo > 0 else 0.0

        ciclo_weiss_lbl, ciclo_weiss_cod, ciclo_weiss_col, ciclo_weiss_det = calcular_ciclo_weiss_radar(
            historial['Close'], precio_actual, precio_compra, precio_acumulacion, precio_venta
        )

        col_renta_nombre = f"Renta {int(capital_simulado)} (/Año)"

        chowder_ic = "✅ " if cumple_chowder else ("⚠️ " if (chowder_number != -999.0 and chowder_number >= (chowder_target - 2.0) and (dgr_5y or 0) > 0) else "❌ ")

        return {
            "Ticker": t_clean,
            "Estado": estado,
            "Calidad Crediticia": rat_txt_col,
            "Fórm. Damodaran": form_dam_col,
            "Weiss IQT": f"{f_num(score_weiss_iqt, 1)}/6{sello_g_badge}",
            "Weiss Compra": f"{f_num(score_weiss_sec, 1)}/6",
            "DGI FCF": f"{f_num(score_dgi_fcf, 1)}/6",
            "Entrada DGI": f"{f_num(score_dgi_val, 1)}/4",
            "Riesgo Trampa": riesgo_trampa_lbl,
            "Alertas Forenses": alertas_txt,
            "Chowder": f"{chowder_ic}{f_num(chowder_number, 1)} (Obj: {f_num(chowder_target, 0)})" if chowder_number != -999.0 else "N/D",
            "Bogle-Weiss 5A": f"{f_num(retorno_bogle_neto, 1, '%', signo_pos=True)}/año (➔ {f_num(valor_total_5a_weiss, 0, sym_m)})",
            "Ciclo Weiss": ciclo_weiss_lbl,
            col_renta_nombre: f"{f_num(renta_neta_orden_anual, 2, sym_m)}/año ({f_num(acc_compradas, 1)} tít.)",
            "Cotización Actual": f"{f_num(precio_actual, 2, sym_m)} ({f_num(dist_real_suelo, 1, '%', signo_pos=True)})",
            "Suelo P95": f"{f_num(precio_compra, 2, sym_m)} ({f_num(pct_infra_vs_media, 1, '%', signo_pos=True)})" if precio_compra > 0 else "N/D",
            "Zona Acum. P90": f"{f_num(precio_acumulacion, 2, sym_m)} ({f_num(pct_acum_vs_media, 1, '%', signo_pos=True)})" if precio_acumulacion > 0 else "N/D",
            "Precio Justo": f_num(precio_justo, 2, sym_m),
            "Techo P05": f"{f_num(precio_venta, 2, sym_m)} ({f_num(pct_sobre_vs_media, 1, '%', signo_pos=True)})" if precio_venta > 0 else "N/D",
            "Div. Neto": f_num(div_neto_absoluto, 2, sym_m),
            "Yield Bruto": f_num(yield_actual, 2, "%"),
            "Yield Neto": f_num(yield_neto, 2, "%"),
            "Shareholder Yld": f_num(sh_yield_hoy, 2, "%"),
            "PER": f_num(per, 1, "x") if per > 0 else "N/D",
            "P/FCF": ("N/A (REIT)" if (es_reit_puro and p_fcf > 0) else (f_num(p_fcf, 1, "x") if p_fcf > 0 else "N/D")),
            "P/B": ("Patr. neg." if patrimonio_neg else (f_num(pb, 2, "x") if pb > 0 else "N/D")),
            "Payout BPA": ("N/A (REIT)" if es_reit_puro else (f_num(pay_bpa_eval, 1, "%") if pay_bpa_eval > 0 else "N/D")),
            "Payout FCF": (f"{f_num(payout_fcf, 1, '%')} (FFO)" if (es_reit_puro and 0 < payout_fcf < 500) else (f_num(payout_fcf, 1, "%") if 0 < payout_fcf < 500 else ("Déficit" if payout_fcf >= 500 else "N/D"))),
            "Conv. Caja": f_num(conv_caja_pct, 0, "%") if conv_caja_pct is not None else "N/D",
            "Deuda Neta/FCF": ("N/A (Banca)" if es_financiera else ("Caja Neta" if tiene_caja_neta else (f_num(deuda_neta_fcf, 1, "A") if (deuda_neta_fcf is not None and deuda_neta_fcf < 90) else "N/D"))),
            "Deuda/EBITDA": ("N/A (Banca)" if es_financiera else ("Caja Neta" if tiene_caja_neta else (f_num(deuda_ebitda, 2, "x") if 0 <= deuda_ebitda < 900 else "N/D"))),
            "Liq. CP": ("N/A" if es_financiera else (f_num(current_ratio, 2, "x") if current_ratio > 0 else "N/D")),
            "ROIC/ROE": f_num(metrica_rentabilidad, 1, "%") if metrica_rentabilidad is not None else "N/D",
            "Margen FCF": f_num(fcf_margin, 1, "%") if fcf_margin > 0 else "N/D",
            "Ventas 3A": f_num(revenue_cagr_3y, 1, "%", signo_pos=True) if revenue_cagr_3y is not None else "N/D",
            "Acciones": f_num(variacion_acciones, 1, "%", signo_pos=True) if variacion_acciones is not None else "N/D",
            "Crec. BPA 3Y": f_num(crecimiento_bpa_3y, 1, "%", signo_pos=True) if crecimiento_bpa_3y is not None else "N/D",
            "DGR 5A": f_num(dgr_5y, 2, "%") if dgr_5y is not None else "N/D",
            "DGR 12A": f_num(dgr_12y, 1, "%", signo_pos=True) if dgr_12y is not None else "N/D",
            "Años Pag.": f"{años_pagando}A (R: {racha_sin_recortes}A)",

            # Metadatos internos para ordenación, filtros, estilos y desglose completo
            "_nombre": nombre_empresa,
            "_es_sector_8": es_sector_regla_8,
            "_regla_tipo": regla_tipo_str,
            "_orden_estado": orden_estado,
            "_score_total": score_total,
            "_score_calidad": score_calidad,
            "_score_val": score_val,
            "_score_weiss_iqt": score_weiss_iqt,
            "_score_weiss_sec": score_weiss_sec,
            "_score_dgi_fcf": score_dgi_fcf,
            "_score_dgi_val": score_dgi_val,
            "_es_sello_g": es_sello_g,
            "_sello_g_tipo": sello_g_tipo,
            "_ciclo_cod": ciclo_weiss_cod,
            "_ciclo_col": ciclo_weiss_col,
            "_ciclo_det": ciclo_weiss_det,
            "_rat_sc": rat_sc_final,
            "_rat_lbl": rat_lbl_final,
            "_rat_sint_lbl": rat_sint_lbl or "N/D",
            "_rat_sint_sc": rat_sint_sc,
            "_rat_persp": rat_persp_r,
            "_rat_fch": rat_fch_r,
            "_rat_desv": desv_txt_rad,
            "_rat_delta": delta_r_rad if delta_r_rad is not None else 0,
            "_cob_int": cobertura_intereses if cobertura_intereses is not None else -999,
            "_riesgo_niv": riesgo_trampa_niv,
            "_n_graves": n_graves,
            "_n_alertas": len(todas_alertas),
            "_alertas_txt": alertas_txt,
            "_penaliz": penalizacion,
            "_wi_checks": (wi1_ic, wi2_ic, wi3_ic, wi4_ic, wi5_ic, wi6_ic),
            "_ws_checks": (ws1_ic, ws2_ic, ws3_ic, ws4_ic, ws5_ic, ws6_ic),
            "_dg_checks": (dg1_ic, dg2_ic, dg3_ic, dg4_ic, dg5_ic, dg6_ic),
            "_vd_checks": (vd1_ic, vd2_ic, vd3_ic, vd4_ic),
            "_Dist_Suelo": dist_real_suelo,
            "_bogle": retorno_bogle_neto,
            "_y_act": yield_actual, "_y_inf": yield_infravalorado, "_y_med": yield_medio,
            "_sh_yld": sh_yield_hoy,
            "_per": per, "_p_fcf": p_fcf, "_pb": pb, "_patr_neg": patrimonio_neg,
            "_mult_opt": mult_optimo, "_mult_acep": mult_aceptable,
            "_pay_bpa": pay_bpa_eval, "_l_bpa": payout_lim_bpa, "_a_bpa": payout_ama_bpa,
            "_pay_fcf": payout_fcf, "_l_fcf": payout_limite_fcf, "_a_fcf": payout_amarillo_fcf,
            "_conv_caja": conv_caja_pct if conv_caja_pct is not None else -999,
            "_dn_fcf": deuda_neta_fcf if deuda_neta_fcf is not None else -999,
            "_lim_dn_fcf_v": lim_dn_fcf_v, "_lim_dn_fcf_a": lim_dn_fcf_a,
            "_deuda_ebitda": deuda_ebitda, "_lim_deuda_opt": lim_deuda_optima, "_lim_deuda_acep": lim_deuda_aceptable,
            "_cr": current_ratio, "_lim_cr_w": lim_cr_w,
            "_roic": metrica_rentabilidad if metrica_rentabilidad is not None else -999,
            "_marg_fcf": fcf_margin,
            "_rev3": revenue_cagr_3y if revenue_cagr_3y is not None else -999,
            "_acc": variacion_acciones if variacion_acciones is not None else 999,
            "_dgr": dgr_5y if dgr_5y is not None else -999,
            "_dgr12": dgr_12y if dgr_12y is not None else -999,
            "_dgr_per": dgr_periodo if dgr_periodo is not None else -999,
            "_cbpa3": crecimiento_bpa_3y if crecimiento_bpa_3y is not None else -999,
            "_chowder": chowder_number,
            "_chowder_target": chowder_target,
            "_cumple_chowder": cumple_chowder,
            "_col_renta": col_renta_nombre
        }
    except Exception:
        return None


# ==============================================================================
# GENERADORES DE GRÁFICOS INTERACTIVOS CHOWDER (BARRAS INTUITIVAS + MAPA)
# ==============================================================================
def construir_grafico_barras_chowder(df_source, modo_sector="todos"):
    """
    Gráfico horizontal apilado ultra-intuitivo:
    Cada barra = Rentabilidad hoy (Yield %) + Crecimiento Dividendo 5A (DGR %) = Número Chowder.
    Una marca vertical blanca indica la meta exacta de cada empresa (8, 12 o 15 pts)
    para ver en 1 segundo si supera el objetivo, por cuánto y de dónde viene su retorno.
    """
    df_plot = df_source[(df_source["_dgr"] != -999) & (df_source["_chowder"] != -999)].copy()
    if modo_sector == "reit_util":
        df_plot = df_plot[df_plot["_es_sector_8"] == True].copy()
    elif modo_sector == "general":
        df_plot = df_plot[df_plot["_es_sector_8"] == False].copy()

    if df_plot.empty:
        return None

    df_plot["_margen_ch"] = df_plot["_chowder"] - df_plot["_chowder_target"]
    # Ordenar de mejor margen Chowder arriba a peor abajo (en barras horizontales, último elemento sale arriba)
    df_plot = df_plot.sort_values(by=["_cumple_chowder", "_margen_ch", "_score_calidad"], ascending=[True, True, True])

    y_keys = []
    y_ticktexts = []
    yields_v = []
    dgr_pos_v = []
    dgr_neg_v = []
    targets_v = []
    hover_list = []
    anotaciones = []

    max_x = 16.0
    for tk, row in df_plot.iterrows():
        est = str(row["Estado"])
        icono = est.split(" ")[0] if " " in est else "●"
        col_est = MAPA_COLORES_ESTADO.get(est, "#f3f4f6")
        y_key = str(tk)
        y_keys.append(y_key)
        y_ticktexts.append(f"{icono} <span style='color:{col_est};'><b>{tk}</b></span>")

        y_val = max(0.0, float(row["_y_act"]))
        dgr_val = float(row["_dgr"])
        ch_val = float(row["_chowder"])
        tgt_val = float(row["_chowder_target"])
        margen = ch_val - tgt_val
        cumple = bool(row["_cumple_chowder"])

        yields_v.append(y_val)
        dgr_pos_v.append(max(0.0, dgr_val))
        dgr_neg_v.append(min(0.0, dgr_val))
        targets_v.append(tgt_val)

        bar_end = max(y_val + max(0.0, dgr_val), tgt_val)
        if bar_end > max_x:
            max_x = bar_end

        if cumple:
            col_txt = "#21c354"
            badge_ok = "✅"
        elif margen >= -1.5:
            col_txt = "#faca2b"
            badge_ok = "🟡"
        else:
            col_txt = "#ff4b4b"
            badge_ok = "❌"

        txt_der = (
            f"<b>{f_num(ch_val, 1)}</b> {badge_ok} "
            f"({f_num(margen, 1, '', True)} vs {f_num(tgt_val, 0)}) · IQT {f_num(row['_score_weiss_iqt'], 1)} · FCF {f_num(row['_score_dgi_fcf'], 1)}"
        )
        anotaciones.append(
            dict(
                x=max(y_val + max(0.0, dgr_val), tgt_val) + 0.45,
                y=y_key,
                text=txt_der,
                showarrow=False,
                xanchor="left",
                yanchor="middle",
                font=dict(color=col_txt, size=11.5, family="Arial, sans-serif"),
            )
        )

        veredicto_txt = (
            f"✅ CUMPLE ({f_num(ch_val, 1)} ≥ {f_num(tgt_val, 0)})"
            if cumple
            else f"❌ NO CUMPLE ({f_num(ch_val, 1)} vs meta {f_num(tgt_val, 0)})"
        )
        hover_list.append(
            f"<b>{tk} — {row['_nombre']}</b><br>"
            f"Estado Weiss: <b>{est}</b> | Weiss IQT: <b>{row['Weiss IQT']}</b> | DGI FCF: <b>{row['DGI FCF']}</b><br>"
            f"──────────────────────────<br>"
            f"🔵 Rentabilidad hoy (Yield): <b>{f_num(y_val, 2, '%')}</b><br>"
            f"🟡 Crecimiento Div. 5A (DGR): <b>{f_num(dgr_val, 2, '%', True)}</b><br>"
            f"📊 Número Chowder: <b>{f_num(ch_val, 1)} pts</b> (Meta: ≥ {f_num(tgt_val, 0)} · {row['_regla_tipo']})<br>"
            f"Veredicto: <b>{veredicto_txt}</b><br>"
            f"──────────────────────────<br>"
            f"Cotización: {row['Cotización Actual']} | Suelo P95: {row['Suelo P95']}"
        )

    fig = go.Figure()

    # Segmento 1: Yield actual
    fig.add_trace(
        go.Bar(
            y=y_keys,
            x=yields_v,
            name="Rentabilidad hoy (Yield %)",
            orientation="h",
            marker=dict(color="#00b4d8", line=dict(width=0)),
            text=[f"{f_num(v, 1, '%')}" if v >= 2.2 else "" for v in yields_v],
            textposition="inside",
            insidetextanchor="middle",
            textfont=dict(color="#08121c", size=11, family="Arial, sans-serif"),
            hovertext=hover_list,
            hoverinfo="text",
        )
    )

    # Segmento 2: DGR 5A positivo
    fig.add_trace(
        go.Bar(
            y=y_keys,
            x=dgr_pos_v,
            name="Crecimiento Dividendo 5A (DGR %)",
            orientation="h",
            marker=dict(color="#faca2b", line=dict(width=0)),
            text=[f"+{f_num(v, 1, '%')}" if v >= 2.5 else "" for v in dgr_pos_v],
            textposition="inside",
            insidetextanchor="middle",
            textfont=dict(color="#111827", size=11, family="Arial, sans-serif"),
            hovertext=hover_list,
            hoverinfo="text",
        )
    )

    # Segmento opcional: DGR negativo (si alguna empresa recortó dividendo)
    if any(v < 0 for v in dgr_neg_v):
        fig.add_trace(
            go.Bar(
                y=y_keys,
                x=dgr_neg_v,
                name="Recorte Dividendo 5A (%)",
                orientation="h",
                marker=dict(color="#ff4b4b", line=dict(width=0)),
                hovertext=hover_list,
                hoverinfo="text",
            )
        )

    # Marca vertical de la meta exacta (8, 12 o 15) en cada fila
    fig.add_trace(
        go.Scatter(
            y=y_keys,
            x=targets_v,
            mode="markers",
            name="Meta Chowder exigida (8 / 12 / 15)",
            marker=dict(
                symbol="line-ns",
                size=22,
                color="#ffffff",
                line=dict(color="#ffffff", width=3.2),
            ),
            hovertemplate="<b>Meta exigida:</b> ≥ %{x:.0f} pts<extra></extra>",
        )
    )

    altura = max(300, len(df_plot) * 40 + 95)
    x_min = min(0.0, min(dgr_neg_v) - 1.5) if dgr_neg_v else 0.0
    x_max_final = max_x * 1.48 + 3.0

    fig.update_layout(
        barmode="relative",
        paper_bgcolor="#0b1520",
        plot_bgcolor="#101f30",
        height=altura,
        margin=dict(l=16, r=20, t=54, b=42),
        annotations=anotaciones,
        xaxis=dict(
            title=dict(text="<b>Puntos Chowder = Yield hoy (%) + Crecimiento 5A (%)</b>", font=dict(color="#e5e7eb", size=12)),
            range=[x_min, x_max_final],
            dtick=3,
            gridcolor="rgba(255, 255, 255, 0.08)",
            zerolinecolor="rgba(255, 255, 255, 0.28)",
            tickfont=dict(color="#b0c4de", size=11),
        ),
        yaxis=dict(
            showgrid=False,
            tickmode="array",
            tickvals=y_keys,
            ticktext=y_ticktexts,
            tickfont=dict(color="#f3f4f6", size=12),
        ),
        bargap=0.30,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0.0,
            font=dict(color="#e0e6ed", size=11),
            bgcolor="rgba(11, 21, 32, 0.0)",
        ),
        hoverlabel=dict(
            bgcolor="#0e1b29",
            font_size=12,
            font_family="sans-serif",
            bordercolor="#00d4ff",
        ),
    )
    return fig


def construir_grafico_zona_chowder(df_source, mostrar_etiquetas="Cumplen Chowder y Compras", modo_sector="general"):
    """
    Construye el mapa interactivo de la Regla de Chowder con etiquetas tipo cápsula
    con motor anticolisión 2D (evita solapamientos), formas distintas por prioridad
    y guía clara del escalón Yield 3%.
    """
    df_plot = df_source[df_source["_dgr"] != -999].copy()
    if modo_sector == "reit_util":
        df_plot = df_plot[df_plot["_es_sector_8"] == True].copy()
        umbral_alto = 8.0
        umbral_bajo_3 = 12.0
        titulo_zona = "<b>Zona Aprobada (REIT / Util / Telco)</b><br><span style='font-size:11px; color:#cbd5e1;'>≥ 8 pts (Yield ≥ 3%) · ≥ 12 pts (Yield &lt; 3%)</span>"
        color_linea = "#00d4ff"
        color_relleno = "rgba(0, 212, 255, 0.10)"
        color_dash = "rgba(0, 212, 255, 0.35)"
    else:
        df_plot = df_plot[df_plot["_es_sector_8"] == False].copy()
        umbral_alto = 12.0
        umbral_bajo_3 = 15.0
        titulo_zona = "<b>Zona Aprobada (General)</b><br><span style='font-size:11px; color:#cbd5e1;'>≥ 12 pts (Yield ≥ 3%) · ≥ 15 pts (Yield &lt; 3%)</span>"
        color_linea = "#21c354"
        color_relleno = "rgba(33, 195, 84, 0.10)"
        color_dash = "rgba(33, 195, 84, 0.35)"

    if df_plot.empty:
        return None

    # Encuadre dinámico con respiro lateral y vertical para etiquetas
    max_x_data = float(df_plot["_dgr"].max())
    min_x_data = float(df_plot["_dgr"].min())
    max_y_data = float(df_plot["_y_act"].max())

    x_min_view = max(-3.0, min(0.0, min_x_data - 1.8))
    x_max_view = max(umbral_bajo_3 + 2.0, min(26.0, max_x_data + 3.0))
    y_max_view = max(7.5, min(14.0, max_y_data + 1.8))
    y_min_view = -0.25

    x_far_right = max(x_max_view + 10.0, max_x_data + 6.0)
    y_far_top = max(y_max_view + 5.0, max_y_data + 3.0)
    x_top_intersect = umbral_alto - y_far_top
    x_codo_sup = umbral_alto - 3.0
    x_codo_inf = umbral_bajo_3 - 3.0
    x_suelo_0 = umbral_bajo_3

    poly_x = [x_top_intersect, x_codo_sup, x_codo_inf, x_suelo_0, x_far_right, x_far_right, x_top_intersect]
    poly_y = [y_far_top, 3.0, 3.0, 0.0, 0.0, y_far_top, y_far_top]

    fig = go.Figure()

    # Relleno suave zona aprobada
    fig.add_trace(go.Scatter(
        x=poly_x, y=poly_y, fill="toself", fillcolor=color_relleno,
        line=dict(color="rgba(0,0,0,0)"), hoverinfo="skip", showlegend=False
    ))
    # Guía horizontal discreta en Yield = 3% (escalón de la Regla de Chowder)
    fig.add_trace(go.Scatter(
        x=[x_min_view, x_max_view], y=[3.0, 3.0],
        mode="lines", line=dict(color="rgba(148, 163, 184, 0.22)", width=1.1, dash="dot"),
        hoverinfo="skip", showlegend=False
    ))
    # Frontera principal Chowder
    fig.add_trace(go.Scatter(
        x=[x_top_intersect, x_codo_sup, x_codo_inf, x_suelo_0], y=[y_far_top, 3.0, 3.0, 0.0],
        mode="lines", line=dict(color=color_linea, width=2.8), hoverinfo="skip", showlegend=False
    ))
    # Proyección discontinua del tramo superior
    fig.add_trace(go.Scatter(
        x=[x_codo_sup, umbral_alto], y=[3.0, 0.0],
        mode="lines", line=dict(color=color_dash, width=1.4, dash="dash"), hoverinfo="skip", showlegend=False
    ))

    # Formas y tamaños distintos por jerarquía para distinguir en 1 segundo cada estado
    orden_estados_leyenda = [
        ("👑 COMPRA FUERTE", "👑 Compra Fuerte", "star", 18, "#ffffff", 1.5),
        ("⭐ COMPRA CALIDAD (P95)", "⭐ Compra Calidad", "diamond", 14, "#0d1522", 1.5),
        ("🟢 COMPRA (P95)", "🟢 Compra P95", "circle", 13, "#0d1522", 1.5),
        ("🔵 ACUMULAR (P90)", "🔵 Acumular P90", "circle", 12, "#0d1522", 1.5),
        ("🟡 MANTENER", "🟡 Mantener", "circle", 10, "#0d1522", 1.2),
        ("⚠️ TRAMPA VALOR", "⚠️ Trampa Valor", "triangle-up", 13, "#0d1522", 1.4),
        ("⚪ RIESGO / BAJA CALIDAD", "⚪ Baja Calidad", "square", 10, "#0d1522", 1.2),
        ("🔴 SOBREVALORADA", "🔴 Sobrevalorada", "circle", 10, "#0d1522", 1.2),
    ]

    etiquetas_pendientes = []
    todos_puntos_px = []
    plot_w_px, plot_h_px = 1120.0, 445.0
    x_span = max(1.0, x_max_view - x_min_view)
    y_span = max(1.0, y_max_view - y_min_view)

    def _to_px(xv, yv):
        px = ((xv - x_min_view) / x_span) * plot_w_px
        py = ((y_max_view - yv) / y_span) * plot_h_px
        return px, py

    for est_clave, est_etiqueta_corta, sym_mkr, sz_mkr, border_mkr, bw_mkr in orden_estados_leyenda:
        sub = df_plot[df_plot["Estado"] == est_clave].copy()
        if sub.empty:
            continue

        color_punto = MAPA_COLORES_ESTADO.get(est_clave, "#ffffff")
        hover_texts = []

        for idx_t, row in sub.iterrows():
            xv = float(row["_dgr"])
            yv = float(row["_y_act"])
            cumple = bool(row["_cumple_chowder"])
            es_compra_o_acum = ("COMPRA" in est_clave or "ACUMULAR" in est_clave)

            px_d, py_d = _to_px(xv, yv)
            todos_puntos_px.append((px_d, py_d))

            mostrar_esta = (
                (mostrar_etiquetas == "Todas las empresas visibles")
                or (mostrar_etiquetas == "Cumplen Chowder y Compras" and (cumple or es_compra_o_acum))
                or (mostrar_etiquetas == "Solo las que cumplen Chowder" and cumple)
                or (mostrar_etiquetas == "Solo en Compra / Acumulación" and es_compra_o_acum)
            )
            if mostrar_esta and (x_min_view <= xv <= x_max_view) and (y_min_view <= yv <= y_max_view):
                ch_str = f_num(row["_chowder"], 1)
                raw_txt = f"{idx_t} {ch_str}"
                etiquetas_pendientes.append({
                    "tk": str(idx_t),
                    "x": xv,
                    "y": yv,
                    "px": px_d,
                    "py": py_d,
                    "lx": px_d,
                    "ly": py_d - 26.0,
                    "w": max(66.0, len(raw_txt) * 6.9 + 18.0),
                    "h": 22.0,
                    "color": color_punto,
                    "html": f"<b style='color:{color_punto};'>{idx_t}</b> <span style='color:#d1d5db;'>{ch_str}</span>",
                    "prio": int(row["_orden_estado"]),
                })

            veredicto_chowder_txt = (
                f"✅ CUMPLE ({f_num(row['_chowder'], 1)} ≥ {f_num(row['_chowder_target'], 0)})"
                if cumple else
                f"❌ NO CUMPLE ({f_num(row['_chowder'], 1)} vs Obj. {f_num(row['_chowder_target'], 0)})"
            )
            hover_texts.append(
                f"<b>{idx_t} — {row['_nombre']}</b><br>"
                f"Estado Lista: <b>{est_clave}</b> | Riesgo: <b>{row['Riesgo Trampa']}</b><br>"
                f"Weiss IQT: <b>{row['Weiss IQT']}</b> | DGI FCF: <b>{row['DGI FCF']}</b> | Rating: <b>{row['Calidad Crediticia']}</b><br>"
                f"──────────────────────────<br>"
                f"Rentabilidad (Yield): <b>{f_num(yv, 2, '%')}</b><br>"
                f"Crecimiento Div. 5A: <b>{f_num(xv, 2, '%')}</b><br>"
                f"Número Chowder: <b>{f_num(row['_chowder'], 1)} pts</b> ({row['_regla_tipo']})<br>"
                f"Regla Chowder: <b>{veredicto_chowder_txt}</b><br>"
                f"──────────────────────────<br>"
                f"Cotización: {row['Cotización Actual']} | Suelo P95: {row['Suelo P95']}"
            )

        fig.add_trace(go.Scatter(
            x=sub["_dgr"].values,
            y=sub["_y_act"].values,
            mode="markers",
            name=est_etiqueta_corta,
            marker=dict(
                symbol=sym_mkr,
                color=color_punto,
                size=sz_mkr,
                line=dict(color=border_mkr, width=bw_mkr),
                opacity=0.96,
            ),
            hovertext=hover_texts,
            hoverinfo="text",
        ))

    # Motor anticolisión 2D para las etiquetas cápsula (sin solapamientos ni líneas cruzadas)
    if etiquetas_pendientes:
        # Si hay vecinos muy próximos, el punto más alto (menor py) siempre sale hacia arriba y el más bajo hacia abajo
        for i, it in enumerate(etiquetas_pendientes):
            vecinos = [
                o for j, o in enumerate(etiquetas_pendientes)
                if j != i and abs(o["px"] - it["px"]) < 95.0 and abs(o["py"] - it["py"]) < 65.0
            ]
            if vecinos:
                hay_arriba = any(o["py"] < it["py"] - 2.0 for o in vecinos)
                hay_abajo = any(o["py"] > it["py"] + 2.0 for o in vecinos)
                if hay_arriba and not hay_abajo:
                    it["dir_y"] = 1.0   # abajo (+ay)
                elif hay_abajo and not hay_arriba:
                    it["dir_y"] = -1.0  # arriba (-ay)
                else:
                    # En empate horizontal, alternar izquierda/derecha y arriba/abajo por orden X
                    it["dir_y"] = -1.0 if (i % 2 == 0) else 1.0
            else:
                it["dir_y"] = -1.0
            it["ly"] = it["py"] + it["dir_y"] * 28.0

        for _ in range(55):
            # 1) Repulsión entre cápsulas
            for i in range(len(etiquetas_pendientes)):
                a = etiquetas_pendientes[i]
                for j in range(i + 1, len(etiquetas_pendientes)):
                    b = etiquetas_pendientes[j]
                    dx = b["lx"] - a["lx"]
                    dy = b["ly"] - a["ly"]
                    min_x = (a["w"] + b["w"]) * 0.5 + 8.0
                    min_y = (a["h"] + b["h"]) * 0.5 + 6.0
                    if abs(dx) < min_x and abs(dy) < min_y:
                        ov_x = min_x - abs(dx)
                        ov_y = min_y - abs(dy)
                        if ov_y <= ov_x * 0.85:
                            sgn_y = 1.0 if (dy > 0 or (dy == 0 and b["py"] >= a["py"])) else -1.0
                            shift = ov_y * 0.52 + 1.0
                            a["ly"] -= sgn_y * shift
                            b["ly"] += sgn_y * shift
                        else:
                            sgn_x = 1.0 if (dx > 0 or (dx == 0 and b["px"] >= a["px"])) else -1.0
                            shift = ov_x * 0.52 + 1.0
                            a["lx"] -= sgn_x * shift
                            b["lx"] += sgn_x * shift

            # 2) Evitar tapar cualquier punto del gráfico + muelle suave hacia su lado natural (dir_y)
            for a in etiquetas_pendientes:
                for pxd, pyd in todos_puntos_px:
                    dx = a["lx"] - pxd
                    dy = a["ly"] - pyd
                    if abs(dx) < (a["w"] * 0.5 + 10.0) and abs(dy) < (a["h"] * 0.5 + 10.0):
                        a["ly"] += a["dir_y"] * 6.5

                a["lx"] += (a["px"] - a["lx"]) * 0.05
                tgt_y = a["py"] + a["dir_y"] * 28.0
                a["ly"] += (tgt_y - a["ly"]) * 0.06

                a["lx"] = max(a["w"] * 0.5 + 8.0, min(plot_w_px - a["w"] * 0.5 - 8.0, a["lx"]))
                a["ly"] = max(18.0, min(plot_h_px - 18.0, a["ly"]))
                if a["lx"] > plot_w_px - 260.0 and a["ly"] < 72.0:
                    a["ly"] = 76.0

    anotaciones_map = [
        dict(
            x=0.985, y=0.97, xref="paper", yref="paper", text=titulo_zona,
            showarrow=False, xanchor="right", yanchor="top", align="right",
            bgcolor="rgba(11, 21, 32, 0.90)", bordercolor=color_linea, borderwidth=1.2, borderpad=7,
            font=dict(color=color_linea, size=12),
        ),
        dict(
            x=0.012, y=3.0, xref="paper", yref="y",
            text="Yield 3% (cambio meta)",
            showarrow=False, xanchor="left", yanchor="bottom",
            font=dict(color="rgba(148, 163, 184, 0.70)", size=10),
        ),
    ]

    for a in etiquetas_pendientes:
        ax_px = float(np.clip(a["lx"] - a["px"], -120.0, 120.0))
        ay_px = float(np.clip(a["ly"] - a["py"], -95.0, 95.0))
        anotaciones_map.append(
            dict(
                x=a["x"],
                y=a["y"],
                xref="x",
                yref="y",
                text=a["html"],
                showarrow=True,
                arrowhead=0,
                arrowwidth=1.05,
                arrowcolor=a["color"],
                ax=ax_px,
                ay=ay_px,
                axref="pixel",
                ayref="pixel",
                bgcolor="rgba(11, 21, 32, 0.88)",
                bordercolor=a["color"],
                borderwidth=1,
                borderpad=3,
                font=dict(size=10.5, family="Arial, sans-serif"),
            )
        )

    fig.update_layout(
        paper_bgcolor="#0b1520",
        plot_bgcolor="#0e1928",
        height=560,
        margin=dict(l=52, r=20, t=58, b=54),
        annotations=anotaciones_map,
        xaxis=dict(
            title=dict(text="<b>Crecimiento anual del dividendo 5A (%)</b>", font=dict(color="#f1f5f9", size=13)),
            range=[x_min_view, x_max_view],
            dtick=3,
            ticksuffix="%",
            gridcolor="rgba(255, 255, 255, 0.06)",
            zerolinecolor="rgba(255, 255, 255, 0.20)",
            tickfont=dict(color="#b0c4de", size=11.5),
        ),
        yaxis=dict(
            title=dict(text="<b>Rentabilidad por dividendo (%)</b>", font=dict(color="#f1f5f9", size=13)),
            range=[y_min_view, y_max_view],
            dtick=1,
            ticksuffix="%",
            gridcolor="rgba(255, 255, 255, 0.06)",
            zerolinecolor="rgba(255, 255, 255, 0.20)",
            tickfont=dict(color="#b0c4de", size=11.5),
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0.0,
            font=dict(color="#e5e7eb", size=11.5),
            bgcolor="rgba(11, 21, 32, 0.0)",
            itemsizing="constant",
        ),
        hoverlabel=dict(
            bgcolor="#0e1b29",
            font_size=12,
            font_family="sans-serif",
            bordercolor=color_linea,
        ),
    )
    return fig


# ==========================================
# INTERFAZ PRINCIPAL DE LA PÁGINA (RADAR)
# ==========================================
st.title("📡 Radar Watchlist DGI — Geraldine Weiss + Zona Chowder")

st.session_state.setdefault("años_activo", 12)
st.session_state.setdefault("impuesto_activo", 19.0)
st.session_state.setdefault("capital_activo", 500.0)
st.session_state.setdefault("merma_activa", True)

with st.expander("📁 Lista Persistente (`watchlist.txt`)", expanded=False):
    lista_almacenada = cargar_watchlist()
    tickers_masivos = st.text_area(
        "Edita o consulta los tickers guardados (separados por comas o saltos de línea):",
        value=lista_almacenada,
        height=90
    )
    col_btn_guardar, col_btn_limpiar = st.columns([1, 2])
    with col_btn_guardar:
        if st.button("💾 Guardar Lista"):
            if guardar_watchlist(tickers_masivos):
                st.success("¡Lista guardada correctamente en `watchlist.txt`!")
            else:
                st.error("Error al escribir el archivo.")
    with col_btn_limpiar:
        if st.button("🧹 Limpiar Caché de Disco (Forzar descarga fresca)"):
            descargar_fundamentales_persistentes_disco.clear()
            obtener_cotizacion_viva_radar.clear()
            st.session_state.pop("resultados_radar_cache", None)
            st.success("¡Caché de disco borrada! El próximo escaneo descargará datos frescos.")

lista_años = [5, 10, 12, 15, 20]
idx_años = lista_años.index(st.session_state.años_activo) if st.session_state.años_activo in lista_años else 2

col_m1, col_m2, col_m3 = st.columns(3)
with col_m1:
    años_masivos = st.selectbox("Periodo para canal histórico:", lista_años, index=idx_años, key="años_mas")
with col_m2:
    impuesto_masivo = st.number_input("Retención IRPF (%)", value=float(st.session_state.impuesto_activo), step=1.0, key="imp_mas")
with col_m3:
    capital_masivo = st.number_input("Capital Simulado Orden (€/$):", value=float(st.session_state.capital_activo), step=50.0, key="cap_mas")

aplicar_merma_masivo = st.checkbox(
    "Aplicar merma fiscal en origen no recuperable (>15% Suiza, Alemania, Francia, Dinamarca, Irlanda)",
    value=st.session_state.merma_activa,
    key="merma_mas"
)

st.session_state.años_activo = años_masivos
st.session_state.impuesto_activo = impuesto_masivo
st.session_state.capital_activo = capital_masivo
st.session_state.merma_activa = aplicar_merma_masivo

if st.button("🚀 Escanear Watchlist", use_container_width=True):
    raw_tickers = tickers_masivos.replace("\n", ",").split(",")
    lista_tickers = [t.strip().upper() for t in raw_tickers if t.strip()]

    if len(lista_tickers) > 0:
        barra_progreso = st.progress(0)
        texto_estado = st.empty()
        resultados = []

        for idx, ticker in enumerate(lista_tickers):
            texto_estado.text(f"Auditando calidad y valoración de {ticker} ({idx+1}/{len(lista_tickers)})...")
            datos = analizar_empresa_rapido(ticker, años_masivos, impuesto_masivo, aplicar_merma_masivo, capital_masivo)
            if datos:
                resultados.append(datos)

            time.sleep(0.20)
            barra_progreso.progress((idx + 1) / len(lista_tickers))

        texto_estado.text(f"¡Escaneo completado con éxito! ({len(resultados)}/{len(lista_tickers)} empresas procesadas)")
        st.session_state["resultados_radar_cache"] = resultados
        try:
            _cache_est = {
                "fecha": datetime.now(ZoneInfo("Europe/Madrid")).strftime("%Y-%m-%d %H:%M"),
                "estados": {
                    r["Ticker"]: {
                        "estado": r["Estado"],
                        "orden": int(r["_orden_estado"]),
                        "riesgo_niv": int(r["_riesgo_niv"]),
                        "riesgo_trampa": r.get("Riesgo Trampa", ""),
                        "alertas": r.get("Alertas Forenses", ""),
                        "weiss_iqt": float(r["_score_weiss_iqt"]),
                        "weiss_compra": float(r["_score_weiss_sec"]),
                        "dgi_fcf": float(r["_score_dgi_fcf"]),
                        "entrada_dgi": float(r["_score_dgi_val"]),
                        "sello_g": str(r.get("_sello_g_tipo", "")),
                    }
                    for r in resultados
                },
            }
            with open("radar_estados_cache.json", "w", encoding="utf-8") as _fc:
                json.dump(_cache_est, _fc, ensure_ascii=False, indent=2)
        except Exception:
            pass

if "resultados_radar_cache" in st.session_state and st.session_state["resultados_radar_cache"]:
    resultados = st.session_state["resultados_radar_cache"]
    df_res = pd.DataFrame(resultados)
    col_renta_actual = df_res["_col_renta"].iloc[0]

    # Ordenación prioritaria:
    # 1º Estado (Compra Fuerte -> Compra P95 -> Acumular P90 -> Mantener...)
    # 2º Mayor Calidad Forense (_score_calidad)
    # 3º Mayor Score Total (_score_total)
    # 4º Mayor cercanía/descuento respecto al Suelo P95 (_Dist_Suelo)
    df_res = df_res.sort_values(
        by=["_orden_estado", "_cumple_chowder", "_score_calidad", "_score_total", "_Dist_Suelo"],
        ascending=[True, False, False, False, True]
    )

    df_res = df_res.set_index("Ticker")

    # ==========================================
    # MÉTRICAS RESUMEN RÁPIDAS DEL RADAR
    # ==========================================
    total_emp = len(df_res)
    n_compra_p95 = int(df_res["Estado"].isin(["👑 COMPRA FUERTE", "⭐ COMPRA CALIDAD (P95)", "🟢 COMPRA (P95)"]).sum())
    n_acum_p90 = int((df_res["Estado"] == "🔵 ACUMULAR (P90)").sum())
    n_weiss_bc = int((df_res["_score_weiss_iqt"] >= 4.5).sum())
    n_dgi_top = int((df_res["_score_dgi_fcf"] >= 4.5).sum())
    n_riesgo_trampa = int((df_res["_riesgo_niv"] >= 1).sum())

    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric("Empresas Auditadas", f"{total_emp}")
    k2.metric("🟢 Compra (P95)", f"{n_compra_p95}")
    k3.metric("🔵 Acumular (P90)", f"{n_acum_p90}")
    k4.metric("💎 Blue-Chip Weiss", f"{n_weiss_bc}")
    k5.metric("💧 Calidad FCF ≥4,5", f"{n_dgi_top}")
    k6.metric("🚨 Alertas Trampa", f"{n_riesgo_trampa}")

    # ==========================================
    # SECCIÓN 1: GRÁFICOS INTERACTIVOS CHOWDER (BARRAS INTUITIVAS + MAPA)
    # ==========================================
    st.markdown(
        "### 📊 Regla de Chowder = <span style='color:#00b4d8;'>Rentabilidad hoy (Yield)</span> + <span style='color:#faca2b;'>Crecimiento Dividendo 5A (DGR)</span>",
        unsafe_allow_html=True
    )
    col_f1, col_f2 = st.columns([2.0, 1.3])
    with col_f1:
        estados_disponibles = list(MAPA_COLORES_ESTADO.keys())
        estados_compra_inicial = ["👑 COMPRA FUERTE", "⭐ COMPRA CALIDAD (P95)", "🟢 COMPRA (P95)", "🔵 ACUMULAR (P90)"]
        filtro_estados_graf = st.multiselect(
            "Filtrar estados en el gráfico (por defecto solo zona de Compra / Acumulación):",
            options=estados_disponibles,
            default=estados_compra_inicial
        )
    with col_f2:
        vista_chowder = st.radio(
            "Estilo de visualización:",
            options=["📊 Ranking de Barras (Intuitivo)", "🗺️ Mapa Dispersión (Yield vs DGR)"],
            index=0,
            horizontal=True
        )

    df_graf_filtrado = df_res[df_res["Estado"].isin(filtro_estados_graf)] if filtro_estados_graf else df_res
    n_tot_vis = int((df_graf_filtrado["_dgr"] != -999).sum())
    n_gen_vis = int(((df_graf_filtrado["_es_sector_8"] == False) & (df_graf_filtrado["_dgr"] != -999)).sum())
    n_reit_vis = int(((df_graf_filtrado["_es_sector_8"] == True) & (df_graf_filtrado["_dgr"] != -999)).sum())

    if "Barras" in vista_chowder:
        tab_all, tab_graf_gen, tab_graf_reit = st.tabs([
            f"🌐 Todas Juntas ({n_tot_vis})",
            f"🏢 Generales — Meta 12 / 15 ({n_gen_vis})",
            f"🏘️⚡ REITs, Utilities y Telecom — Meta 8 / 12 ({n_reit_vis})"
        ])
        with tab_all:
            fig_b_all = construir_grafico_barras_chowder(df_graf_filtrado, modo_sector="todos")
            if fig_b_all is not None:
                st.plotly_chart(fig_b_all, use_container_width=True, key="radar_bar_all")
            else:
                st.info("No hay empresas con historial de 5 años en los estados seleccionados.")
        with tab_graf_gen:
            fig_b_gen = construir_grafico_barras_chowder(df_graf_filtrado, modo_sector="general")
            if fig_b_gen is not None:
                st.plotly_chart(fig_b_gen, use_container_width=True, key="radar_bar_gen")
            else:
                st.info("No hay empresas generales en los estados seleccionados.")
        with tab_graf_reit:
            fig_b_reit = construir_grafico_barras_chowder(df_graf_filtrado, modo_sector="reit_util")
            if fig_b_reit is not None:
                st.plotly_chart(fig_b_reit, use_container_width=True, key="radar_bar_reit")
            else:
                st.info("No hay REITs, Utilities ni Telecoms en los estados seleccionados.")

        st.caption(
            "💡 **Cómo leerlo en 1 segundo:** Cada barra suma **Yield actual (azul)** + **DGR 5A (dorado)**. "
            "La **línea vertical blanca** marca el objetivo exacto de esa empresa (`8`, `12` o `15`): si la barra la rebasa, cumple Chowder (`✅`)."
        )
    else:
        modo_etiquetas = st.selectbox(
            "Mostrar nombres (Tickers) en el mapa:",
            options=[
                "Todas las empresas visibles",
                "Cumplen Chowder y Compras",
                "Solo las que cumplen Chowder",
                "Solo en Compra / Acumulación",
                "Ninguna (ver al pasar ratón)"
            ],
            index=0
        )
        tab_graf_gen, tab_graf_reit = st.tabs([
            f"🏢 Empresas Generales — Regla 12 / 15 pts ({n_gen_vis})",
            f"🏘️⚡ REITs, Utilities y Telecom — Regla 8 / 12 pts ({n_reit_vis})"
        ])
        with tab_graf_gen:
            fig_chowder_gen = construir_grafico_zona_chowder(df_graf_filtrado, mostrar_etiquetas=modo_etiquetas, modo_sector="general")
            if fig_chowder_gen is not None:
                st.plotly_chart(fig_chowder_gen, use_container_width=True, key="radar_map_gen")
            else:
                st.info("No hay empresas generales en los estados seleccionados actualmente.")
        with tab_graf_reit:
            fig_chowder_reit = construir_grafico_zona_chowder(df_graf_filtrado, mostrar_etiquetas=modo_etiquetas, modo_sector="reit_util")
            if fig_chowder_reit is not None:
                st.plotly_chart(fig_chowder_reit, use_container_width=True, key="radar_map_reit")
            else:
                st.info("No hay REITs, Utilities ni Telecoms en los estados seleccionados actualmente.")

        st.caption(
            "💡 **Cómo leer el mapa:** "
            "★ **Estrella Lima** = 👑 Compra Fuerte | ◆ **Rombo Esmeralda** = ⭐ Compra Calidad | "
            "● **Verde** = 🟢 Compra P95 | ● **Azul** = 🔵 Acumular P90 | ▲ **Naranja** = ⚠️ Trampa de Valor."
        )

    # Auditoría Unificada: Anti-Trampas + Calidad Crediticia + Geraldine Weiss (6+6) + DGI Moderno (6+4) + Chowder
    with st.expander("🔬 Auditoría Completa: Trampas de Valor · Calidad Crediticia · Weiss (6+6) · DGI FCF (6+4) · Chowder", expanded=False):
        tab_t0, tab_t_cred, tab_t1, tab_t2, tab_t3 = st.tabs([
            "🚨 Radar Anti-Trampas de Valor",
            "🛡️ Calidad Crediticia (S&P vs Damodaran)",
            "💎 Desglose Geraldine Weiss (6 IQT + 6 Compra)",
            "💧 Desglose DGI Moderno (6 FCF + 4 Entrada)",
            "📋 Regla de Chowder Real",
        ])

        with tab_t0:
            df_trampas = df_res[df_res["_n_alertas"] > 0].sort_values(
                by=["_riesgo_niv", "_n_graves", "_n_alertas", "_score_calidad"],
                ascending=[False, False, False, True],
            ).copy()
            if df_trampas.empty:
                st.success("✅ Ninguna empresa de la lista presenta alertas de trampa de valor actualmente.")
            else:
                st.caption("Empresas ordenadas de mayor a menor riesgo forense para detectar posibles trampas de valor antes de comprar por un Yield aparentemente alto.")
                df_tr_view = df_trampas[[
                    "Estado", "Riesgo Trampa", "Alertas Forenses", "Calidad Crediticia",
                    "Weiss IQT", "DGI FCF", "Payout FCF", "Conv. Caja", "Deuda Neta/FCF", "Deuda/EBITDA", "DGR 5A"
                ]]
                def _estilo_tr(row):
                    est_r = [""] * len(row)
                    for i, c in enumerate(row.index):
                        if c == "Estado":
                            est_r[i] = f"color: {MAPA_COLORES_ESTADO.get(row[c], '#fff')}; font-weight: 700;"
                        elif c == "Riesgo Trampa":
                            s = str(row[c])
                            est_r[i] = "color: #ff4b4b; font-weight: 700;" if "🚨" in s else ("color: #faca2b; font-weight: 700;" if "🟡" in s else "color: #21c354;")
                        elif c == "Alertas Forenses":
                            est_r[i] = "color: #ffb74d;"
                    return est_r
                st.dataframe(df_tr_view.style.apply(_estilo_tr, axis=1), use_container_width=True, height=380)

        with tab_t_cred:
            _, fch_rat_glob = cargar_ratings_verificados_radar()
            st.caption(f"Comparativa entre el Rating oficial verificado (S&P/Fitch · última revisión {fch_rat_glob or 'N/D'}) y el rating calculado en vivo por la fórmula Damodaran (Cobertura de Intereses + Deuda Neta/EBITDA).")
            df_cr_ord = df_res.sort_values(by=["_rat_sc", "_rat_sint_sc"], ascending=[False, False])
            filas_cred = []
            for tk, r in df_cr_ord.iterrows():
                filas_cred.append({
                    "Ticker": tk,
                    "Estado": r["Estado"],
                    "Calidad Crediticia": r["Calidad Crediticia"],
                    "Perspectiva": r["_rat_persp"],
                    "Fórmula Damodaran": f"🧮 {r['_rat_sint_lbl']}" if r["_rat_sint_lbl"] != "N/D" else "N/D",
                    "Desviación": r["_rat_desv"],
                    "Deuda/EBITDA": r["Deuda/EBITDA"],
                    "Cob. Intereses": f_num(r["_cob_int"], 1, "x") if r["_cob_int"] != -999 else "N/D",
                    "_sc": r["_rat_sc"],
                    "_sc_s": r["_rat_sint_sc"],
                })
            df_cr_view = pd.DataFrame(filas_cred).set_index("Ticker")
            def _est_cr_tab(row):
                st_l = [""] * len(row)
                for i, c in enumerate(row.index):
                    if c == "Estado":
                        st_l[i] = f"color: {MAPA_COLORES_ESTADO.get(row[c], '#fff')}; font-weight: 700;"
                    elif c == "Calidad Crediticia":
                        sc = row["_sc"]
                        st_l[i] = "color: #21c354; font-weight: 700;" if sc >= 7.0 else ("color: #faca2b; font-weight: 700;" if sc >= 5.0 else "color: #ff4b4b; font-weight: 700;")
                    elif c == "Fórmula Damodaran":
                        sc = row["_sc_s"]
                        st_l[i] = "color: #21c354; font-weight: 700;" if sc >= 7.0 else ("color: #faca2b; font-weight: 700;" if sc >= 5.0 else ("color: #ff4b4b; font-weight: 700;" if sc > 0 else "color: #888;"))
                    elif c == "Desviación":
                        s = str(row[c])
                        st_l[i] = "color: #21c354;" if ("0 esc." in s or s.startswith("+")) else ("color: #ff4b4b;" if s.startswith("-") else "color: #9ca3af;")
                return st_l
            cols_cr_vis = ["Estado", "Calidad Crediticia", "Perspectiva", "Fórmula Damodaran", "Desviación", "Deuda/EBITDA", "Cob. Intereses"]
            st.dataframe(df_cr_view.style.apply(_est_cr_tab, axis=1), column_order=cols_cr_vis, use_container_width=True, height=400)

        with tab_t1:
            st.caption("6 Criterios Principales Blue-Chip (IQT) + 6 Filtros Secundarios de Compra y Seguridad (Dividends Don't Lie).")
            filas_wi = []
            for tk, r in df_res.iterrows():
                wi = r["_wi_checks"]
                ws = r["_ws_checks"]
                filas_wi.append({
                    "Ticker": tk,
                    "Estado": r["Estado"],
                    "Calidad Crediticia": r["Calidad Crediticia"],
                    "Weiss IQT": r["Weiss IQT"],
                    "25A": wi[0], "≥5 Sub/12A": wi[1], "S&P A": wi[2], "≥5M Acc": wi[3], "≥80 Inst": wi[4], "BPA ≥7/12": wi[5],
                    "Weiss Compra": r["Weiss Compra"],
                    "Canal": ws[0], "PER≤20": ws[1], "P/B≤2": ws[2], "Pay≤50%": ws[3], "Deuda/2:1": ws[4], "Sello G": ws[5],
                })
            st.dataframe(pd.DataFrame(filas_wi).set_index("Ticker"), use_container_width=True, height=400)

        with tab_t2:
            st.caption("6 Criterios Principales de Calidad de Caja (DGI Moderno) + 4 Filtros Esenciales de Valoración y Entrada Hoy.")
            filas_dg = []
            for tk, r in df_res.iterrows():
                dg = r["_dg_checks"]
                vd = r["_vd_checks"]
                filas_dg.append({
                    "Ticker": tk,
                    "Estado": r["Estado"],
                    "DGI FCF": r["DGI FCF"],
                    "Hist≥10A": dg[0], "PayFCF≤60%": dg[1], "Conv≥95%": dg[2], "ROIC/Mrg": dg[3], "Solv.Caja": dg[4], "FCF/Recomp": dg[5],
                    "Entrada DGI": r["Entrada DGI"],
                    "P/FCF≤20": vd[0], "FCF Yld": vd[1], "Chowder": vd[2], "Sh.Yield": vd[3],
                })
            st.dataframe(pd.DataFrame(filas_dg).set_index("Ticker"), use_container_width=True, height=400)

        with tab_t3:
            df_ch_tabla = df_res[df_res["_chowder"] != -999].sort_values(
                by=["_orden_estado", "_score_calidad", "_chowder"],
                ascending=[True, False, False]
            ).copy()
            filas_chowder = []
            for tk, r in df_ch_tabla.iterrows():
                filas_chowder.append({
                    "Ticker": tk,
                    "Estado": r["Estado"],
                    "Weiss IQT": r["Weiss IQT"],
                    "DGI FCF": r["DGI FCF"],
                    "Rentabilidad": f_num(r["_y_act"], 2, " %"),
                    "Crecimiento 5 años": f_num(r["_dgr"], 1, " %"),
                    "Regla Aplicada": r["_regla_tipo"],
                    "Cumple Chowder": "Sí" if r["_cumple_chowder"] else "No",
                    "Número": f_num(r["_chowder"], 1),
                    "_cumple": r["_cumple_chowder"]
                })
            df_ch_view = pd.DataFrame(filas_chowder).set_index("Ticker")

            def estilo_tabla_chowder(row):
                estilos = [''] * len(row)
                est_c = MAPA_COLORES_ESTADO.get(row["Estado"], "#ffffff")
                for i, col in enumerate(row.index):
                    if col == "Estado":
                        estilos[i] = f"color: {est_c}; font-weight: bold;"
                    elif col == "Cumple Chowder":
                        estilos[i] = "color: #21c354; font-weight: bold;" if row["_cumple"] else "color: #ff4b4b;"
                    elif col == "Número":
                        estilos[i] = "color: #f5b700; font-weight: bold;"
                return estilos

            cols_ch_vis = ["Estado", "Weiss IQT", "DGI FCF", "Rentabilidad", "Crecimiento 5 años", "Regla Aplicada", "Cumple Chowder", "Número"]
            st.dataframe(
                df_ch_view.style.apply(estilo_tabla_chowder, axis=1),
                column_order=cols_ch_vis,
                use_container_width=True,
                height=360
            )

    # ==========================================
    # SECCIÓN 2: FILTROS INTERACTIVOS DE CALIDAD WEISS, DGI Y ANTI-TRAMPAS + TABLA PRINCIPAL
    # ==========================================
    st.markdown("### 📋 Tabla Completa del Radar Watchlist")

    fc1, fc2, fc3, fc4 = st.columns([1.8, 1.0, 1.0, 1.2])
    with fc1:
        preset_radar = st.selectbox(
            "🎯 Filtro rápido de calidad y seguridad:",
            options=[
                "Todas las empresas",
                "🚀 Saliendo del suelo (R · Urgente antes de que escape)",
                "🎯 Oportunidades Limpias (Compra/P90 + Sin Trampas)",
                "💎 Solo Blue-Chip Weiss (IQT ≥ 4,5/6)",
                "💧 Solo Alta Calidad FCF (DGI ≥ 4,5/6)",
                "🛡️ Sin Alertas de Trampa de Valor",
                "🚨 Ver solo Trampas / Riesgo a Vigilar",
            ],
            index=0,
            key="radar_preset_calidad",
        )
    with fc2:
        min_weiss_iqt = st.slider("Mín. Weiss IQT (/6)", 0.0, 6.0, 0.0, 0.5, key="radar_min_wiqt")
    with fc3:
        min_dgi_fcf = st.slider("Mín. DGI FCF (/6)", 0.0, 6.0, 0.0, 0.5, key="radar_min_dfcf")
    with fc4:
        filtro_rating = st.selectbox(
            "Rating Crediticio:",
            options=["Todos", "Grado Inversión (≥ BBB-)", "Categoría A Weiss (≥ A-)"],
            index=0,
            key="radar_min_rating",
        )

    ch1, ch2, ch3, ch4, ch5 = st.columns(5)
    with ch1:
        f_ocultar_trampas = st.checkbox("🛡️ Ocultar Trampas / Riesgo alto", value=False, key="radar_no_trampas")
    with ch2:
        f_per20 = st.checkbox("PER ≤ 20x (Weiss)", value=False, key="radar_per20")
    with ch3:
        f_pfcf20 = st.checkbox("P/FCF ≤ 20x (DGI)", value=False, key="radar_pfcf20")
    with ch4:
        f_chowder_only = st.checkbox("Cumple Chowder", value=False, key="radar_chowder_only")
    with ch5:
        f_sello_g_only = st.checkbox('🌟 Sello "G" / "g" (DGR12A ≥10%)', value=False, key="radar_sello_g")

    df_tabla = df_res.copy()
    if preset_radar == "🚀 Saliendo del suelo (R · Urgente antes de que escape)":
        df_tabla = df_tabla[df_tabla["_ciclo_cod"].isin(["R_URG", "R_INI"])]
    elif preset_radar == "🎯 Oportunidades Limpias (Compra/P90 + Sin Trampas)":
        df_tabla = df_tabla[df_tabla["Estado"].isin(["👑 COMPRA FUERTE", "⭐ COMPRA CALIDAD (P95)", "🟢 COMPRA (P95)", "🔵 ACUMULAR (P90)"]) & (df_tabla["_riesgo_niv"] == 0)]
    elif preset_radar == "💎 Solo Blue-Chip Weiss (IQT ≥ 4,5/6)":
        df_tabla = df_tabla[df_tabla["_score_weiss_iqt"] >= 4.5]
    elif preset_radar == "💧 Solo Alta Calidad FCF (DGI ≥ 4,5/6)":
        df_tabla = df_tabla[df_tabla["_score_dgi_fcf"] >= 4.5]
    elif preset_radar == "🛡️ Sin Alertas de Trampa de Valor":
        df_tabla = df_tabla[df_tabla["_riesgo_niv"] == 0]
    elif preset_radar == "🚨 Ver solo Trampas / Riesgo a Vigilar":
        df_tabla = df_tabla[df_tabla["_riesgo_niv"] >= 1]

    if min_weiss_iqt > 0:
        df_tabla = df_tabla[df_tabla["_score_weiss_iqt"] >= min_weiss_iqt]
    if min_dgi_fcf > 0:
        df_tabla = df_tabla[df_tabla["_score_dgi_fcf"] >= min_dgi_fcf]
    if filtro_rating == "Grado Inversión (≥ BBB-)":
        df_tabla = df_tabla[df_tabla["_rat_sc"] >= 5.0]
    elif filtro_rating == "Categoría A Weiss (≥ A-)":
        df_tabla = df_tabla[df_tabla["_rat_sc"] >= 7.0]
    if f_ocultar_trampas:
        df_tabla = df_tabla[(df_tabla["_riesgo_niv"] < 2) & (df_tabla["Estado"] != "⚠️ TRAMPA VALOR")]
    if f_per20:
        df_tabla = df_tabla[(df_tabla["_per"] > 0) & (df_tabla["_per"] <= 20.0)]
    if f_pfcf20:
        df_tabla = df_tabla[(df_tabla["_p_fcf"] > 0) & (df_tabla["_p_fcf"] <= 20.0)]
    if f_chowder_only:
        df_tabla = df_tabla[df_tabla["_cumple_chowder"] == True]
    if f_sello_g_only:
        df_tabla = df_tabla[df_tabla["_es_sello_g"] == True]

    st.caption(f"Mostrando **{len(df_tabla)}** de **{len(df_res)}** empresas auditadas.")

    def color_row(row):
        styles = [''] * len(row)
        est = str(row['Estado'])
        for idx, col_name in enumerate(row.index):
            if col_name in ('Ticker', 'Estado'):
                styles[idx] = f"color: {MAPA_COLORES_ESTADO.get(est, '#faca2b')}; font-weight: bold;"
            elif col_name == 'Ciclo Weiss':
                styles[idx] = f"color: {row['_ciclo_col']}; font-weight: bold;"
            elif col_name == 'Calidad Crediticia':
                rs = row['_rat_sc']
                if rs >= 7.0: styles[idx] = 'color: #21c354; font-weight: bold;'
                elif rs >= 5.0: styles[idx] = 'color: #faca2b; font-weight: bold;'
                elif rs > 0: styles[idx] = 'color: #ff4b4b; font-weight: bold;'
                else: styles[idx] = 'color: #888;'
            elif col_name == 'Fórm. Damodaran':
                rs_s = row['_rat_sint_sc']
                if row['Fórm. Damodaran'] in ('Solo fórmula', 'N/D', '—'):
                    styles[idx] = 'color: #888;'
                elif rs_s >= 7.0: styles[idx] = 'color: #21c354;'
                elif rs_s >= 5.0: styles[idx] = 'color: #faca2b;'
                elif rs_s > 0: styles[idx] = 'color: #ff4b4b;'
                else: styles[idx] = 'color: #888;'
            elif col_name == 'Weiss IQT':
                sc = row['_score_weiss_iqt']
                styles[idx] = 'color: #21c354; font-weight: bold;' if sc >= 4.5 else ('color: #faca2b; font-weight: bold;' if sc >= 3.0 else 'color: #ff4b4b; font-weight: bold;')
            elif col_name == 'Weiss Compra':
                sc = row['_score_weiss_sec']
                styles[idx] = 'color: #21c354; font-weight: bold;' if sc >= 4.5 else ('color: #faca2b; font-weight: bold;' if sc >= 3.0 else 'color: #ff4b4b; font-weight: bold;')
            elif col_name == 'DGI FCF':
                sc = row['_score_dgi_fcf']
                styles[idx] = 'color: #21c354; font-weight: bold;' if sc >= 4.5 else ('color: #faca2b; font-weight: bold;' if sc >= 3.0 else 'color: #ff4b4b; font-weight: bold;')
            elif col_name == 'Entrada DGI':
                sc = row['_score_dgi_val']
                styles[idx] = 'color: #21c354; font-weight: bold;' if sc >= 3.0 else ('color: #faca2b; font-weight: bold;' if sc >= 2.0 else 'color: #ff4b4b; font-weight: bold;')
            elif col_name == 'Riesgo Trampa':
                rn = row['_riesgo_niv']
                styles[idx] = 'color: #ff4b4b; font-weight: bold;' if rn >= 2 else ('color: #faca2b; font-weight: bold;' if rn == 1 else 'color: #21c354; font-weight: bold;')
            elif col_name == 'Alertas Forenses':
                styles[idx] = 'color: #ff9800;' if row['_n_alertas'] > 0 else 'color: #6b7280;'
            elif col_name == 'Bogle-Weiss 5A':
                if row['_bogle'] >= 10.0: styles[idx] = 'color: #21c354; font-weight: bold;'
                elif row['_bogle'] >= 6.0: styles[idx] = 'color: #faca2b; font-weight: bold;'
                else: styles[idx] = 'color: #ff4b4b; font-weight: bold;'
            elif col_name == col_renta_actual:
                if row['_y_act'] >= row['_y_inf']: styles[idx] = 'color: #21c354; font-weight: bold;'
                elif row['_y_act'] >= row['_y_med']: styles[idx] = 'color: #00d4ff; font-weight: bold;'
                else: styles[idx] = 'color: #ccc;'
            elif col_name == 'Cotización Actual':
                styles[idx] = f"color: {MAPA_COLORES_ESTADO.get(est, '#faca2b')}; font-weight: bold;"
            elif col_name in ['Suelo P95', 'Zona Acum. P90']:
                styles[idx] = 'color: #21c354;' if col_name == 'Suelo P95' else 'color: #00d4ff;'
            elif col_name == 'Precio Justo': styles[idx] = 'color: #faca2b;'
            elif col_name == 'Techo P05': styles[idx] = 'color: #ff4b4b;'
            elif col_name in ['Yield Bruto', 'Yield Neto', 'Div. Neto']:
                if row['_y_act'] >= row['_y_inf']: styles[idx] = 'color: #21c354;'
                elif row['_y_act'] >= row['_y_med']: styles[idx] = 'color: #faca2b;'
                else: styles[idx] = 'color: #ff4b4b;'
            elif col_name == 'Shareholder Yld':
                sy = row['_sh_yld']
                styles[idx] = 'color: #21c354;' if sy >= 4.5 else ('color: #faca2b;' if sy >= 2.5 else 'color: #ff4b4b;')
            elif col_name == 'PER':
                if row['_per'] <= 0: styles[idx] = 'color: #888;'
                elif row['_per'] <= 20.0: styles[idx] = 'color: #21c354;'
                elif row['_per'] <= 25.0: styles[idx] = 'color: #faca2b;'
                else: styles[idx] = 'color: #ff4b4b;'
            elif col_name == 'P/FCF':
                if row['_p_fcf'] <= 0: styles[idx] = 'color: #888;'
                elif row['_p_fcf'] <= row['_mult_opt']: styles[idx] = 'color: #21c354;'
                elif row['_p_fcf'] <= row['_mult_acep']: styles[idx] = 'color: #faca2b;'
                else: styles[idx] = 'color: #ff4b4b;'
            elif col_name == 'P/B':
                if row['_patr_neg']: styles[idx] = 'color: #faca2b;'
                elif row['_pb'] <= 0: styles[idx] = 'color: #888;'
                elif row['_pb'] <= 2.0: styles[idx] = 'color: #21c354;'
                elif row['_pb'] <= 4.0: styles[idx] = 'color: #faca2b;'
                else: styles[idx] = 'color: #ff4b4b;'
            elif col_name == 'Conv. Caja':
                cc = row['_conv_caja']
                if cc == -999: styles[idx] = 'color: #888;'
                elif cc >= 95.0: styles[idx] = 'color: #21c354;'
                elif cc >= 80.0: styles[idx] = 'color: #faca2b;'
                else: styles[idx] = 'color: #ff4b4b;'
            elif col_name == 'Deuda Neta/FCF':
                df_v = row['_dn_fcf']
                if df_v == -999 or df_v >= 90: styles[idx] = 'color: #888;'
                elif df_v <= row['_lim_dn_fcf_v']: styles[idx] = 'color: #21c354;'
                elif df_v <= row['_lim_dn_fcf_a']: styles[idx] = 'color: #faca2b;'
                else: styles[idx] = 'color: #ff4b4b;'
            elif col_name == 'Deuda/EBITDA':
                d = row['_deuda_ebitda']
                if d < 0 or d >= 900: styles[idx] = 'color: #888;'
                elif d <= row['_lim_deuda_opt']: styles[idx] = 'color: #21c354;'
                elif d <= row['_lim_deuda_acep']: styles[idx] = 'color: #faca2b;'
                else: styles[idx] = 'color: #ff4b4b;'
            elif col_name == 'Liq. CP':
                cr = row['_cr']
                if cr <= 0: styles[idx] = 'color: #888;'
                elif cr >= row['_lim_cr_w']: styles[idx] = 'color: #21c354;'
                elif cr >= 1.0: styles[idx] = 'color: #faca2b;'
                else: styles[idx] = 'color: #ff4b4b;'
            elif col_name == 'Payout FCF':
                p = row['_pay_fcf']
                if p <= 0 or p >= 500: styles[idx] = 'color: #ff4b4b;'
                elif p <= row['_l_fcf']: styles[idx] = 'color: #21c354;'
                elif p <= row['_a_fcf']: styles[idx] = 'color: #faca2b;'
                else: styles[idx] = 'color: #ff4b4b;'
            elif col_name == 'Payout BPA':
                p = row['_pay_bpa']
                if p <= 0: styles[idx] = 'color: #888;'
                elif p <= row['_l_bpa']: styles[idx] = 'color: #21c354;'
                elif p <= row['_a_bpa']: styles[idx] = 'color: #faca2b;'
                else: styles[idx] = 'color: #ff4b4b;'
            elif col_name == 'ROIC/ROE':
                r = row['_roic']
                if r == -999: styles[idx] = 'color: #888;'
                elif r >= 12.0: styles[idx] = 'color: #21c354;'
                elif r >= 8.0: styles[idx] = 'color: #faca2b;'
                else: styles[idx] = 'color: #ff4b4b;'
            elif col_name == 'Margen FCF':
                m = row['_marg_fcf']
                if m <= 0: styles[idx] = 'color: #888;'
                elif m >= 10.0: styles[idx] = 'color: #21c354;'
                elif m >= 6.0: styles[idx] = 'color: #faca2b;'
                else: styles[idx] = 'color: #ff4b4b;'
            elif col_name == 'Ventas 3A':
                v = row['_rev3']
                if v == -999: styles[idx] = 'color: #888;'
                elif v >= 3.0: styles[idx] = 'color: #21c354;'
                elif v > 0: styles[idx] = 'color: #faca2b;'
                else: styles[idx] = 'color: #ff4b4b;'
            elif col_name == 'Acciones':
                a = row['_acc']
                if a == 999: styles[idx] = 'color: #888;'
                elif a < -0.5: styles[idx] = 'color: #21c354;'
                elif a <= 1.0: styles[idx] = 'color: #faca2b;'
                else: styles[idx] = 'color: #ff4b4b;'
            elif col_name == 'Crec. BPA 3Y':
                c = row['_cbpa3']
                if c == -999: styles[idx] = 'color: #888;'
                elif c > 0: styles[idx] = 'color: #21c354;'
                else: styles[idx] = 'color: #ff4b4b;'
            elif col_name in ['DGR 5A', 'DGR 12A']:
                val_col = row['_dgr'] if col_name == 'DGR 5A' else row['_dgr12']
                if val_col == -999: styles[idx] = 'color: #888;'
                elif val_col >= (10.0 if col_name == 'DGR 12A' else 5.0): styles[idx] = 'color: #21c354;'
                elif val_col >= (5.0 if col_name == 'DGR 12A' else 2.5): styles[idx] = 'color: #faca2b;'
                else: styles[idx] = 'color: #ff4b4b;'
            elif col_name == 'Chowder':
                if row['_chowder'] != -999.0:
                    if row['_cumple_chowder']:
                        styles[idx] = 'color: #21c354; font-weight: bold;'
                    elif row['_chowder'] >= (row['_chowder_target'] - 2.0) and row['_dgr'] > 0:
                        styles[idx] = 'color: #faca2b; font-weight: bold;'
                    else:
                        styles[idx] = 'color: #ff4b4b;'
                else:
                    styles[idx] = 'color: #888;'
        return styles

    df_tabla_disp = df_tabla.reset_index()
    columnas_visibles = [c for c in df_tabla_disp.columns if not c.startswith('_')]
    if df_tabla_disp.empty:
        st.info("Ninguna empresa cumple todos los filtros seleccionados. Relaja algún criterio para ver resultados.")
    else:
        styled_df = df_tabla_disp.style.apply(color_row, axis=1)
        st.dataframe(
            styled_df,
            column_order=columnas_visibles,
            column_config={"Ticker": st.column_config.TextColumn("Ticker", pinned=True)},
            use_container_width=True,
            height=640,
            hide_index=True,
        )

    df_export = df_tabla_disp[columnas_visibles].set_index("Ticker")
    csv = df_export.to_csv(index=True, sep=';', decimal=',').encode('utf-8')
    st.download_button(
        label="💾 Descargar CSV para Google Sheets",
        data=csv,
        file_name=f"Screener_DGI_Weiss_{datetime.now().strftime('%Y-%m-%d')}.csv",
        mime="text/csv",
        use_container_width=True
    )
