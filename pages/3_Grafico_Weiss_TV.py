import os
import warnings
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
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
    "SPGI", "TROW", "HIG", "HRB", "EMR", "GPC", "APD", "DCI", "BMI", "UPS",
    "CMCSA", "VZ", "MO", "PM", "CVX", "XOM", "O", "VICI", "VIS.MC", "IBE.MC",
    "ITX.MC", "LOG.MC", "EBRO.MC", "VID.MC", "CCEP.MC", "MAP.MC", "COL.MC",
    "AENA.MC", "CIE.MC", "FER.MC", "REP.MC", "ENG.MC", "RED.MC", "ELE.MC",
    "MC.PA", "WKL.AS", "AD.AS", "ULVR.L", "DGE.L", "BATS.L", "RKT.L",
    "LGEN.L", "GAW.L", "AZN", "NOV.DE",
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
    try:
        info = t.info or {}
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
tb1, tb2, tb3, tb4, tb5, tb6, tb7 = st.columns([2.2, 0.75, 0.85, 0.95, 0.95, 0.65, 0.55])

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

with tb3:
    rango_vista = st.selectbox("Rango visible", ["6M", "1A", "3A", "5A", "10A", "12A", "15A", "20A", "Máx"], index=5, label_visibility="collapsed", help="Rango visible en el gráfico")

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
ind1, ind2, ind3, ind4, ind5 = st.columns([1.3, 1.1, 1.0, 0.9, 0.9])
with ind1:
    show_weiss = st.checkbox("🟢🟡🔴 Bandas Weiss", value=True)
with ind2:
    show_p90 = st.checkbox("🔵 Acumulación P90", value=False)
with ind3:
    show_sma1000 = st.checkbox("📈 SMA 1000", value=True)
with ind4:
    show_sma200 = st.checkbox("📉 SMA 200", value=False)
with ind5:
    show_vol = st.checkbox("📊 Volumen", value=False)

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
        '<div style="font-size:0.71rem; color:#9ca3af; margin:-4px 0 6px 0; line-height:1.4;">'
        '<span style="color:#21c354; font-weight:700;">● Compra (P95)</span> · '
        '<span style="color:#29b6f6; font-weight:700;">● Acercándose (P90)</span> · '
        '<span style="color:#faca2b; font-weight:700;">● Media</span> · '
        '<span style="color:#ef5350; font-weight:700;">● Cara (P05)</span>'
        '</div>',
        unsafe_allow_html=True,
    )

    ordenar_weiss = st.checkbox("Ordenar por zona Weiss (P95 → P90)", value=False, key="tv_ord_weiss")

    # Botón rápido para añadir el ticker actual a la lista si no está en watchlist.txt
    if ticker_activo not in watchlist_tickers:
        if st.button(f"➕ Añadir {ticker_activo} a mi lista", use_container_width=True, key="tv_add_curr"):
            nueva_wl = watchlist_tickers + [ticker_activo]
            if guardar_lista_seguimiento(nueva_wl):
                cargar_cotizaciones_watchlist.clear()
                st.rerun()

    df_wl = cargar_cotizaciones_watchlist(tuple(watchlist_tickers), años_weiss)
    if not df_wl.empty:
        if ordenar_weiss:
            df_wl = df_wl.sort_values(by=["_orden", "Ticker"], ascending=[True, True]).reset_index(drop=True)

        mapa_estilo_zona = {
            "P95": "color: #21c354; font-weight: 800; background-color: #131722;",
            "P90": "color: #29b6f6; font-weight: 800; background-color: #131722;",
            "MEDIA": "color: #faca2b; font-weight: 700; background-color: #131722;",
            "P05": "color: #ef5350; font-weight: 800; background-color: #131722;",
            "ND": "color: #9ca3af; font-weight: 600; background-color: #131722;",
        }

        df_wl_disp = pd.DataFrame(
            {
                "Símbolo": df_wl["Ticker"],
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

# Recorte de rango visible y remuestreo de temporalidad (1D / 1S / 1M)
mapa_rango = {
    "6M": pd.DateOffset(months=6),
    "1A": pd.DateOffset(years=1),
    "3A": pd.DateOffset(years=3),
    "5A": pd.DateOffset(years=5),
    "10A": pd.DateOffset(years=10),
    "12A": pd.DateOffset(years=12),
    "15A": pd.DateOffset(years=15),
    "20A": pd.DateOffset(years=20),
}
if rango_vista in mapa_rango:
    df_view = hist_full[hist_full.index >= (hoy_ts - mapa_rango[rango_vista])].copy()
else:
    df_view = hist_full.copy()

if intervalo in ("1S", "1M"):
    regla = "W-FRI" if intervalo == "1S" else "ME"
    agg_dict = {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum", "SMA_200": "last", "SMA_1000": "last"}
    if tiene_weiss:
        agg_dict.update({"Weiss_Infra": "last", "Weiss_P90": "last", "Weiss_Justo": "last", "Weiss_Sobre": "last"})
    df_plot = df_view.resample(regla).agg({k: v for k, v in agg_dict.items() if k in df_view.columns}).dropna(subset=["Close"])
else:
    df_plot = df_view.dropna(subset=["Close"]).copy()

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
            <div>
                <span class="tv-symbol-title">{nombre_emp}</span>
                <span style="color:#868993; font-size:0.86rem;"> · {intervalo} · {exchange}</span>
                &nbsp;&nbsp;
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
        ind_parts.append(
            f"<span>Canales Geraldine Weiss ({años_weiss}A · 1 Escalón/Año): "
            f"<strong style='color:#21c354;'>Infra {f_num(precio_infra, 2)}</strong> ({f_num(yield_infra, 2, '%')}) · "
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

    # 1. Bandas de Geraldine Weiss (1 escalón anual, estilo TradingView)
    if show_weiss and tiene_weiss:
        _add(
            go.Scatter(
                x=df_plot.index,
                y=df_plot["Weiss_Infra"],
                mode="lines",
                name=f"Infravaloración ({f_num(yield_infra, 2, '%')})",
                line=dict(color="#21c354", width=2.0, shape="hv"),
                hovertemplate="Infravaloración: %{y:.2f}<extra></extra>",
            )
        )
        _add(
            go.Scatter(
                x=df_plot.index,
                y=df_plot["Weiss_Justo"],
                mode="lines",
                name=f"Precio Justo ({f_num(yield_medio, 2, '%')})",
                line=dict(color="#cbd5e1", width=1.4, dash="dash", shape="hv"),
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
                hovertemplate="Sobrevaloración: %{y:.2f}<extra></extra>",
            )
        )

    if show_p90 and tiene_weiss:
        _add(
            go.Scatter(
                x=df_plot.index,
                y=df_plot["Weiss_P90"],
                mode="lines",
                name=f"Acumulación P90 ({f_num(yield_p90, 2, '%')})",
                line=dict(color="#29b6f6", width=1.3, dash="dot", shape="hv"),
                hovertemplate="Acumulación P90: %{y:.2f}<extra></extra>",
            )
        )

    # 2. Medias Móviles (SMA 1000 en amarillo + SMA 200 opcional)
    if show_sma1000 and "SMA_1000" in df_plot.columns:
        _add(
            go.Scatter(
                x=df_plot.index,
                y=df_plot["SMA_1000"],
                mode="lines",
                name="SMA 1000",
                line=dict(color="#faca2b", width=1.8),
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

    # Etiquetas de precio en el eje derecho con algoritmo anti-solapamiento (estilo TradingView)
    tags_eje = [
        (precio_actual, f"{ticker_activo} {f_num(precio_actual, 2)}", col_cbo, "#ffffff"),
    ]
    if show_weiss and tiene_weiss:
        tags_eje.extend(
            [
                (precio_infra, f"Infra {f_num(precio_infra, 2)}", "#14532d", "#4ade80"),
                (precio_justo, f"Justo {f_num(precio_justo, 2)}", "#334155", "#e2e8f0"),
                (precio_sobre, f"Sobre {f_num(precio_sobre, 2)}", "#7f1d1d", "#fecaca"),
            ]
        )
    if show_p90 and tiene_weiss and precio_p90 > 0:
        tags_eje.append((precio_p90, f"P90 {f_num(precio_p90, 2)}", "#0c4a6e", "#7dd3fc"))
    if show_sma1000 and ult_sma1000:
        tags_eje.append((ult_sma1000, f"SMA {f_num(ult_sma1000, 2)}", "#713f12", "#fde047"))

    # Calcular rango Y visible real de las series activas para separar etiquetas en píxeles
    y_series_vis = [df_plot["Low"].dropna(), df_plot["High"].dropna()]
    if show_weiss and tiene_weiss:
        y_series_vis.extend([df_plot["Weiss_Infra"].dropna(), df_plot["Weiss_Sobre"].dropna()])
    if show_sma1000 and "SMA_1000" in df_plot.columns:
        y_series_vis.append(df_plot["SMA_1000"].dropna())
    if show_sma200 and "SMA_200" in df_plot.columns:
        y_series_vis.append(df_plot["SMA_200"].dropna())

    vals_vis = pd.concat([s for s in y_series_vis if not s.empty])
    vals_vis = vals_vis[vals_vis > 0]
    y_min_vis = float(vals_vis.min()) if not vals_vis.empty else max(0.01, precio_actual * 0.5)
    y_max_vis = float(vals_vis.max()) if not vals_vis.empty else precio_actual * 1.5

    def _to_axis_y(v):
        return float(np.log10(v)) if escala_log else float(v)

    ay_lo, ay_hi = _to_axis_y(y_min_vis), _to_axis_y(y_max_vis)
    ay_span = max(1e-6, (ay_hi - ay_lo) * 1.08)
    plot_px_h = 525.0 if (show_vol and "Volume" in df_plot.columns) else 635.0
    min_gap_px = 24.0

    # Filtrar válidos y ordenar de menor a mayor precio
    items_tags = []
    for y_val, lbl, bg_c, fg_c in tags_eje:
        if y_val and y_val > 0:
            ay = _to_axis_y(y_val)
            py = ((ay - ay_lo) / ay_span) * plot_px_h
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
        gridcolor="rgba(42, 46, 57, 0.55)",
        zeroline=False,
        tickfont=dict(color="#868993", size=11),
        showspikes=True,
        spikemode="across",
        spikedash="dot",
        spikecolor="#787b86",
        spikethickness=1,
        rangeslider=dict(visible=False),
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
            "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d"],
        },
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
            <div style="font-size:0.73rem; color:#6b7280;">Cierre: {hist_full.index[-1].strftime('%d/%m/%Y')} · {ahora_mad.strftime('%H:%M')}h</div>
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

    ex_div_str = "N/D"
    ex_ts = info.get("exDividendDate")
    if pd.notna(ex_ts) and ex_ts:
        try:
            ex_div_str = pd.to_datetime(ex_ts, unit="s").strftime("%d %b %Y")
        except Exception:
            pass
    elif not divs.empty:
        ex_div_str = divs.index[-1].strftime("%d %b %Y")

    pago_prox = (forward_div / pagos_año) if (forward_div > 0 and pagos_año > 0) else 0.0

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

    if payout_pct > 0:
        fig_donut = go.Figure(
            go.Pie(
                values=[payout_clamped, retenido],
                labels=["Reparto (Payout)", "Retenido"],
                hole=0.68,
                marker=dict(colors=["#26a69a", "#2a2e39"]),
                textinfo="none",
                hovertemplate="%{label}: %{value:.1f}%<extra></extra>",
                sort=False,
            )
        )
        fig_donut.update_layout(
            paper_bgcolor="#131722",
            plot_bgcolor="#131722",
            height=135,
            margin=dict(l=4, r=4, t=4, b=4),
            showlegend=True,
            legend=dict(orientation="v", yanchor="middle", y=0.5, xanchor="left", x=0.58, font=dict(color="#b2b5be", size=10.5)),
            annotations=[
                dict(
                    text=f"<b>{f_num(payout_pct, 1, '%')}</b>",
                    x=0.25,
                    y=0.5,
                    xanchor="center",
                    yanchor="middle",
                    font=dict(size=13, color="#26a69a"),
                    showarrow=False,
                )
            ],
        )
        fig_donut.update_traces(domain=dict(x=[0.0, 0.50], y=[0.0, 1.0]))
        st.plotly_chart(fig_donut, use_container_width=True, config={"displayModeBar": False})

    st.markdown(
        f"""
        <div class="tv-panel notranslate" translate="no" style="padding:10px 12px;">
            <div class="tv-row"><span class="tv-row-lbl">Rentabilidad (Yield)</span><span class="tv-row-val" style="color:#00d4ff;">{f_num(yield_actual, 2, '%') if tiene_weiss else 'N/D'}</span></div>
            <div class="tv-row"><span class="tv-row-lbl">Crecimiento Div. 5A (DGR)</span><span class="tv-row-val" style="color:{c_dgr5};">{txt_dgr5}</span></div>
            <div class="tv-row"><span class="tv-row-lbl">Número Chowder</span><span class="tv-row-val" style="color:{c_chow};">{txt_chow}</span></div>
            <div class="tv-row"><span class="tv-row-lbl">Dividendo anual</span><span class="tv-row-val">{f_num(forward_div, 2, sym) if tiene_weiss else 'N/D'}</span></div>
            <div class="tv-row"><span class="tv-row-lbl">Próximo pago (est.)</span><span class="tv-row-val">{f_num(pago_prox, 2, sym) if pago_prox > 0 else 'N/D'}</span></div>
            <div class="tv-row"><span class="tv-row-lbl">Fecha ex-dividendo</span><span class="tv-row-val">{ex_div_str}</span></div>
            <div class="tv-row"><span class="tv-row-lbl">🟢 Infravaloración (P95)</span><span class="tv-row-val" style="color:#21c354;">{f_num(precio_infra, 2, sym) if tiene_weiss else 'N/D'}</span></div>
            <div class="tv-row"><span class="tv-row-lbl">⚪ Precio Justo (Media)</span><span class="tv-row-val" style="color:#cbd5e1;">{f_num(precio_justo, 2, sym) if tiene_weiss else 'N/D'}</span></div>
            <div class="tv-row"><span class="tv-row-lbl">🔴 Sobrevaloración (P05)</span><span class="tv-row-val" style="color:#ef5350;">{f_num(precio_sobre, 2, sym) if tiene_weiss else 'N/D'}</span></div>
        </div>
        """,
        unsafe_allow_html=True,
    )
