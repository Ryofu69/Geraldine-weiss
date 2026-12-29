import importlib
import io
import os
import sys
from datetime import datetime, date
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

_ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)

import cartera_utils
if getattr(cartera_utils, "CARTERA_UTILS_VERSION", 0) < 11:
    importlib.reload(cartera_utils)

from cartera_utils import (
    cargar_objetivos,
    guardar_objetivos,
    leer_archivo_cartera,
    normalizar_archivo_broker,
    finalizar_y_deduplicar_ops,
    extraer_dividendos_broker,
    finalizar_y_deduplicar_divs,
    resolver_isin_a_ticker,
    es_isin,
    descargar_mercado_cartera,
    descargar_benchmark,
    calcular_metricas_dashboard,
    obtener_info_ficha_empresa,
    calcular_ficha_empresa,
    fmt_es,
    fmt_acciones,
)

st.set_page_config(page_title="Dashboard Cartera", page_icon="📊", layout="wide")

# ==========================================
# ESTILOS VISUALES (ESTILO INVERTIR CON CABEZA / CHARCOAL DARK)
# ==========================================
st.markdown("""
<style>
/* Fondo charcoal mate igual a la captura */
.stApp {
    background-color: #242628;
    color: #f0f2f5;
}
.block-container {
    padding-top: 2.2rem !important;
    padding-bottom: 2rem !important;
    max-width: 1450px !important;
}

/* Tarjetas base */
.dash-card {
    background-color: #323437;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 12px;
    padding: 20px 24px;
    box-shadow: 0 4px 14px rgba(0, 0, 0, 0.18);
}

/* Hero card izquierda (Valor + Rentabilidad) */
.hero-grid {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 24px;
    min-height: 146px;
}
.hero-col {
    flex: 1;
}
.hero-label {
    color: #c8cdd4;
    font-size: 0.88rem;
    font-weight: 700;
    letter-spacing: 0.6px;
    text-transform: uppercase;
    margin-bottom: 6px;
    display: flex;
    align-items: center;
    gap: 6px;
}
.hero-big {
    font-size: 2.35rem;
    font-weight: 800;
    line-height: 1.1;
    letter-spacing: -0.5px;
    margin-bottom: 6px;
}
.hero-sub {
    font-size: 0.84rem;
    font-weight: 600;
}

/* Tarjeta derecha de objetivos con barras de progreso */
.goal-card {
    min-height: 146px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 12px;
}
.goal-row {
    width: 100%;
}
.goal-top {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    font-size: 0.82rem;
    margin-bottom: 5px;
}
.goal-name {
    color: #d7dce2;
    font-weight: 600;
}
.goal-nums {
    color: #d7dce2;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
}
.goal-bar-wrap {
    display: flex;
    align-items: center;
    gap: 10px;
}
.goal-track {
    flex: 1;
    height: 7px;
    background-color: #494c51;
    border-radius: 999px;
    overflow: hidden;
}
.goal-fill {
    height: 100%;
    background: linear-gradient(90deg, #17b848 0%, #1fd655 100%);
    border-radius: 999px;
}
.goal-pct {
    color: #1fd655;
    font-size: 0.78rem;
    font-weight: 700;
    min-width: 44px;
    text-align: right;
    font-variant-numeric: tabular-nums;
}

/* 8 Mini-tarjetas KPI */
.kpi-mini {
    background-color: #323437;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 11px;
    padding: 13px 16px;
    display: flex;
    align-items: center;
    gap: 13px;
    margin-bottom: 10px;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.14);
}
.kpi-icon {
    width: 38px;
    height: 38px;
    border-radius: 9px;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
}
.kpi-icon-green {
    background-color: rgba(31, 214, 85, 0.14);
    color: #1fd655;
}
.kpi-icon-red {
    background-color: rgba(255, 82, 82, 0.14);
    color: #ff5252;
}
.kpi-text {
    display: flex;
    flex-direction: column;
    min-width: 0;
    overflow: visible;
}
.kpi-label {
    color: #a9afb7;
    font-size: 0.78rem;
    font-weight: 600;
    margin-bottom: 2px;
    white-space: nowrap;
    overflow: visible;
    display: inline-flex;
    align-items: center;
    gap: 5px;
}

/* Tooltip instantáneo al pasar por encima del icono ⓘ */
.info-tip {
    position: relative;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    color: #9ea4ac;
    font-size: 0.85rem;
    cursor: help;
    line-height: 1;
}
.info-tip:hover {
    color: #ffffff;
}
.info-tip .tip-box {
    visibility: hidden;
    opacity: 0;
    position: absolute;
    bottom: 135%;
    left: 50%;
    transform: translateX(-50%);
    background-color: #1b1d20;
    color: #f0f2f5;
    border: 1px solid rgba(255, 255, 255, 0.18);
    border-radius: 7px;
    padding: 6px 10px;
    font-size: 0.76rem;
    font-weight: 600;
    white-space: nowrap;
    box-shadow: 0 6px 18px rgba(0, 0, 0, 0.45);
    z-index: 9999;
    pointer-events: none;
    transition: opacity 0.12s ease;
}
.info-tip:hover .tip-box {
    visibility: visible;
    opacity: 1;
}
.kpi-val {
    font-size: 1.25rem;
    font-weight: 800;
    line-height: 1.15;
    font-variant-numeric: tabular-nums;
}

/* Encabezado tarjeta gráfico rentabilidad */
.chart-header {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    flex-wrap: wrap;
    gap: 12px;
    margin-bottom: 6px;
}
.chart-title {
    color: #c8cdd4;
    font-size: 0.80rem;
    font-weight: 700;
    letter-spacing: 0.5px;
    text-transform: uppercase;
}
.chart-big-pct {
    font-size: 1.65rem;
    font-weight: 800;
    margin-top: 2px;
}
.chart-legend-inline {
    display: flex;
    align-items: center;
    gap: 16px;
    font-size: 0.82rem;
    font-weight: 600;
    padding-top: 6px;
}

/* Botones primarios en verde vivo ("+ Añadir movimiento", "+ Ampliar") */
button[data-testid="stBaseButton-primary"],
div[data-testid="stPopover"] button[data-testid="stBaseButton-primary"],
div[data-testid="stPopover"] > button[kind="primary"],
.green-btn-wrap button {
    background-color: #1fd655 !important;
    color: #06150b !important;
    border: none !important;
    font-weight: 700 !important;
    border-radius: 8px !important;
}
button[data-testid="stBaseButton-primary"]:hover,
div[data-testid="stPopover"] button[data-testid="stBaseButton-primary"]:hover,
div[data-testid="stPopover"] > button[kind="primary"]:hover {
    background-color: #19bc49 !important;
    color: #041008 !important;
}

/* Segmented controls estilizados en charcoal + verde (compatible con Streamlit 1.58+) */
div[data-testid="stSegmentedControl"] button[aria-pressed="true"],
button[data-testid="stBaseButton-segmented_controlActive"] {
    background-color: rgba(31, 214, 85, 0.16) !important;
    border-color: #1fd655 !important;
    color: #1fd655 !important;
    font-weight: 700 !important;
}
div[data-testid="stSegmentedControl"] button[aria-pressed="false"],
button[data-testid="stBaseButton-segmented_control"] {
    background-color: #2b2d30 !important;
    border-color: rgba(255, 255, 255, 0.10) !important;
    color: #c8cdd4 !important;
    font-size: 0.80rem !important;
}

/* Ficha individual de empresa y barra Total de Cartera */
.ficha-sec {
    color: #9ea4ac;
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.7px;
    text-transform: uppercase;
    margin-top: 14px;
    margin-bottom: 6px;
}
.ficha-row {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    padding: 4px 0;
    font-size: 0.85rem;
    border-bottom: 1px solid rgba(255,255,255,0.04);
}
.ficha-k {
    color: #b7bdc6;
}
.ficha-v {
    color: #ffffff;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
}
.range-52-track {
    position: relative;
    height: 5px;
    border-radius: 999px;
    background: linear-gradient(90deg, #ff5252 0%, #f5b942 50%, #1fd655 100%);
    margin-top: 7px;
    margin-bottom: 4px;
}
.range-52-dot {
    position: absolute;
    top: 50%;
    width: 11px;
    height: 11px;
    background: #ffffff;
    border: 2px solid #242628;
    border-radius: 50%;
    transform: translate(-50%, -50%);
    box-shadow: 0 0 6px rgba(0,0,0,0.6);
}
.total-footer {
    background-color: #2b2d30;
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 10px;
    padding: 12px 18px;
    margin-top: 8px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 14px;
    font-size: 0.88rem;
}
.ticker-pill {
    display: inline-block;
    background: rgba(255,255,255,0.09);
    color: #ffffff;
    font-weight: 700;
    font-size: 0.75rem;
    padding: 2px 7px;
    border-radius: 5px;
    margin-right: 6px;
}

/* Tarjetas KPI verticales de la pestaña Dividendos (2x4) */
.div-kpi-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 10px;
}
.div-kpi-card {
    background-color: #323437;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 11px;
    padding: 13px 15px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    min-height: 112px;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.14);
}
.div-kpi-icon {
    width: 30px;
    height: 30px;
    border-radius: 8px;
    background-color: rgba(31, 214, 85, 0.14);
    color: #1fd655;
    display: flex;
    align-items: center;
    justify-content: center;
    margin-bottom: 8px;
}
.div-kpi-label {
    color: #a9afb7;
    font-size: 0.76rem;
    font-weight: 600;
    display: inline-flex;
    align-items: center;
    gap: 5px;
}
.div-kpi-val {
    font-size: 1.25rem;
    font-weight: 800;
    line-height: 1.2;
    margin-top: 2px;
    font-variant-numeric: tabular-nums;
}
.div-kpi-sub {
    font-size: 0.72rem;
    color: #c8cdd4;
    margin-top: 3px;
    font-weight: 600;
}

/* Mapa de calor COBROS POR MES (3x4) */
.mes-heat-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 6px;
    margin-top: 10px;
}
.mes-heat-cell {
    border-radius: 7px;
    padding: 10px 9px;
    min-height: 62px;
    display: flex;
    flex-direction: column;
    justify-content: center;
}
.mes-heat-m {
    font-size: 0.66rem;
    font-weight: 800;
    letter-spacing: 0.4px;
    opacity: 0.88;
}
.mes-heat-v {
    font-size: 0.88rem;
    font-weight: 800;
    line-height: 1.2;
    font-variant-numeric: tabular-nums;
}
.mes-heat-p {
    font-size: 0.68rem;
    font-weight: 700;
    opacity: 0.85;
}

/* Calendario mensual desplegable 6x2 (igual a la captura) */
.cal-grid {
    display: grid;
    grid-template-columns: repeat(6, 1fr);
    gap: 10px;
    margin-top: 10px;
    align-items: start;
}
details.cal-det {
    background-color: #2b2d30;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 9px;
    padding: 10px 12px;
    transition: border-color 0.15s ease;
}
details.cal-det[open] {
    border-color: #1fd655;
    background-color: #282b2e;
}
details.cal-det summary.cal-sum {
    list-style: none;
    cursor: pointer;
}
details.cal-det summary.cal-sum::-webkit-details-marker {
    display: none;
}
.cal-sum-top {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 6px;
}
.cal-sum-m {
    font-size: 0.72rem;
    font-weight: 800;
    letter-spacing: 0.4px;
    color: #ffffff;
}
details.cal-det[open] .cal-sum-m {
    color: #1fd655;
}
.cal-sum-tot {
    font-size: 0.86rem;
    font-weight: 800;
    color: #ffffff;
    font-variant-numeric: tabular-nums;
}
.cal-sum-sub {
    font-size: 0.70rem;
    color: #9ea4ac;
    margin-top: 2px;
    margin-bottom: 7px;
}
.cal-bar-track {
    height: 4px;
    background-color: #3e4146;
    border-radius: 999px;
    overflow: hidden;
    display: flex;
}
.cal-bar-cob {
    height: 100%;
    background-color: #1fd655;
}
.cal-bar-prev {
    height: 100%;
    background: repeating-linear-gradient(45deg, #9aa0a8, #9aa0a8 3px, #4d5056 3px, #4d5056 6px);
}
.cal-body {
    margin-top: 10px;
    padding-top: 8px;
    border-top: 1px solid rgba(255,255,255,0.08);
    display: flex;
    flex-direction: column;
    gap: 4px;
}
.cal-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 0.75rem;
    gap: 6px;
}
</style>
""", unsafe_allow_html=True)

# ==========================================
# ICONOS SVG LIMPIOS (COMO LA CAPTURA)
# ==========================================
SVG_ICONS = {
    "wallet": '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 7V4a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1"/><path d="M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4"/></svg>',
    "trend": '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/><polyline points="16 7 22 7 22 13"/></svg>',
    "sales": '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="6" width="20" height="12" rx="2"/><circle cx="12" cy="12" r="2"/><path d="M6 12h.01M18 12h.01"/></svg>',
    "coins": '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="8" cy="8" r="6"/><path d="M18.09 10.37A6 6 0 1 1 10.34 18"/><path d="M7 6h1v4"/><path d="m16.71 13.88.7.71-2.82 2.82"/></svg>',
    "calendar": '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>',
    "percent": '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><line x1="19" y1="5" x2="5" y2="19"/><circle cx="6.5" cy="6.5" r="2.5"/><circle cx="17.5" cy="17.5" r="2.5"/></svg>',
    "gauge": '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m12 14 4-4"/><path d="M3.34 19a10 10 0 1 1 17.32 0"/></svg>',
    "layers": '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/></svg>',
}

MESES_ES_CORTO = {
    1: "ene", 2: "feb", 3: "mar", 4: "abr", 5: "may", 6: "jun",
    7: "jul", 8: "ago", 9: "sep", 10: "oct", 11: "nov", 12: "dic"
}

# ==========================================
# ESTADO DE SESIÓN Y OBJETIVOS
# ==========================================
if "dash_objetivos" not in st.session_state:
    st.session_state["dash_objetivos"] = cargar_objetivos()
if "dash_ocultar_importes" not in st.session_state:
    st.session_state["dash_ocultar_importes"] = False
if "cartera_retencion" not in st.session_state:
    st.session_state["cartera_retencion"] = 19.0

obj = st.session_state["dash_objetivos"]


def procesar_archivos_subidos(archivos_subidos, combinar_con_existente=False):
    """Lee, normaliza compras/ventas y (si existen) dividendos reales del bróker, resuelve ISINs y actualiza session_state."""
    dfs_norm = []
    dfs_divs = []
    for arch in archivos_subidos:
        try:
            df_tmp = leer_archivo_cartera(arch)
            if df_tmp is not None and not df_tmp.empty:
                df_d_br = extraer_dividendos_broker(df_tmp)
                tiene_divs_arch = (not df_d_br.empty)
                df_n = normalizar_archivo_broker(df_tmp, etiqueta_origen=arch.name, key_prefix="dash_map")
                if not df_n.empty:
                    df_n["Divs_En_Hoja"] = tiene_divs_arch
                    dfs_norm.append(df_n)
                if tiene_divs_arch:
                    dfs_divs.append(df_d_br)
        except Exception as e:
            st.error(f"Error al leer **{arch.name}**: {e}")

    if not dfs_norm and not dfs_divs:
        return False

    df_comb = pd.concat(dfs_norm, ignore_index=True) if dfs_norm else pd.DataFrame()
    df_divs_comb = pd.concat(dfs_divs, ignore_index=True) if dfs_divs else pd.DataFrame()

    # Resolver ISINs a Tickers Yahoo Finance (compartido para operaciones y dividendos)
    mapa = {}
    pares_list = []
    for df_src in (df_comb, df_divs_comb):
        if not df_src.empty and "_ISIN" in df_src.columns:
            m_i = df_src["_ISIN"].astype(str).apply(es_isin)
            if m_i.any():
                pares_list.append(df_src.loc[m_i, ["_ISIN", "_Valor", "_Mercado", "_Divisa"]])
    if pares_list:
        pares = pd.concat(pares_list, ignore_index=True).drop_duplicates(subset=["_ISIN"])
        with st.spinner(f"Identificando {len(pares)} empresas por ISIN..."):
            for _, r_p in pares.iterrows():
                iv = str(r_p["_ISIN"]).strip().upper()
                mapa[iv] = resolver_isin_a_ticker(
                    iv,
                    str(r_p.get("_Valor", "")),
                    str(r_p.get("_Mercado", "")),
                    str(r_p.get("_Divisa", "")),
                )
        if not df_comb.empty and "_ISIN" in df_comb.columns:
            m_c = df_comb["_ISIN"].astype(str).apply(es_isin)
            df_comb.loc[m_c, "Ticker"] = df_comb.loc[m_c, "_ISIN"].map(mapa).fillna(df_comb.loc[m_c, "Ticker"])
        if not df_divs_comb.empty and "_ISIN" in df_divs_comb.columns:
            m_d = df_divs_comb["_ISIN"].astype(str).apply(es_isin)
            df_divs_comb.loc[m_d, "Ticker"] = df_divs_comb.loc[m_d, "_ISIN"].map(mapa).fillna(df_divs_comb.loc[m_d, "Ticker"])
        st.session_state["dash_mapa_isin"] = [
            {
                "ISIN": k,
                "Nombre (bróker)": str(pares.loc[pares["_ISIN"] == k, "_Valor"].iloc[0]),
                "Ticker Yahoo": v,
            }
            for k, v in sorted(mapa.items(), key=lambda x: x[1])
        ]

    hubo_cambios = False
    if not df_comb.empty:
        df_limpio, _ = finalizar_y_deduplicar_ops(df_comb)
        if combinar_con_existente and isinstance(st.session_state.get("cartera_df_ops"), pd.DataFrame) and not st.session_state["cartera_df_ops"].empty:
            df_prev_m = st.session_state["cartera_df_ops"].copy()
            if "Divs_En_Hoja" not in df_prev_m.columns:
                _dfb_prev = st.session_state.get("cartera_df_divs_broker")
                _hay_dfb_prev = isinstance(_dfb_prev, pd.DataFrame) and not _dfb_prev.empty
                df_prev_m["Divs_En_Hoja"] = _hay_dfb_prev
            df_unido = pd.concat([df_prev_m, df_limpio], ignore_index=True)
            df_limpio, _ = finalizar_y_deduplicar_ops(df_unido)
        if not df_limpio.empty:
            st.session_state["cartera_df_ops"] = df_limpio
            hubo_cambios = True

    if not df_divs_comb.empty:
        df_d_limpio = finalizar_y_deduplicar_divs(df_divs_comb)
        if combinar_con_existente and isinstance(st.session_state.get("cartera_df_divs_broker"), pd.DataFrame) and not st.session_state["cartera_df_divs_broker"].empty:
            df_d_limpio = finalizar_y_deduplicar_divs(pd.concat([st.session_state["cartera_df_divs_broker"], df_d_limpio], ignore_index=True))
        st.session_state["cartera_df_divs_broker"] = df_d_limpio
        hubo_cambios = True
    elif not combinar_con_existente and hubo_cambios:
        st.session_state["cartera_df_divs_broker"] = pd.DataFrame()

    return hubo_cambios


# ==========================================
# SI NO HAY CARTERA CARGADA EN MEMORIA, PANTALLA LIMPIA DE IMPORTACIÓN
# ==========================================
df_ops_mem = st.session_state.get("cartera_df_ops")
if not isinstance(df_ops_mem, pd.DataFrame) or df_ops_mem.empty:
    st.markdown(f"<h2 style='margin-bottom:4px;'>📊 {obj.get('nombre_cartera', 'Mi cartera DGI')}</h2>", unsafe_allow_html=True)
    st.caption("Privacidad garantizada: tus archivos se procesan solo en memoria temporal y se comparten automáticamente con la pestaña Cartera.")

    st.markdown("<div class='dash-card'>", unsafe_allow_html=True)
    st.markdown("#### 📂 Carga tus operaciones para ver el Dashboard")
    st.caption("Si ya subiste tus archivos en la pestaña **Cartera**, aparecerán aquí automáticamente. También puedes subir uno o varios archivos de cualquier bróker directamente:")
    archivos_init = st.file_uploader(
        "Sube historiales de tus brókers (CSV, XLSX, XLS u ODS)",
        type=["csv", "xlsx", "xls", "xlsm", "ods"],
        accept_multiple_files=True,
        key="dash_uploader_init",
    )
    if archivos_init:
        if procesar_archivos_subidos(archivos_init, combinar_con_existente=False):
            st.rerun()

    with st.expander("📝 O pegar operaciones en texto (CSV / Excel)", expanded=False):
        txt_init = st.text_area(
            "Pega aquí tus operaciones:",
            height=120,
            placeholder="Fecha,Ticker,Operacion,Acciones,Precio\n2024-01-15,KO,Compra,20,59.80",
            key="dash_txt_init",
        )
        if st.button("Cargar operaciones", type="primary", key="btn_dash_txt_init") and txt_init.strip():
            try:
                df_raw_t = pd.read_csv(io.StringIO(txt_init.strip()), sep=None, engine="python", dtype=str)
                df_norm_t = normalizar_archivo_broker(df_raw_t, "Texto pegado", key_prefix="dash_txt_map")
                df_fin_t, _ = finalizar_y_deduplicar_ops(df_norm_t)
                if not df_fin_t.empty:
                    st.session_state["cartera_df_ops"] = df_fin_t
                    st.rerun()
            except Exception as e:
                st.error(f"No se pudo leer el texto: {e}")
    st.markdown("</div>", unsafe_allow_html=True)
    st.stop()


# ==========================================
# MOTOR DE DATOS DEL DASHBOARD (CACHEADO)
# ==========================================
df_ops = df_ops_mem.copy()
tickers_tuple = tuple(sorted(df_ops["Ticker"].unique().tolist()))
min_date_iso = df_ops["Fecha"].min().strftime("%Y-%m-%d")

with st.spinner("Actualizando cotizaciones, dividendos y comparativa de cartera..."):
    mercado = descargar_mercado_cartera(tickers_tuple, min_date_iso)
    res = calcular_metricas_dashboard(
        df_ops=df_ops,
        mercado=mercado,
        retencion_pct=float(st.session_state.get("cartera_retencion", 19.0)),
        divisa_base=obj.get("divisa_base", "EUR"),
        liquidez=0.0,
        doble_retencion=bool(obj.get("doble_retencion", True)),
        df_divs_broker=st.session_state.get("cartera_df_divs_broker"),
    )

if not res.get("ok"):
    st.error("No se pudieron descargar cotizaciones válidas para los tickers cargados.")
    st.stop()

sym = res["simbolo"]
ocultar = st.session_state["dash_ocultar_importes"]


CURR_SYM_MAP = {
    "EUR": "€",
    "USD": "$",
    "GBP": "£",
    "GBp": "£",
    "CHF": "CHF",
    "CAD": "C$",
    "DKK": "kr",
}


def fmt_dinero(val, signo=False):
    if ocultar:
        return f"•••••• {sym}"
    return fmt_es(val, 2, signo=signo, sufijo=f" {sym}")


def fmt_divisa(val, curr_code, signo=False):
    s_div = CURR_SYM_MAP.get(curr_code, curr_code)
    if ocultar:
        return f"•••••• {s_div}"
    return fmt_es(val, 2, signo=signo, sufijo=f" {s_div}")


def agregar_linea_bicolor_cero(fig: go.Figure, serie: pd.Series, nombre_hover: str):
    """Dibuja una curva de rentabilidad en verde sobre 0 % y en rojo bajo 0 % con corte exacto en y=0."""
    if serie.empty:
        return
    xs_orig = list(serie.index)
    ys_orig = [float(v) for v in serie.values]

    xs_int, y_pos, y_neg = [], [], []
    for i in range(len(xs_orig)):
        x_i, y_i = xs_orig[i], ys_orig[i]
        xs_int.append(x_i)
        y_pos.append(y_i if y_i >= 0.0 else None)
        y_neg.append(y_i if y_i <= 0.0 else None)
        if i + 1 < len(xs_orig):
            x_n, y_n = xs_orig[i + 1], ys_orig[i + 1]
            if (y_i > 0.0 and y_n < 0.0) or (y_i < 0.0 and y_n > 0.0):
                frac = abs(y_i) / (abs(y_i) + abs(y_n))
                x_c = x_i + (x_n - x_i) * frac
                xs_int.append(x_c)
                y_pos.append(0.0)
                y_neg.append(0.0)

    # Tramo positivo (>= 0 %): verde + relleno verde suave
    fig.add_trace(go.Scatter(
        x=xs_int, y=y_pos, mode="lines", name=nombre_hover,
        line=dict(color="#1fd655", width=2.2),
        fill="tozeroy", fillcolor="rgba(31, 214, 85, 0.13)",
        connectgaps=False, showlegend=False, hoverinfo="skip",
    ))
    # Tramo negativo (<= 0 %): rojo + relleno rojo suave
    fig.add_trace(go.Scatter(
        x=xs_int, y=y_neg, mode="lines", name=nombre_hover,
        line=dict(color="#ff5252", width=2.2),
        fill="tozeroy", fillcolor="rgba(255, 82, 82, 0.16)",
        connectgaps=False, showlegend=False, hoverinfo="skip",
    ))
    # Traza invisible sobre fechas reales para un hover limpio a 2 decimales sin duplicados
    ys_hover_txt = [fmt_es(v, 2, signo=True, sufijo=" %") for v in ys_orig]
    fig.add_trace(go.Scatter(
        x=xs_orig, y=[round(v, 2) for v in ys_orig], mode="lines", name=nombre_hover,
        line=dict(color="rgba(0,0,0,0)", width=0),
        showlegend=False,
        customdata=ys_hover_txt,
        hovertemplate=f"<b>{nombre_hover}</b>: %{{customdata}}<extra></extra>",
    ))


# ==========================================
# DIÁLOGO MODAL PARA IMPORTAR / SUMAR ARCHIVOS (NO SE CIERRA AL SUBIR)
# ==========================================
@st.dialog("📂 Importar o sumar archivos de bróker", width="large")
def mostrar_dialogo_importar():
    st.caption(
        "Sube uno o varios archivos (**CSV, XLSX, XLS, XLSM u ODS**). "
        "Si un archivo no trae dividendos (p. ej. compras apuntadas a mano), "
        "se calculan automáticamente desde Yahoo Finance sin perder los cobros reales de tus otros brókers."
    )
    arch_dlg = st.file_uploader(
        "Selecciona tus archivos (puedes arrastrar varios a la vez)",
        type=["csv", "xlsx", "xls", "xlsm", "ods"],
        accept_multiple_files=True,
        key="dash_dlg_uploader",
    )

    if arch_dlg:
        st.markdown("##### Vista previa detectada")
        alguna_valida = False
        for a_item in arch_dlg:
            try:
                _df_raw_p = leer_archivo_cartera(a_item)
                _df_n_p = normalizar_archivo_broker(_df_raw_p, etiqueta_origen=a_item.name, key_prefix="dlg_prev")
                _df_d_p = extraer_dividendos_broker(_df_raw_p)
                if not _df_n_p.empty:
                    alguna_valida = True
                    _tks_p = sorted(_df_n_p["Ticker"].unique().tolist())
                    _tks_s = ", ".join(_tks_p[:8]) + (f" (+{len(_tks_p) - 8})" if len(_tks_p) > 8 else "")
                    _div_msg = f" · {len(_df_d_p)} cobros div." if not _df_d_p.empty else " · sin dividendos (se calcularán automáticamente)"
                    st.success(f"✅ **{a_item.name}**: {len(_df_n_p)} operación(es) [{_tks_s}]{_div_msg}")
                elif not _df_d_p.empty:
                    alguna_valida = True
                    st.success(f"✅ **{a_item.name}**: {len(_df_d_p)} cobros de dividendos detectados")
                else:
                    st.warning(f"⚠️ **{a_item.name}**: leído pero no se detectaron filas válidas de Compra/Venta. Columnas: `{', '.join(list(_df_raw_p.columns)[:8])}`")
            except Exception as _e_p:
                st.error(f"❌ Error al leer **{a_item.name}**: {_e_p}")

        b_d1, b_d2 = st.columns(2)
        with b_d1:
            if st.button("➕ Sumar a mi cartera actual", type="primary", use_container_width=True, disabled=not alguna_valida, key="btn_dlg_sumar"):
                if procesar_archivos_subidos(arch_dlg, combinar_con_existente=True):
                    st.session_state["dash_import_toast"] = f"✅ Archivo(s) añadidos a tu cartera ({len(st.session_state['cartera_df_ops'])} operaciones totales)."
                    st.rerun()
        with b_d2:
            if st.button("🔄 Reemplazar toda la cartera", use_container_width=True, disabled=not alguna_valida, key="btn_dlg_reemp"):
                if procesar_archivos_subidos(arch_dlg, combinar_con_existente=False):
                    st.session_state["dash_import_toast"] = f"✅ Cartera actualizada ({len(st.session_state['cartera_df_ops'])} operaciones)."
                    st.rerun()


# ==========================================
# CABECERA SUPERIOR (TÍTULO + OJO PRIVACIDAD + AJUSTES + ARCHIVOS + "+ AÑADIR MOVIMIENTO")
# ==========================================
if st.session_state.get("dash_import_toast"):
    st.toast(st.session_state.pop("dash_import_toast"))

ult_f = res["ultima_fecha"]
fecha_cierre_txt = f"Precios al cierre del {ult_f.day} {MESES_ES_CORTO.get(ult_f.month, '')} · {res['divisa_base']}"

h_left, h_eye, h_cfg, h_files, h_add = st.columns([4.9, 0.55, 1.25, 1.35, 1.85], vertical_alignment="center")

with h_left:
    st.markdown(
        f"""
        <div style="margin-bottom: 2px;">
            <span style="font-size: 1.65rem; font-weight: 800; color: #ffffff; letter-spacing: -0.3px;">{obj.get('nombre_cartera', 'Mi cartera DGI')}</span>
        </div>
        <div style="font-size: 0.80rem; color: #9ea4ac; margin-bottom: 10px;">{fecha_cierre_txt}</div>
        """,
        unsafe_allow_html=True,
    )

with h_eye:
    if st.button("🙈" if ocultar else "👁️", help="Ocultar / mostrar importes", use_container_width=True):
        st.session_state["dash_ocultar_importes"] = not ocultar
        st.rerun()

with h_cfg:
    with st.popover("⚙️ Ajustes", use_container_width=True):
        st.markdown("##### Configuración")
        n_nombre = st.text_input("Nombre de la cartera", value=obj.get("nombre_cartera", "Mi cartera DGI"))
        c_div1, c_div2 = st.columns(2)
        with c_div1:
            n_divisa = st.selectbox("Divisa visual", ["EUR", "USD"], index=0 if obj.get("divisa_base", "EUR") == "EUR" else 1)
        with c_div2:
            n_ret = st.number_input("Retención destino (%)", value=float(st.session_state.get("cartera_retencion", 19.0)), step=0.5, min_value=0.0, max_value=50.0)
        n_doble = st.checkbox(
            "Aplicar doble retención por país (neto real en cuenta)",
            value=bool(obj.get("doble_retencion", True)),
            help="Aplica retención en origen por país (EE. UU. 15 %, Alemania 26,375 %, Francia 25 %, Dinamarca 27 %, España/UK 0 %) más la retención en destino (19 %). Desactívalo para ver neto tras recuperar en IRPF.",
        )

        if st.button("💾 Guardar ajustes", type="primary", use_container_width=True):
            nuevo_obj = obj.copy()
            nuevo_obj["nombre_cartera"] = n_nombre.strip() or "Mi cartera DGI"
            nuevo_obj["divisa_base"] = n_divisa
            nuevo_obj["doble_retencion"] = bool(n_doble)
            st.session_state["dash_objetivos"] = nuevo_obj
            st.session_state["cartera_retencion"] = float(n_ret)
            guardar_objetivos(nuevo_obj)
            st.rerun()

with h_files:
    if st.button("📂 Archivos", help="Sumar o importar archivos CSV / Excel / ODS", use_container_width=True, key="btn_open_import_dlg"):
        mostrar_dialogo_importar()

with h_add:
    with st.popover("＋ Añadir movimiento", type="primary", use_container_width=True):
        tab_man, tab_imp = st.tabs(["✍️ Manual", "📂 Subir bróker"])
        with tab_man:
            m_fecha = st.date_input("Fecha", value=date.today(), key="add_m_fecha")
            m_ticker = st.text_input("Ticker Yahoo (ej. KO, VIS.MC, RKT.L)", key="add_m_tk").strip().upper()
            mc1, mc2 = st.columns(2)
            with mc1:
                m_op = st.selectbox("Operación", ["Compra", "Venta"], key="add_m_op")
            with mc2:
                m_acc = st.number_input("Acciones", min_value=0.0001, value=1.0, step=1.0, key="add_m_acc")
            m_prec = st.number_input("Precio unitario (divisa acción)", min_value=0.0001, value=50.0, step=1.0, key="add_m_prec")
            if st.button("Añadir a la cartera", type="primary", use_container_width=True, key="btn_add_man"):
                if m_ticker:
                    nueva_fila = pd.DataFrame([{
                        "Fecha": pd.Timestamp(m_fecha),
                        "Ticker": m_ticker,
                        "Operacion": m_op,
                        "Acciones": float(m_acc),
                        "Precio": float(m_prec),
                    }])
                    df_unido, _ = finalizar_y_deduplicar_ops(pd.concat([st.session_state["cartera_df_ops"], nueva_fila], ignore_index=True))
                    st.session_state["cartera_df_ops"] = df_unido
                    st.rerun()
                else:
                    st.warning("Introduce un ticker válido.")
        with tab_imp:
            st.caption("Abre el importador para subir y sumar archivos de otros brókers (CSV, XLSX, XLS, ODS) con vista previa:")
            if st.button("📂 Abrir importador de archivos", type="primary", use_container_width=True, key="btn_pop_open_dlg"):
                mostrar_dialogo_importar()

# Aviso discreto si algún ticker/ISIN no tuvo datos en Yahoo
if res["omitidos"]:
    st.warning(
        f"⚠️ Sin cotización en Yahoo Finance para: **{', '.join(res['omitidos'])}** (omitidos del cálculo)."
    )

# Sub-navegación limpia estilo menú lateral de la captura
vista_activa = st.segmented_control(
    "Sección",
    ["Dashboard", "Cartera", "Dividendos", "Análisis", "IRPF"],
    default="Dashboard",
    label_visibility="collapsed",
    key="dash_vista_nav",
)
if vista_activa is None:
    vista_activa = "Dashboard"

# ==========================================
# VISTA 1: DASHBOARD PRINCIPAL (RÉPLICA DE LA CAPTURA)
# ==========================================
if vista_activa == "Dashboard":
    # Estado de toggles del gráfico inferior (para sincronizar "Con dividendos" / "Sin dividendos")
    modo_div = st.session_state.get("dash_modo_div", "Con dividendos")
    rent_hero = res["rent_inicio_con_div"] if modo_div == "Con dividendos" else res["rent_inicio_sin_div"]
    sub_hero_rent = f"{modo_div} · desde el inicio"

    # --- FILA 1: HERO CARD (IZQUIERDA) + OBJETIVOS (DERECHA) ---
    col_hero, col_goals = st.columns([1.82, 1.0], gap="medium")

    with col_hero:
        col_val = "#1fd655"
        col_hoy = "#1fd655" if res["cambio_hoy_abs"] >= 0 else "#ff5252"
        col_rent = "#1fd655" if rent_hero >= 0 else "#ff5252"
        st.markdown(f"""
        <div class="dash-card">
            <div class="hero-grid">
                <div class="hero-col">
                    <div class="hero-label">VALOR CARTERA</div>
                    <div class="hero-big" style="color: {col_val};">{fmt_dinero(res['valor_cartera'])}</div>
                    <div class="hero-sub" style="color: {col_hoy};">
                        Hoy {fmt_dinero(res['cambio_hoy_abs'], signo=True)} · {fmt_es(res['cambio_hoy_pct'], 2, signo=True, sufijo=' %')}
                    </div>
                </div>
                <div class="hero-col">
                    <div class="hero-label">RENTABILIDAD DE LA CARTERA <span style="opacity:0.65; font-size:0.85rem;" title="Retorno total acumulado sobre coste">ⓘ</span></div>
                    <div class="hero-big" style="color: {col_rent};">{fmt_es(rent_hero, 2, signo=True, sufijo=' %')}</div>
                    <div class="hero-sub" style="color: #c8cdd4;">{sub_hero_rent}</div>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

    with col_goals:
        st.markdown(
            f"""
            <div class="dash-card goal-card" style="justify-content: center; gap: 14px;">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <div>
                        <div class="hero-label" style="margin-bottom: 2px; font-size: 0.78rem;">CAPITAL INVERTIDO</div>
                        <div style="font-size: 1.48rem; font-weight: 800; color: #ffffff; line-height: 1.15; font-variant-numeric: tabular-nums;">{fmt_dinero(res['coste_activo'])}</div>
                    </div>
                    <div style="text-align:right; color:#9ea4ac; font-size:0.78rem;">Coste medio<br>en cartera</div>
                </div>
                <div style="height:1px; background: rgba(255,255,255,0.08);"></div>
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <div>
                        <div class="hero-label" style="margin-bottom: 2px; font-size: 0.78rem;">DIVIDENDO MEDIO MENSUAL</div>
                        <div style="font-size: 1.48rem; font-weight: 800; color: #1fd655; line-height: 1.15; font-variant-numeric: tabular-nums;">{fmt_dinero(res['div_mensual_neto'])}<span style="font-size:0.88rem; font-weight:600; color:#9ea4ac;"> /mes</span></div>
                    </div>
                    <div style="text-align:right; color:#9ea4ac; font-size:0.78rem;">Anual neto<br><b style="color:#d7dce2;">{fmt_dinero(res['div_anual_neto_proy'])}</b></div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)

    # --- FILA 2 & 3: 8 MINI-TARJETAS KPI (2 FILAS x 4 COLUMNAS, SIN LIQUIDEZ) ---
    def render_kpi_card(icon_key: str, label: str, val_html: str, val_color: str = "#ffffff", icon_variant: str = "green", info_tip: str = ""):
        tip_html = f'<span class="info-tip">ⓘ<span class="tip-box">{info_tip}</span></span>' if info_tip else ""
        icon_cls = "kpi-icon-green" if icon_variant == "green" else "kpi-icon-red"
        return (
            f'<div class="kpi-mini">'
            f'<div class="kpi-icon {icon_cls}">{SVG_ICONS[icon_key]}</div>'
            f'<div class="kpi-text">'
            f'<div class="kpi-label">{label}{tip_html}</div>'
            f'<div class="kpi-val" style="color: {val_color};">{val_html}</div>'
            f'</div>'
            f'</div>'
        )

    retorno_total_neto = res["ganancias_latentes"] + res["pg_ventas"] + res["dividendos_totales"]

    r2_c1, r2_c2, r2_c3, r2_c4 = st.columns(4, gap="small")
    with r2_c1:
        es_pos_lat = res["ganancias_latentes"] >= 0
        st.markdown(render_kpi_card(
            "trend", "Ganancias latentes",
            fmt_dinero(res["ganancias_latentes"], signo=True),
            "#1fd655" if es_pos_lat else "#ff5252",
            "green" if es_pos_lat else "red",
        ), unsafe_allow_html=True)
    with r2_c2:
        es_pos_v = res["pg_ventas"] >= 0
        st.markdown(render_kpi_card(
            "sales", "P/G de ventas",
            fmt_dinero(res["pg_ventas"], signo=True),
            "#1fd655" if es_pos_v else "#ff5252",
            "green" if es_pos_v else "red",
        ), unsafe_allow_html=True)
    with r2_c3:
        st.markdown(render_kpi_card(
            "coins", "Dividendos totales",
            fmt_dinero(res["dividendos_totales"]),
            "#1fd655", "green",
        ), unsafe_allow_html=True)
    with r2_c4:
        es_pos_rt = retorno_total_neto >= 0
        st.markdown(render_kpi_card(
            "wallet", "Retorno total neto",
            fmt_dinero(retorno_total_neto, signo=True),
            "#1fd655" if es_pos_rt else "#ff5252",
            "green" if es_pos_rt else "red",
            info_tip="Ganancias latentes + P/G de ventas + Dividendos netos cobrados",
        ), unsafe_allow_html=True)

    anio_act = datetime.now().year
    r3_c1, r3_c2, r3_c3, r3_c4 = st.columns(4, gap="small")
    with r3_c1:
        # Mostrar dividendos netos del año actual (cobrados YTD; si es principio de año y aún es 0, mostrar estimado anual)
        val_div_anio = res["dividendos_anio_actual"] if res["dividendos_anio_actual"] > 0 else res["div_anual_neto_proy"]
        st.markdown(render_kpi_card(
            "calendar", f"Dividendos {anio_act}",
            fmt_dinero(val_div_anio),
            "#1fd655", "green",
        ), unsafe_allow_html=True)
    with r3_c2:
        st.markdown(render_kpi_card(
            "percent", "Yield on cost",
            fmt_es(res["yoc_neto"], 2, sufijo=" %"),
            "#ffffff", "green",
            info_tip=f"YoC neto tras retención (Bruto: {fmt_es(res['yoc_bruto'], 2, sufijo=' %')})",
        ), unsafe_allow_html=True)
    with r3_c3:
        st.markdown(render_kpi_card(
            "gauge", "Yield actual",
            fmt_es(res["yield_neto"], 2, sufijo=" %"),
            "#ffffff", "green",
            info_tip=f"Yield de mercado neto (Bruto: {fmt_es(res['yield_bruto'], 2, sufijo=' %')})",
        ), unsafe_allow_html=True)
    with r3_c4:
        st.markdown(render_kpi_card(
            "layers", "Posiciones",
            f"{res['num_posiciones']}",
            "#ffffff", "green",
        ), unsafe_allow_html=True)

    st.markdown("<div style='height: 6px;'></div>", unsafe_allow_html=True)

    # --- FILA 4: GRÁFICO DE RENTABILIDAD DE LA CARTERA VS BENCHMARK ---
    with st.container(border=True):
        # Fila superior del gráfico: título/leyenda + toggle Con/Sin dividendos
        gc_left, gc_div = st.columns([3.5, 1.5], vertical_alignment="center")
        with gc_div:
            modo_div_sel = st.segmented_control(
                "Dividendos",
                ["Sin dividendos", "Con dividendos"],
                default="Con dividendos",
                label_visibility="collapsed",
                key="dash_modo_div",
            ) or "Con dividendos"

        # Fila 1 de controles: rango temporal a ancho completo (sin saltos de línea)
        periodos = ["30 días", "Mes en curso", "2M", "3M", "6M", "Año en curso", "12M", "2A", "3A", "5A", "Desde el inicio"]
        per_sel = st.segmented_control(
            "Periodo",
            periodos,
            default="Año en curso",
            label_visibility="collapsed",
            key="dash_periodo_sel",
        ) or "Año en curso"

        df_twr_full = res["df_twr"]
        fecha_fin_full = df_twr_full.index.max()
        fecha_min_full = df_twr_full.index.min()
        anios_disp_g = [str(y) for y in range(int(fecha_fin_full.year), int(fecha_min_full.year) - 1, -1)]
        anios_con_compras = [
            str(int(y))
            for y in sorted(
                df_ops[df_ops["Operacion"] == "Compra"]["Fecha"].dt.year.dropna().unique(),
                reverse=True,
            )
        ]

        # Fila 2 de controles: índice + año concreto (ventana) + compras por año / añadas (independiente)
        gc_bench, gc_yr, gc_scope = st.columns([2.05, 0.95, 1.55], vertical_alignment="bottom")
        with gc_bench:
            bench_sel_raw = st.segmented_control(
                "Comparar con índice",
                ["Sin índice", "MSCI World", "S&P 500", "STOXX 600", "IBEX 35"],
                default="S&P 500",
                key="dash_bench_sel",
            )
            bench_sel = bench_sel_raw if bench_sel_raw else "Sin índice"
        with gc_yr:
            anio_sel_str = st.selectbox(
                "📅 Año a analizar",
                ["— (Usar periodo)"] + anios_disp_g,
                index=0,
                key="dash_anio_concreto",
                help="Elige un año natural concreto (1 ene – 31 dic) o déjalo en 'Usar periodo' para usar los botones de arriba (Año en curso, 12M, 3A, Desde el inicio...).",
            )
        es_anio_concreto = (anio_sel_str != "— (Usar periodo)")
        with gc_scope:
            anadas_sel = st.multiselect(
                "🎯 Compras de qué año(s)",
                options=anios_con_compras,
                default=[],
                placeholder="Toda la cartera",
                key="dash_anadas_sel",
                help="Déjalo vacío para ver toda la cartera, o selecciona uno o varios años de compra (ej. 2024, 2025, 2026) para ver cómo rinden esas compras en el periodo o año elegido.",
            )

        incluir_div_d = (modo_div_sel == "Con dividendos")

        def _calc_ret_ventana(df_base_s: pd.DataFrame, f_ini_w: pd.Timestamp, f_fin_w: pd.Timestamp, f_min_base: pd.Timestamp, inc_div: bool) -> tuple[pd.Series, pd.DataFrame]:
            df_w = df_base_s[(df_base_s.index >= f_ini_w) & (df_base_s.index <= f_fin_w)].copy()
            if df_w.empty:
                return pd.Series(dtype=float), df_w
            if "coste" in df_w.columns and "div_net_acum" in df_w.columns:
                if f_ini_w <= f_min_base:
                    coste_ref_w = df_w["coste"].where(df_w["coste"] > 1e-6, df_w["compras"].cumsum())
                    coste_ref_w = coste_ref_w.replace(0.0, np.nan).ffill()
                    gan_w = (df_w["valor"] - df_w["coste"]) + df_w["pg_ventas"]
                    if inc_div:
                        gan_w = gan_w + df_w["div_net_acum"]
                    r_w = ((gan_w / coste_ref_w) * 100.0).replace([np.inf, -np.inf], np.nan).fillna(0.0)
                else:
                    v0_w = float(df_w["valor"].iloc[0])
                    fc_w = df_w["compras"].copy()
                    fv_w = df_w["ventas"].copy()
                    fd_w = df_w["div_net"].copy()
                    fc_w.iloc[0] = 0.0
                    fv_w.iloc[0] = 0.0
                    fd_w.iloc[0] = 0.0
                    cap_w = v0_w + fc_w.cumsum()
                    gan_p_w = (df_w["valor"] - v0_w) - (fc_w.cumsum() - fv_w.cumsum())
                    if inc_div:
                        gan_p_w = gan_p_w + fd_w.cumsum()
                    r_w = ((gan_p_w / cap_w.replace(0.0, np.nan)) * 100.0).replace([np.inf, -np.inf], np.nan).fillna(0.0)
            else:
                col_rw = "r_con_div" if inc_div else "r_sin_div"
                r_w = ((1.0 + df_w[col_rw]).cumprod() - 1.0) * 100.0
                if len(r_w) > 0 and f_ini_w > f_min_base:
                    b0_w = 1.0 + (r_w.iloc[0] / 100.0)
                    r_w = (((1.0 + r_w / 100.0) / b0_w) - 1.0) * 100.0
            return r_w, df_w

        # 1) Determinar la serie base (Toda la cartera vs Añadas seleccionadas)
        usa_anadas = len(anadas_sel) > 0
        anadas_ord_str = ", ".join(sorted(anadas_sel))
        sin_datos_ventana = False
        msg_sin_datos = ""
        sub_filtro_txt = ""

        if usa_anadas:
            anadas_ints = [int(y) for y in anadas_sel]
            df_ops_an = df_ops[(df_ops["Fecha"].dt.year.isin(anadas_ints)) & (df_ops["Operacion"] == "Compra")].copy()
            if df_ops_an.empty:
                df_base_graf = pd.DataFrame()
                f_min_base = fecha_min_full
                f_fin_base = fecha_fin_full
                sin_datos_ventana = True
                msg_sin_datos = f"No se encontraron compras en {anadas_ord_str}."
            else:
                res_an = calcular_metricas_dashboard(
                    df_ops=df_ops_an,
                    mercado=mercado,
                    retencion_pct=float(st.session_state.get("cartera_retencion", 19.0)),
                    divisa_base=res["divisa_base"],
                    liquidez=0.0,
                    doble_retencion=bool(obj.get("doble_retencion", True)),
                    df_divs_broker=None,
                )
                if res_an.get("ok"):
                    df_base_graf = res_an["df_twr"]
                    f_min_base = df_base_graf.index.min()
                    f_fin_base = df_base_graf.index.max()
                    sub_filtro_txt = (
                        f"Mostrando solo compras de **{anadas_ord_str}**: "
                        f"{len(df_ops_an)} operaciones en {int(df_ops_an['Ticker'].nunique())} empresas "
                        f"({fmt_dinero(float(res_an['coste_activo']))} invertidos)."
                    )
                else:
                    df_base_graf = pd.DataFrame()
                    f_min_base = fecha_min_full
                    f_fin_base = fecha_fin_full
                    sin_datos_ventana = True
                    msg_sin_datos = f"Sin datos históricos suficientes para las compras de {anadas_ord_str}."
            etiqueta_curva = f"Compras {anadas_ord_str}"
            titulo_graf = f"RENTABILIDAD · COMPRAS {anadas_ord_str}"
        else:
            df_base_graf = df_twr_full
            f_min_base = fecha_min_full
            f_fin_base = fecha_fin_full
            etiqueta_curva = "Tu cartera"
            titulo_graf = "RENTABILIDAD DE LA CARTERA"

        # 2) Determinar la ventana temporal (Año concreto o botones de Periodo)
        if es_anio_concreto:
            yr_num = int(anio_sel_str)
            f_win_ini_req = pd.Timestamp(year=yr_num, month=1, day=1)
            f_win_fin_req = min(pd.Timestamp(year=yr_num, month=12, day=31), f_fin_base)
            titulo_graf = f"{titulo_graf} ({yr_num})"
            if not usa_anadas:
                sub_filtro_txt = f"Evolución de toda la cartera durante el ejercicio **{yr_num}**."
        else:
            f_win_fin_req = f_fin_base
            if per_sel == "30 días":
                f_win_ini_req = f_fin_base - pd.Timedelta(days=30)
            elif per_sel == "Mes en curso":
                f_win_ini_req = pd.Timestamp(year=f_fin_base.year, month=f_fin_base.month, day=1)
            elif per_sel == "2M":
                f_win_ini_req = f_fin_base - pd.DateOffset(months=2)
            elif per_sel == "3M":
                f_win_ini_req = f_fin_base - pd.DateOffset(months=3)
            elif per_sel == "6M":
                f_win_ini_req = f_fin_base - pd.DateOffset(months=6)
            elif per_sel == "Año en curso":
                f_win_ini_req = pd.Timestamp(year=f_fin_base.year, month=1, day=1)
            elif per_sel == "12M":
                f_win_ini_req = f_fin_base - pd.DateOffset(years=1)
            elif per_sel == "2A":
                f_win_ini_req = f_fin_base - pd.DateOffset(years=2)
            elif per_sel == "3A":
                f_win_ini_req = f_fin_base - pd.DateOffset(years=3)
            elif per_sel == "5A":
                f_win_ini_req = f_fin_base - pd.DateOffset(years=5)
            else:
                f_win_ini_req = f_min_base

        # 3) Recortar la serie a la ventana elegida
        fecha_ini = max(f_win_ini_req, f_min_base)
        fecha_fin_w = f_win_fin_req
        if not sin_datos_ventana and not df_base_graf.empty and fecha_ini <= fecha_fin_w:
            ret_serie, df_win = _calc_ret_ventana(df_base_graf, fecha_ini, fecha_fin_w, f_min_base, incluir_div_d)
            if df_win.empty:
                sin_datos_ventana = True
                msg_sin_datos = f"Las compras de **{anadas_ord_str}** todavía no existían en el periodo seleccionado."
        else:
            ret_serie = pd.Series(dtype=float)
            df_win = pd.DataFrame()
            sin_datos_ventana = True
            if not msg_sin_datos:
                msg_sin_datos = f"Las compras de **{anadas_ord_str}** todavía no existían en **{anio_sel_str if es_anio_concreto else per_sel}**."

        rent_periodo = float(ret_serie.iloc[-1]) if len(ret_serie) > 0 else 0.0

        # Benchmark alineado a la misma ventana temporal, misma divisa (EUR/USD) y mismo criterio de dividendos
        mostrar_bench = (bench_sel != "Sin índice") and (not sin_datos_ventana) and (not df_win.empty)
        bench_ret = pd.Series(dtype=float)
        rent_bench = 0.0
        if mostrar_bench:
            s_bench_raw = descargar_benchmark(
                bench_sel,
                fecha_ini.strftime("%Y-%m-%d"),
                divisa_base=res["divisa_base"],
                con_dividendos=incluir_div_d,
            )
            if not s_bench_raw.empty:
                s_b_al = s_bench_raw.reindex(df_win.index).ffill().bfill()
                if not s_b_al.empty and float(s_b_al.iloc[0]) > 0:
                    bench_ret = ((s_b_al / float(s_b_al.iloc[0])) - 1.0) * 100.0
                    rent_bench = float(bench_ret.iloc[-1])

        col_rp = "#1fd655" if rent_periodo >= 0 else "#ff5252"
        col_rb = "#1fd655" if rent_bench >= 0 else "#ff5252"
        bench_label = f"{bench_sel} ({res['divisa_base']})"
        leyenda_bench_html = (
            f'<span><span style="color:#9ea4ac;">━━</span> <span style="color:#d7dce2;">{bench_label}</span> '
            f'<span style="color:{col_rb};">{fmt_es(rent_bench, 2, signo=True, sufijo=" %")}</span></span>'
            if (mostrar_bench and not bench_ret.empty) else ""
        )

        with gc_left:
            html_chart_hdr = (
                '<div class="chart-header">'
                '<div>'
                f'<div class="chart-title">{titulo_graf} <span style="opacity:0.65;" title="Rentabilidad real sobre tu capital invertido.">ⓘ</span></div>'
                f'<div class="chart-big-pct" style="color: {col_rp};">{("—" if sin_datos_ventana else fmt_es(rent_periodo, 2, signo=True, sufijo=" %"))}</div>'
                '</div>'
                '<div class="chart-legend-inline">'
                f'<span><span style="color:{col_rp};">━━</span> <span style="color:#d7dce2;">{etiqueta_curva}</span> <span style="color:{col_rp};">{("—" if sin_datos_ventana else fmt_es(rent_periodo, 2, signo=True, sufijo=" %"))}</span></span>'
                f'{leyenda_bench_html}'
                '</div>'
                '</div>'
            )
            st.markdown(html_chart_hdr, unsafe_allow_html=True)

        if sin_datos_ventana:
            st.info(msg_sin_datos)
        else:
            if sub_filtro_txt:
                st.caption(f"🎯 {sub_filtro_txt}")

            # Gráfico Plotly fiel al estilo de la captura
            fig_perf = go.Figure()

            # Línea de referencia 0%
            fig_perf.add_hline(y=0, line_color="rgba(255,255,255,0.14)", line_width=1)

            # Tu cartera / Añada (verde por encima de 0 %, rojo por debajo de 0 %)
            agregar_linea_bicolor_cero(fig_perf, ret_serie, etiqueta_curva)

            # Benchmark (línea gris fina)
            if not bench_ret.empty:
                bench_vals_r = [round(float(v), 2) for v in bench_ret.values]
                bench_txt_h = [fmt_es(v, 2, signo=True, sufijo=" %") for v in bench_vals_r]
                fig_perf.add_trace(go.Scatter(
                    x=bench_ret.index,
                    y=bench_vals_r,
                    mode="lines",
                    name=bench_label,
                    line=dict(color="#9aa0a8", width=1.4),
                    customdata=bench_txt_h,
                    hovertemplate=f"<b>{bench_label}</b>: %{{customdata}}<extra></extra>",
                ))

            fig_perf.update_layout(
                template="plotly_dark",
                height=330,
                margin=dict(l=6, r=14, t=12, b=8),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                showlegend=False,
                hovermode="x unified",
                xaxis=dict(
                    showgrid=False,
                    zeroline=False,
                    tickfont=dict(color="#9ea4ac", size=11),
                ),
                yaxis=dict(
                    showgrid=True,
                    gridcolor="rgba(255,255,255,0.06)",
                    zeroline=False,
                    ticksuffix=" %",
                    hoverformat=".2f",
                    tickfont=dict(color="#c8cdd4", size=11),
                ),
            )
            st.plotly_chart(fig_perf, use_container_width=True, config={"displayModeBar": False})
            if mostrar_bench:
                _map_idx_pie = {
                    "S&P 500": "S&P 500 Total Return" if modo_div_sel == "Con dividendos" else "S&P 500 (^GSPC)",
                    "MSCI World": "iShares MSCI World (URTH/IWDA)",
                    "STOXX 600": "STOXX Europe 600 Total Return (EXSA.DE)" if modo_div_sel == "Con dividendos" else "STOXX Europe 600 (^STOXX)",
                    "IBEX 35": "IBEX 35 Total Return (BBVAI.MC)" if modo_div_sel == "Con dividendos" else "IBEX 35 (^IBEX)",
                }
                nombre_idx_pie = _map_idx_pie.get(bench_sel, bench_sel)
                st.markdown(
                    f"<div style='color:#9ea4ac; font-size:0.76rem; margin-top:-6px;'>Índice: {nombre_idx_pie}, {modo_div_sel.lower()}, en {res['divisa_base']}.</div>",
                    unsafe_allow_html=True,
                )

        # Tabla desplegable año a año: evolución de toda la cartera + calidad de cada añada de compras
        with st.expander(f"📅 Resumen año a año ({modo_div_sel.lower()}) — evolución de la cartera y añadas", expanded=False):
            _rows_anual = []
            for _yr_s in anios_disp_g:
                _y = int(_yr_s)
                _fi = max(pd.Timestamp(year=_y, month=1, day=1), fecha_min_full)
                _ff = min(pd.Timestamp(year=_y, month=12, day=31), fecha_fin_full)
                _rs_all, _ = _calc_ret_ventana(df_twr_full, _fi, _ff, fecha_min_full, incluir_div_d)
                _ret_cartera_y = float(_rs_all.iloc[-1]) if len(_rs_all) > 0 else 0.0

                _ops_y = df_ops[(df_ops["Fecha"].dt.year == _y) & (df_ops["Operacion"] == "Compra")].copy()
                if not _ops_y.empty:
                    _res_y = calcular_metricas_dashboard(
                        df_ops=_ops_y,
                        mercado=mercado,
                        retencion_pct=float(st.session_state.get("cartera_retencion", 19.0)),
                        divisa_base=res["divisa_base"],
                        liquidez=0.0,
                        doble_retencion=bool(obj.get("doble_retencion", True)),
                        df_divs_broker=None,
                    )
                    if _res_y.get("ok"):
                        _tw_y = _res_y["df_twr"]
                        _fm_y = _tw_y.index.min()
                        _rs_an_y, _ = _calc_ret_ventana(_tw_y, _fm_y, _ff, _fm_y, incluir_div_d)
                        _rs_an_hoy, _ = _calc_ret_ventana(_tw_y, _fm_y, _tw_y.index.max(), _fm_y, incluir_div_d)
                        _txt_ops = f"{len(_ops_y)} ({int(_ops_y['Ticker'].nunique())} emp.)"
                        _txt_inv = fmt_dinero(float(_res_y["coste_activo"]))
                        _txt_an_y = fmt_es(float(_rs_an_y.iloc[-1]), 2, signo=True, sufijo=" %") if len(_rs_an_y) > 0 else "—"
                        _txt_an_h = fmt_es(float(_rs_an_hoy.iloc[-1]), 2, signo=True, sufijo=" %") if len(_rs_an_hoy) > 0 else "—"
                    else:
                        _txt_ops, _txt_inv, _txt_an_y, _txt_an_h = "—", "—", "—", "—"
                else:
                    _txt_ops, _txt_inv, _txt_an_y, _txt_an_h = "Sin compras", "—", "—", "—"

                _rows_anual.append({
                    "Año": _yr_s,
                    "Toda la cartera (año)": fmt_es(_ret_cartera_y, 2, signo=True, sufijo=" %"),
                    "Compras ese año": _txt_ops,
                    "Invertido ese año": _txt_inv,
                    "Añada (ese año)": _txt_an_y,
                    "Añada (hasta hoy)": _txt_an_h,
                })

            _df_an_show = pd.DataFrame(_rows_anual)

            def _col_an_pct(v):
                if isinstance(v, str) and v.startswith("+"):
                    return "color: #1fd655; font-weight: 700;"
                if isinstance(v, str) and v.startswith("-"):
                    return "color: #ff5252; font-weight: 700;"
                return "color: #9ea4ac;"

            _sty_an = _df_an_show.style
            _cols_p_an = ["Toda la cartera (año)", "Añada (ese año)", "Añada (hasta hoy)"]
            _sty_an = _sty_an.map(_col_an_pct, subset=_cols_p_an) if hasattr(_sty_an, "map") else _sty_an.applymap(_col_an_pct, subset=_cols_p_an)
            st.dataframe(_sty_an, use_container_width=True, hide_index=True, height=min(360, 42 + len(_df_an_show) * 35))
            st.caption("Compara cómo rindió tu cartera cada año natural y cómo evolucionan las compras de cada añada (tanto en su propio año como acumuladas hasta hoy).")

    # --- FILA 5: MAPA DE CALOR (TREEMAP) DE POSICIONES (TOTAL / HOY) ---
    df_pos_map = res["posiciones_df"]
    if not df_pos_map.empty:
        st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)
        with st.container(border=True):
            pm_left, pm_right = st.columns([5.5, 1.3], vertical_alignment="center")
            with pm_left:
                st.markdown("<div class='chart-title' style='margin-top:4px;'>POSICIONES</div>", unsafe_allow_html=True)
            with pm_right:
                modo_pos = st.segmented_control(
                    "Modo posiciones",
                    ["Total", "Hoy"],
                    default="Total",
                    label_visibility="collapsed",
                    key="dash_pos_treemap_modo",
                ) or "Total"

            def _color_treemap(val_pct: float, modo: str) -> str:
                def _lerp_rgb(c1, c2, t):
                    t = min(max(t, 0.0), 1.0)
                    r = int(round(c1[0] + (c2[0] - c1[0]) * t))
                    g = int(round(c1[1] + (c2[1] - c1[1]) * t))
                    b = int(round(c1[2] + (c2[2] - c1[2]) * t))
                    return f"rgb({r},{g},{b})"

                if modo == "Hoy":
                    max_pos, max_neg = 2.5, 2.5
                else:
                    max_pos, max_neg = 35.0, 25.0

                if val_pct >= 0:
                    t = min(val_pct / max_pos, 1.0)
                    # Verde apagado suave -> verde brillante (igual a la captura)
                    return _lerp_rgb((42, 114, 58), (0, 184, 42), t)
                else:
                    t = min(abs(val_pct) / max_neg, 1.0)
                    # Rojo apagado -> rojo coral intenso (igual a la captura)
                    return _lerp_rgb((168, 86, 82), (255, 82, 82), t)

            col_metrica = "Ganancia %" if modo_pos == "Total" else "Hoy %"
            df_tm = df_pos_map[df_pos_map["Valor"] > 0].copy()

            labels_tm = df_tm["Ticker"].tolist()
            parents_tm = [""] * len(df_tm)
            values_tm = df_tm["Valor"].tolist()
            colors_tm = [_color_treemap(float(v), modo_pos) for v in df_tm[col_metrica]]

            text_tm = []
            custom_tm = []
            for _, r in df_tm.iterrows():
                val_m = float(r[col_metrica])
                peso_s = fmt_es(r["Peso %"], 1, sufijo=" %")
                met_s = fmt_es(val_m, 1, signo=True, sufijo=" %")
                pg_s = fmt_es(r["Ganancia %"], 2, signo=True, sufijo=" %")
                hoy_s = fmt_es(r["Hoy %"], 2, signo=True, sufijo=" %")
                pg_col = "#1fd655" if float(r["Ganancia %"]) >= 0 else "#ff5252"
                hoy_col = "#1fd655" if float(r["Hoy %"]) >= 0 else "#ff5252"

                text_tm.append(
                    f"<b>{r['Ticker']}</b><br>"
                    f"<span style='font-size:0.86em'>{met_s}</span><br>"
                    f"<span style='font-size:0.68em; opacity:0.82'>{peso_s}</span>"
                )
                custom_tm.append([
                    r["Ticker"],
                    r["Empresa"],
                    fmt_dinero(r["Valor"]),
                    peso_s,
                    pg_s,
                    pg_col,
                    hoy_s,
                    hoy_col,
                ])

            fig_tm = go.Figure(go.Treemap(
                labels=labels_tm,
                parents=parents_tm,
                values=values_tm,
                text=text_tm,
                textinfo="text",
                textposition="middle center",
                textfont=dict(color="#ffffff", size=17, family="sans-serif"),
                marker=dict(
                    colors=colors_tm,
                    line=dict(color="#242628", width=2),
                ),
                tiling=dict(packing="squarify", pad=2),
                customdata=custom_tm,
                hovertemplate=(
                    "<b>%{customdata[0]}</b><br>"
                    "<span style='color:#c8cdd4'>%{customdata[1]}</span><br><br>"
                    "Valor: <b>%{customdata[2]}</b><br>"
                    "Peso: <b>%{customdata[3]}</b><br>"
                    "P/G %: <b style='color:%{customdata[5]}'>%{customdata[4]}</b><br>"
                    "Hoy: <b style='color:%{customdata[7]}'>%{customdata[6]}</b>"
                    "<extra></extra>"
                ),
                hoverlabel=dict(
                    bgcolor="#232528",
                    bordercolor="rgba(255,255,255,0.20)",
                    font=dict(color="#ffffff", size=13),
                    align="left",
                ),
            ))
            fig_tm.update_layout(
                template="plotly_dark",
                height=440,
                margin=dict(l=2, r=2, t=6, b=2),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                uniformtext=dict(minsize=9, mode="hide"),
            )
            st.plotly_chart(fig_tm, use_container_width=True, config={"displayModeBar": False})

# ==========================================
# VISTA 2: CARTERA (TABLA CLICABLE + FICHA INDIVIDUAL DE EMPRESA)
# ==========================================
elif vista_activa == "Cartera":
    df_pos = res["posiciones_df"]
    df_cerr = res.get("cerradas_df", pd.DataFrame())
    grupos_guardados = obj.get("grupos", {}) if isinstance(obj.get("grupos"), dict) else {}

    def _fmt_cap_es(val):
        if val is None or pd.isna(val) or val <= 0:
            return "—"
        v = float(val)
        if v >= 1e12:
            return f"{fmt_es(v / 1e12, 2)} bill. {sym}"
        if v >= 1e9:
            return f"{fmt_es(v / 1e9, 2)} mil M {sym}"
        if v >= 1e6:
            return f"{fmt_es(v / 1e6, 1)} M {sym}"
        return fmt_dinero(v)

    ficha_tk = st.session_state.get("dash_ficha_ticker")

    # ------------------------------------------
    # SUBVISTA 2B: FICHA INDIVIDUAL DE LA EMPRESA
    # ------------------------------------------
    if ficha_tk:
        # Datos de posición (abierta o cerrada)
        fila_ab = df_pos[df_pos["Ticker"] == ficha_tk] if not df_pos.empty else pd.DataFrame()
        fila_ce = df_cerr[df_cerr["Ticker"] == ficha_tk] if not df_cerr.empty else pd.DataFrame()

        with st.spinner(f"Cargando ficha completa de {ficha_tk}..."):
            info_f = obtener_info_ficha_empresa(ficha_tk)
            ficha_calc = calcular_ficha_empresa(
                ticker=ficha_tk,
                df_ops=df_ops,
                mercado=mercado,
                retencion_pct=float(st.session_state.get("cartera_retencion", 19.0)),
                divisa_base=res["divisa_base"],
                doble_retencion=bool(obj.get("doble_retencion", True)),
                df_divs_broker=st.session_state.get("cartera_df_divs_broker"),
            )

        es_abierta = not fila_ab.empty
        r_ab = fila_ab.iloc[0] if es_abierta else None
        r_ce = fila_ce.iloc[0] if not fila_ce.empty else None

        nombre_emp = info_f["nombre"] if info_f.get("nombre") else (r_ab["Empresa"] if es_abierta else ficha_tk)
        fx_hoy_base = ficha_calc.get("fx_hoy_a_base", 1.0) if ficha_calc.get("ok") else 1.0
        _raw_curr_f = mercado.get("curr", {}).get(ficha_tk) or info_f.get("divisa") or res["divisa_base"]
        div_orig_f = "GBP" if _raw_curr_f == "GBp" else str(_raw_curr_f).upper()
        es_otra_divisa = (div_orig_f != res["divisa_base"])
        p_act_base = float(r_ab["Precio"]) if es_abierta else (float(info_f["precio_orig"] or 0.0) * fx_hoy_base)
        _hist_tk_f = mercado.get("hist", {}).get(ficha_tk, pd.Series(dtype=float))
        p_act_orig = (
            float(ficha_calc["precio_orig_actual"])
            if ficha_calc.get("ok") and ficha_calc.get("precio_orig_actual")
            else (
                float(r_ab["Precio Orig"])
                if (es_abierta and "Precio Orig" in r_ab and pd.notna(r_ab["Precio Orig"]))
                else (float(_hist_tk_f.iloc[-1]) if not _hist_tk_f.empty else float(info_f.get("precio_orig") or 0.0))
            )
        )
        hoy_pct_f = float(r_ab["Hoy %"]) if es_abierta else 0.0
        col_hoy_f = "#1fd655" if hoy_pct_f >= 0 else "#ff5252"

        # Barra superior de la ficha (igual a la captura)
        fb_back, fb_title, fb_price, fb_grp, fb_buy, fb_sell = st.columns([0.55, 3.6, 1.55, 1.35, 1.05, 1.05], vertical_alignment="center")
        with fb_back:
            if st.button("←", help="Volver a Cartera", use_container_width=True, key="btn_ficha_back"):
                st.session_state["dash_ficha_ticker"] = None
                st.rerun()
        with fb_title:
            meta_parts = [p for p in [info_f.get("sector"), info_f.get("pais"), info_f.get("divisa")] if p]
            exch_txt = f"<span class='ticker-pill' style='background:rgba(255,255,255,0.05); color:#c8cdd4;'>{info_f['exchange']}</span>" if info_f.get("exchange") else ""
            st.markdown(
                f"""
                <div style="font-size:1.55rem; font-weight:800; color:#ffffff; line-height:1.15;">{nombre_emp}</div>
                <div style="margin-top:4px; font-size:0.80rem; color:#9ea4ac;">
                    <span class="ticker-pill">{ficha_tk}</span>{exch_txt} {' · '.join(meta_parts)}
                </div>
                """,
                unsafe_allow_html=True,
            )
        with fb_price:
            sub_p_orig = (
                f'<span style="font-size:0.88rem; font-weight:600; color:#9ea4ac; margin-left:6px;">({fmt_divisa(p_act_orig, div_orig_f)})</span>'
                if (es_otra_divisa and p_act_orig > 0) else ""
            )
            st.markdown(
                f"""
                <div style="line-height:1.15;">
                    <div style="font-size:1.45rem; font-weight:800; color:#ffffff; font-variant-numeric:tabular-nums;">{fmt_dinero(p_act_base)}{sub_p_orig}</div>
                    <div style="font-size:0.82rem; font-weight:700; color:{col_hoy_f};">{fmt_es(hoy_pct_f, 2, signo=True, sufijo=' % hoy')}</div>
                    <div style="font-size:0.74rem; color:#9ea4ac;">Cierre del {ult_f.day} {MESES_ES_CORTO.get(ult_f.month, '')}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with fb_grp:
            opc_grupos = ["Sin grupo", "Núcleo", "Gasolina", "ETF", "Salida"]
            g_act = grupos_guardados.get(ficha_tk, "ETF" if info_f.get("quote_type") == "ETF" else "Sin grupo")
            idx_g = opc_grupos.index(g_act) if g_act in opc_grupos else 0
            g_nuevo = st.selectbox("Grupo", opc_grupos, index=idx_g, label_visibility="collapsed", key=f"sel_grp_{ficha_tk}")
            if g_nuevo != grupos_guardados.get(ficha_tk, "Sin grupo"):
                nuevos_g = dict(grupos_guardados)
                if g_nuevo == "Sin grupo":
                    nuevos_g.pop(ficha_tk, None)
                else:
                    nuevos_g[ficha_tk] = g_nuevo
                obj_upd = obj.copy()
                obj_upd["grupos"] = nuevos_g
                st.session_state["dash_objetivos"] = obj_upd
                guardar_objetivos(obj_upd)
        with fb_buy:
            with st.popover("＋ Ampliar", type="primary", use_container_width=True):
                st.markdown(f"##### Comprar {ficha_tk}")
                bf_f = st.date_input("Fecha", value=date.today(), key=f"amp_f_{ficha_tk}")
                bf_a = st.number_input("Acciones", min_value=0.0001, value=1.0, step=1.0, key=f"amp_a_{ficha_tk}")
                bf_p = st.number_input("Precio unitario (divisa acción)", min_value=0.0001, value=max(float(info_f.get("precio_orig") or 10.0), 0.01), step=1.0, key=f"amp_p_{ficha_tk}")
                if st.button("Registrar compra", type="primary", use_container_width=True, key=f"amp_ok_{ficha_tk}"):
                    nf = pd.DataFrame([{"Fecha": pd.Timestamp(bf_f), "Ticker": ficha_tk, "Operacion": "Compra", "Acciones": float(bf_a), "Precio": float(bf_p)}])
                    df_u, _ = finalizar_y_deduplicar_ops(pd.concat([st.session_state["cartera_df_ops"], nf], ignore_index=True))
                    st.session_state["cartera_df_ops"] = df_u
                    st.rerun()
        with fb_sell:
            with st.popover("− Vender", use_container_width=True):
                st.markdown(f"##### Vender {ficha_tk}")
                sf_f = st.date_input("Fecha", value=date.today(), key=f"ven_f_{ficha_tk}")
                sf_a = st.number_input("Acciones", min_value=0.0001, value=1.0, step=1.0, key=f"ven_a_{ficha_tk}")
                sf_p = st.number_input("Precio unitario (divisa acción)", min_value=0.0001, value=max(float(info_f.get("precio_orig") or 10.0), 0.01), step=1.0, key=f"ven_p_{ficha_tk}")
                if st.button("Registrar venta", type="primary", use_container_width=True, key=f"ven_ok_{ficha_tk}"):
                    nf = pd.DataFrame([{"Fecha": pd.Timestamp(sf_f), "Ticker": ficha_tk, "Operacion": "Venta", "Acciones": float(sf_a), "Precio": float(sf_p)}])
                    df_u, _ = finalizar_y_deduplicar_ops(pd.concat([st.session_state["cartera_df_ops"], nf], ignore_index=True))
                    st.session_state["cartera_df_ops"] = df_u
                    st.rerun()

        st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)

        # --- FILA 1 DE LA FICHA: RESUMEN (IZQUIERDA) + GRÁFICO RENTABILIDAD CON MARCAS DE COMPRA/VENTA (DERECHA) ---
        col_f_izq, col_f_der = st.columns([1.05, 1.38], gap="medium")

        val_pos = float(r_ab["Valor"]) if es_abierta else 0.0
        cost_pos = float(r_ab["Coste"]) if es_abierta else 0.0
        lat_pos = float(r_ab["Ganancia Latente"]) if es_abierta else 0.0
        lat_pct_pos = float(r_ab["Ganancia %"]) if es_abierta else 0.0
        pg_v_pos = float(r_ab["P/G Ventas"]) if es_abierta else (float(r_ce["P/G Ventas"]) if r_ce is not None else 0.0)
        divs_cob_pos = float(r_ab["Divs Cobrados"]) if es_abierta else (float(r_ce["Divs Cobrados"]) if r_ce is not None else 0.0)
        gan_tot_pos = lat_pos + pg_v_pos + divs_cob_pos
        pg_con_div_pct = (gan_tot_pos / cost_pos * 100.0) if cost_pos > 0 else 0.0
        acc_pos = float(r_ab["Acciones"]) if es_abierta else 0.0
        pmc_pos = float(r_ab["PMC"]) if es_abierta else 0.0
        # Calcular también el Precio Medio en divisa original (p. ej. USD) con respaldo directo sobre df_ops
        pmc_orig_pos = 0.0
        if es_abierta:
            if "PMC Orig" in r_ab and pd.notna(r_ab["PMC Orig"]) and float(r_ab["PMC Orig"]) > 0:
                pmc_orig_pos = float(r_ab["PMC Orig"])
            elif ficha_calc.get("ok") and float(ficha_calc.get("pmc_orig", 0.0)) > 0:
                pmc_orig_pos = float(ficha_calc["pmc_orig"])
            else:
                _df_tk_o = df_ops[df_ops["Ticker"] == ficha_tk].sort_values("Fecha")
                _sh_o, _cost_o = 0.0, 0.0
                for _, _ro_o in _df_tk_o.iterrows():
                    _a_o = float(_ro_o["Acciones"])
                    _p_o = float(_ro_o["Precio"])
                    if _raw_curr_f == "GBp" and p_act_orig > 0 and _p_o > p_act_orig * 20:
                        _p_o = _p_o / 100.0
                    if str(_ro_o["Operacion"]) == "Compra":
                        _sh_o += _a_o
                        _cost_o += _a_o * _p_o
                    elif str(_ro_o["Operacion"]) == "Venta" and _sh_o > 0:
                        _ae_o = min(_a_o, _sh_o)
                        _pmp_o = _cost_o / _sh_o
                        _sh_o -= _ae_o
                        _cost_o = max(0.0, _cost_o - _ae_o * _pmp_o)
                pmc_orig_pos = (_cost_o / _sh_o) if _sh_o > 0 else 0.0
        peso_pos = float(r_ab["Peso %"]) if es_abierta else 0.0
        renta_anual_pos = float(r_ab["Div Anual Neto"]) if es_abierta else 0.0
        dpa_pos = float(r_ab["DPA Anual"]) if es_abierta else (float(info_f.get("dpa_orig") or 0.0) * fx_hoy_base)
        _nf_f = max(1.0 - float(st.session_state.get("cartera_retencion", 19.0)) / 100.0, 0.01)
        yoc_pos = float(r_ab["YoC %"]) if es_abierta else 0.0
        yoc_bruto_pos = float(r_ab["YoC Bruto %"]) if (es_abierta and "YoC Bruto %" in r_ab) else (yoc_pos / _nf_f)
        yld_pos = float(r_ab["Yield %"]) if es_abierta else 0.0
        yld_bruto_pos = float(r_ab["Yield Bruto %"]) if (es_abierta and "Yield Bruto %" in r_ab) else (yld_pos / _nf_f)

        ex_div_dt = info_f.get("ex_div_dt")
        ex_div_str = f"{ex_div_dt.day} {MESES_ES_CORTO.get(ex_div_dt.month, '')} {ex_div_dt.year}" if ex_div_dt is not None else "—"
        per_str = fmt_es(info_f["per"], 1) if info_f.get("per") else "—"
        bpa_str = fmt_dinero(float(info_f["bpa"]) * fx_hoy_base) if info_f.get("bpa") is not None else "—"
        cap_str = _fmt_cap_es(float(info_f["market_cap"]) * fx_hoy_base) if info_f.get("market_cap") else "—"
        beta_str = fmt_es(info_f["beta"], 2) if info_f.get("beta") is not None else "—"

        low52 = float(info_f["low_52"]) * fx_hoy_base if info_f.get("low_52") else None
        high52 = float(info_f["high_52"]) * fx_hoy_base if info_f.get("high_52") else None
        if low52 and high52 and high52 > low52:
            pos_52_pct = min(max((p_act_base - low52) / (high52 - low52) * 100.0, 2.0), 98.0)
            rango_52_txt = f"{fmt_dinero(low52)} – {fmt_dinero(high52)}"
            rango_52_html = (
                f'<div style="margin-top:10px;">'
                f'<div style="display:flex; justify-content:space-between; font-size:0.78rem;">'
                f'<span class="ficha-k">Rango 52 semanas</span>'
                f'<span class="ficha-v" style="font-size:0.78rem;">{rango_52_txt}</span>'
                f'</div>'
                f'<div class="range-52-track"><div class="range-52-dot" style="left:{pos_52_pct:.1f}%;"></div></div>'
                f'</div>'
            )
        else:
            rango_52_html = ""

        col_gt = "#1fd655" if gan_tot_pos >= 0 else "#ff5252"
        col_lat = "#1fd655" if lat_pos >= 0 else "#ff5252"
        col_pgd = "#1fd655" if pg_con_div_pct >= 0 else "#ff5252"
        fila_pg_ventas_html = (
            f'<div class="ficha-row"><span class="ficha-k">P/G ventas</span>'
            f'<span class="ficha-v" style="color:{"#1fd655" if pg_v_pos >= 0 else "#ff5252"};">{fmt_dinero(pg_v_pos, signo=True)}</span></div>'
            if abs(pg_v_pos) > 0.01 else ""
        )
        fila_pmc_orig_html = (
            f'<div class="ficha-row"><span class="ficha-k">Precio medio ({div_orig_f})</span>'
            f'<span class="ficha-v" style="color:#d7dce2;">{fmt_divisa(pmc_orig_pos, div_orig_f)}</span></div>'
            if (es_otra_divisa and pmc_orig_pos > 0) else ""
        )

        html_ficha_izq = "".join(line.strip() for line in f"""
        <div class="dash-card" style="height:100%;">
            <div style="display:flex; justify-content:space-between; gap:16px; padding-bottom:14px; border-bottom:1px solid rgba(255,255,255,0.08);">
                <div>
                    <div class="hero-label" style="font-size:0.74rem; margin-bottom:3px;">VALOR DE LA POSICIÓN</div>
                    <div style="font-size:1.75rem; font-weight:800; color:#1fd655; line-height:1.1;">{fmt_dinero(val_pos)}</div>
                </div>
                <div>
                    <div class="hero-label" style="font-size:0.74rem; margin-bottom:3px;">GANANCIA TOTAL</div>
                    <div style="font-size:1.75rem; font-weight:800; color:{col_gt}; line-height:1.1;">{fmt_dinero(gan_tot_pos, signo=True)}</div>
                    <div style="font-size:0.73rem; color:#9ea4ac; margin-top:3px;">Latente, ventas y dividendos</div>
                </div>
            </div>
            <div style="display:grid; grid-template-columns: 1fr 1fr; gap:20px; margin-top:4px;">
                <div>
                    <div class="ficha-sec">POSICIÓN</div>
                    <div class="ficha-row"><span class="ficha-k">Acciones</span><span class="ficha-v">{fmt_acciones(acc_pos)}</span></div>
                    <div class="ficha-row"><span class="ficha-k">Precio medio</span><span class="ficha-v">{fmt_dinero(pmc_pos)}</span></div>
                    {fila_pmc_orig_html}
                    <div class="ficha-row"><span class="ficha-k">Invertido</span><span class="ficha-v">{fmt_dinero(cost_pos)}</span></div>
                    <div class="ficha-row"><span class="ficha-k">Peso en la cartera</span><span class="ficha-v">{fmt_es(peso_pos, 1, sufijo=' %')}</span></div>
                    <div class="ficha-sec">DIVIDENDOS</div>
                    <div class="ficha-row"><span class="ficha-k">Cobrados (netos)</span><span class="ficha-v">{fmt_dinero(divs_cob_pos)}</span></div>
                    <div class="ficha-row"><span class="ficha-k">Renta anual estimada</span><span class="ficha-v">{fmt_dinero(renta_anual_pos)}</span></div>
                    <div class="ficha-row"><span class="ficha-k">DPA anual</span><span class="ficha-v">{fmt_dinero(dpa_pos)}</span></div>
                    <div class="ficha-row"><span class="ficha-k">Últ./Próx. ex-div</span><span class="ficha-v">{ex_div_str}</span></div>
                    <div class="ficha-row"><span class="ficha-k">Yield on cost <span class="info-tip">ⓘ<span class="tip-box">Bruto: {fmt_es(yoc_bruto_pos, 2, sufijo=' %')}</span></span></span><span class="ficha-v">{fmt_es(yoc_pos, 2, sufijo=' %')}</span></div>
                    <div class="ficha-row"><span class="ficha-k">Yield actual <span class="info-tip">ⓘ<span class="tip-box">Bruto: {fmt_es(yld_bruto_pos, 2, sufijo=' %')}</span></span></span><span class="ficha-v">{fmt_es(yld_pos, 2, sufijo=' %')}</span></div>
                </div>
                <div>
                    <div class="ficha-sec">RESULTADO</div>
                    <div class="ficha-row"><span class="ficha-k">Ganancia latente</span><span class="ficha-v" style="color:{col_lat};">{fmt_dinero(lat_pos, signo=True)}</span></div>
                    <div class="ficha-row"><span class="ficha-k">P/G %</span><span class="ficha-v" style="color:{col_lat};">{fmt_es(lat_pct_pos, 2, signo=True, sufijo=' %')}</span></div>
                    <div class="ficha-row"><span class="ficha-k">P/G % con dividendos</span><span class="ficha-v" style="color:{col_pgd};">{fmt_es(pg_con_div_pct, 2, signo=True, sufijo=' %')}</span></div>
                    {fila_pg_ventas_html}
                    <div class="ficha-sec">MERCADO</div>
                    <div class="ficha-row"><span class="ficha-k">PER</span><span class="ficha-v">{per_str}</span></div>
                    <div class="ficha-row"><span class="ficha-k">BPA</span><span class="ficha-v">{bpa_str}</span></div>
                    <div class="ficha-row"><span class="ficha-k">Capitalización</span><span class="ficha-v">{cap_str}</span></div>
                    <div class="ficha-row"><span class="ficha-k">Beta</span><span class="ficha-v">{beta_str}</span></div>
                    {rango_52_html}
                </div>
            </div>
        </div>
        """.splitlines())

        with col_f_izq:
            st.markdown(html_ficha_izq, unsafe_allow_html=True)

        with col_f_der:
            with st.container(border=True):
                if ficha_calc.get("ok"):
                    fc_top_l, fc_top_r = st.columns([2.5, 1.55], vertical_alignment="center")
                    with fc_top_r:
                        f_modo_div = st.segmented_control(
                            "Dividendos ficha",
                            ["Sin dividendos", "Con dividendos"],
                            default="Con dividendos",
                            label_visibility="collapsed",
                            key=f"ficha_div_m_{ficha_tk}",
                        ) or "Con dividendos"

                    periodos_f = ["30 días", "Mes en curso", "2M", "3M", "6M", "Año en curso", "12M", "2A", "3A", "5A", "Desde el inicio"]
                    f_per_sel = st.segmented_control(
                        "Periodo ficha",
                        periodos_f,
                        default="Año en curso",
                        label_visibility="collapsed",
                        key=f"ficha_per_{ficha_tk}",
                    ) or "Año en curso"

                    df_sf = ficha_calc["df_serie"].copy()
                    if "coste" not in df_sf.columns or "div_net_acum" not in df_sf.columns:
                        _idx_sf = df_sf.index
                        _n_sf = len(_idx_sf)
                        _c_arr = np.zeros(_n_sf, dtype=float)
                        _pg_arr = np.zeros(_n_sf, dtype=float)
                        _buy_arr = np.zeros(_n_sf, dtype=float)
                        _sell_arr = np.zeros(_n_sf, dtype=float)
                        _ops_by_d = {}
                        _ops_f = ficha_calc.get("ops_df", pd.DataFrame())
                        if isinstance(_ops_f, pd.DataFrame) and not _ops_f.empty:
                            for _, _ro in _ops_f.sort_values("Fecha").iterrows():
                                _d_o = pd.Timestamp(_ro["Fecha"]).normalize()
                                if _d_o not in _idx_sf:
                                    _cand = _idx_sf[_idx_sf >= _d_o]
                                    _d_o = _cand[0] if len(_cand) > 0 else _idx_sf[-1]
                                _ops_by_d.setdefault(_d_o, []).append((str(_ro["Tipo"]), float(_ro["Acciones"]), float(_ro["Precio"])))
                        _sh_tmp, _cost_tmp, _pg_tmp = 0.0, 0.0, 0.0
                        for _ii, _dd in enumerate(_idx_sf):
                            if _dd in _ops_by_d:
                                for _tp, _ac, _pr in _ops_by_d[_dd]:
                                    if _tp == "Compra":
                                        _sh_tmp += _ac
                                        _cost_tmp += _ac * _pr
                                        _buy_arr[_ii] += _ac * _pr
                                    elif _tp == "Venta" and _sh_tmp > 0:
                                        _ae = min(_ac, _sh_tmp)
                                        _pmp = _cost_tmp / _sh_tmp
                                        _pg_tmp += _ae * (_pr - _pmp)
                                        _sell_arr[_ii] += _ae * _pr
                                        _sh_tmp -= _ae
                                        _cost_tmp = max(0.0, _cost_tmp - _ae * _pmp)
                            _c_arr[_ii] = _cost_tmp
                            _pg_arr[_ii] = _pg_tmp
                        _div_s = pd.Series(0.0, index=_idx_sf)
                        _cob_f = ficha_calc.get("cobros_df", pd.DataFrame())
                        if isinstance(_cob_f, pd.DataFrame) and not _cob_f.empty:
                            for _, _rc in _cob_f.iterrows():
                                _dc = pd.Timestamp(_rc["Fecha"]).normalize()
                                _slot = _dc if _dc in _div_s.index else (_idx_sf[0] if _dc < _idx_sf[0] else _idx_sf[-1])
                                _div_s.at[_slot] += float(_rc["Neto"])
                        df_sf["coste"] = _c_arr
                        df_sf["pg_ventas"] = _pg_arr
                        df_sf["compras"] = _buy_arr
                        df_sf["ventas"] = _sell_arr
                        df_sf["div_net"] = _div_s.values
                        df_sf["div_net_acum"] = _div_s.cumsum().values

                    f_fin = df_sf.index.max()
                    f_min = df_sf.index.min()
                    if f_per_sel == "30 días": f_ini = f_fin - pd.Timedelta(days=30)
                    elif f_per_sel == "Mes en curso": f_ini = pd.Timestamp(year=f_fin.year, month=f_fin.month, day=1)
                    elif f_per_sel == "2M": f_ini = f_fin - pd.DateOffset(months=2)
                    elif f_per_sel == "3M": f_ini = f_fin - pd.DateOffset(months=3)
                    elif f_per_sel == "6M": f_ini = f_fin - pd.DateOffset(months=6)
                    elif f_per_sel == "Año en curso": f_ini = pd.Timestamp(year=f_fin.year, month=1, day=1)
                    elif f_per_sel == "12M": f_ini = f_fin - pd.DateOffset(years=1)
                    elif f_per_sel == "2A": f_ini = f_fin - pd.DateOffset(years=2)
                    elif f_per_sel == "3A": f_ini = f_fin - pd.DateOffset(years=3)
                    elif f_per_sel == "5A": f_ini = f_fin - pd.DateOffset(years=5)
                    else: f_ini = f_min
                    f_ini = max(f_ini, f_min)

                    df_wf = df_sf[df_sf.index >= f_ini].copy()
                    if df_wf.empty:
                        df_wf = df_sf.copy()

                    incluir_div_f = (f_modo_div == "Con dividendos")
                    if "coste" in df_wf.columns and "div_net_acum" in df_wf.columns:
                        if f_ini <= f_min:
                            # Desde el inicio: rentabilidad real sobre capital invertido (recoge todas las compras y el precio medio)
                            coste_ref_s = df_wf["coste"].where(df_wf["coste"] > 1e-6, df_wf["compras"].cumsum())
                            coste_ref_s = coste_ref_s.replace(0.0, np.nan).ffill()
                            gan_s = (df_wf["valor"] - df_wf["coste"]) + df_wf["pg_ventas"]
                            if incluir_div_f:
                                gan_s = gan_s + df_wf["div_net_acum"]
                            mi_ret_s = ((gan_s / coste_ref_s) * 100.0).replace([np.inf, -np.inf], np.nan).fillna(0.0)
                        else:
                            # Subperiodo (30d, YTD, 12M, etc.): P&G del periodo sobre capital en juego (valor inicial + compras del periodo)
                            v0_p = float(df_wf["valor"].iloc[0])
                            flujo_c = df_wf["compras"].copy()
                            flujo_v = df_wf["ventas"].copy()
                            flujo_d = df_wf["div_net"].copy()
                            flujo_c.iloc[0] = 0.0
                            flujo_v.iloc[0] = 0.0
                            flujo_d.iloc[0] = 0.0
                            cap_p = v0_p + flujo_c.cumsum()
                            gan_p = (df_wf["valor"] - v0_p) - (flujo_c.cumsum() - flujo_v.cumsum())
                            if incluir_div_f:
                                gan_p = gan_p + flujo_d.cumsum()
                            mi_ret_s = ((gan_p / cap_p.replace(0.0, np.nan)) * 100.0).replace([np.inf, -np.inf], np.nan).fillna(0.0)
                    else:
                        col_rf = "r_con_div" if incluir_div_f else "r_sin_div"
                        mi_ret_s = ((1.0 + df_wf[col_rf]).cumprod() - 1.0) * 100.0
                        if len(mi_ret_s) > 0:
                            b0 = 1.0 + mi_ret_s.iloc[0] / 100.0
                            mi_ret_s = (((1.0 + mi_ret_s / 100.0) / b0) - 1.0) * 100.0
                    mi_ret_fin = float(mi_ret_s.iloc[-1]) if len(mi_ret_s) > 0 else 0.0

                    p0_s = float(df_wf["precio_base"].iloc[0])
                    tk_ret_s = ((df_wf["precio_base"] / p0_s) - 1.0) * 100.0 if p0_s > 0 else pd.Series(0.0, index=df_wf.index)
                    tk_ret_fin = float(tk_ret_s.iloc[-1]) if len(tk_ret_s) > 0 else 0.0

                    col_mr = "#1fd655" if mi_ret_fin >= 0 else "#ff5252"
                    col_tr = "#1fd655" if tk_ret_fin >= 0 else "#ff5252"

                    with fc_top_l:
                        st.markdown(f"""
                        <div>
                            <div class="chart-title">RENTABILIDAD <span style="opacity:0.65;" title="Rentabilidad real sobre tu capital invertido (recoge todas tus compras escalonadas y tu precio medio), comparada con la cotización de la acción.">ⓘ</span></div>
                            <div class="chart-big-pct" style="color:{col_mr};">{fmt_es(mi_ret_fin, 2, signo=True, sufijo=' %')}</div>
                            <div class="chart-legend-inline" style="padding-top:2px; font-size:0.78rem;">
                                <span><span style="color:{col_mr};">━━</span> <span style="color:#d7dce2;">Mi rentabilidad en {ficha_tk}</span> <span style="color:{col_mr};">{fmt_es(mi_ret_fin, 2, signo=True, sufijo=' %')}</span></span>
                                <span><span style="color:#9ea4ac;">━━</span> <span style="color:#d7dce2;">{ficha_tk}</span> <span style="color:{col_tr};">{fmt_es(tk_ret_fin, 2, signo=True, sufijo=' %')}</span></span>
                            </div>
                        </div>
                        """, unsafe_allow_html=True)

                    fig_f = go.Figure()
                    fig_f.add_hline(y=0, line_color="rgba(255,255,255,0.14)", line_width=1)

                    # Línea de la acción (gris fina)
                    tk_vals_r = [round(float(v), 2) for v in tk_ret_s.values]
                    tk_txt_h = [fmt_es(v, 2, signo=True, sufijo=" %") for v in tk_vals_r]
                    fig_f.add_trace(go.Scatter(
                        x=tk_ret_s.index, y=tk_vals_r, mode="lines", name=ficha_tk,
                        line=dict(color="#9aa0a8", width=1.4),
                        customdata=tk_txt_h,
                        hovertemplate=f"<b>{ficha_tk}</b>: %{{customdata}}<extra></extra>",
                    ))

                    # Mi rentabilidad en la acción (verde sobre 0 %, rojo bajo 0 %)
                    agregar_linea_bicolor_cero(fig_f, mi_ret_s, f"Mi rentabilidad en {ficha_tk}")

                    # Líneas verticales punteadas + puntos en cada Compra y Venta dentro del periodo
                    compras_win = [d for d in ficha_calc["fechas_compra"] if d in mi_ret_s.index]
                    ventas_win = [d for d in ficha_calc["fechas_venta"] if d in mi_ret_s.index]

                    for dc in compras_win:
                        fig_f.add_vline(x=dc, line_dash="dot", line_color="rgba(31, 214, 85, 0.65)", line_width=1.3)
                    for dv in ventas_win:
                        fig_f.add_vline(x=dv, line_dash="dot", line_color="rgba(255, 82, 82, 0.70)", line_width=1.3)

                    if compras_win:
                        fig_f.add_trace(go.Scatter(
                            x=compras_win,
                            y=[float(mi_ret_s.loc[d]) for d in compras_win],
                            mode="markers",
                            name="Compra",
                            marker=dict(color="#1fd655", size=9, line=dict(color="#ffffff", width=2)),
                            hovertemplate="<b>Compra</b> (%{x|%d %b %Y})<extra></extra>",
                        ))
                    if ventas_win:
                        fig_f.add_trace(go.Scatter(
                            x=ventas_win,
                            y=[float(mi_ret_s.loc[d]) for d in ventas_win],
                            mode="markers",
                            name="Venta",
                            marker=dict(color="#ff5252", size=9, line=dict(color="#ffffff", width=2)),
                            hovertemplate="<b>Venta</b> (%{x|%d %b %Y})<extra></extra>",
                        ))

                    fig_f.update_layout(
                        template="plotly_dark",
                        height=385,
                        margin=dict(l=6, r=12, t=12, b=6),
                        paper_bgcolor="rgba(0,0,0,0)",
                        plot_bgcolor="rgba(0,0,0,0)",
                        showlegend=False,
                        hovermode="x unified",
                        xaxis=dict(showgrid=False, zeroline=False, tickfont=dict(color="#9ea4ac", size=11)),
                        yaxis=dict(showgrid=True, gridcolor="rgba(255,255,255,0.06)", zeroline=False, ticksuffix=" %", hoverformat=".2f", tickfont=dict(color="#c8cdd4", size=11)),
                    )
                    st.plotly_chart(fig_f, use_container_width=True, config={"displayModeBar": False})
                else:
                    st.info("Sin historial suficiente para graficar esta posición.")

        st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

        # --- FILA 2 DE LA FICHA: OPERACIONES ---
        with st.container(border=True):
            _ops_hdr_r = ""
            if es_abierta and pmc_pos > 0:
                _pmc_txt = fmt_dinero(pmc_pos)
                if es_otra_divisa and pmc_orig_pos > 0:
                    _pmc_txt = f"{fmt_divisa(pmc_orig_pos, div_orig_f)} · {fmt_dinero(pmc_pos)}"
                _act_txt = fmt_divisa(p_act_orig, div_orig_f) if (es_otra_divisa and p_act_orig > 0) else fmt_dinero(p_act_base)
                _ops_hdr_r = (
                    f"<span style='font-size:0.80rem; color:#c8cdd4; font-variant-numeric:tabular-nums;'>"
                    f"Precio medio: <b style='color:#ffffff;'>{_pmc_txt}</b>"
                    f" &nbsp;·&nbsp; Actual: <b style='color:#ffffff;'>{_act_txt}</b>"
                    f"</span>"
                )
            st.markdown(
                f"<div style='display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:10px;'>"
                f"<span class='chart-title'>OPERACIONES</span>{_ops_hdr_r}</div>",
                unsafe_allow_html=True,
            )
            ops_f_df = ficha_calc.get("ops_df", pd.DataFrame()).copy() if ficha_calc.get("ok") else pd.DataFrame()
            if ops_f_df.empty:
                st.info("No hay operaciones registradas para esta empresa.")
            else:
                # Respaldo en página por si cartera_utils aún no se recargó en memoria con "Precio Orig"
                if "Precio Orig" not in ops_f_df.columns:
                    _df_orig_m = df_ops[df_ops["Ticker"] == ficha_tk].copy()
                    _df_orig_m["Fecha"] = pd.to_datetime(_df_orig_m["Fecha"], errors="coerce").dt.normalize()
                    _buckets_orig = {}
                    for _, _rm in _df_orig_m.iterrows():
                        _po_v = float(_rm["Precio"])
                        if _raw_curr_f == "GBp" and p_act_orig > 0 and _po_v > p_act_orig * 20:
                            _po_v = _po_v / 100.0
                        _k_b = (_rm["Fecha"], str(_rm["Operacion"]), round(float(_rm["Acciones"]), 6))
                        _buckets_orig.setdefault(_k_b, []).append(_po_v)
                    for _k_b in _buckets_orig:
                        _buckets_orig[_k_b].sort()
                    # Emparejar respetando el orden de precio en cada clave (en un mismo día el FX es idéntico)
                    _idx_por_k = {}
                    for _i_row, _rf in ops_f_df.iterrows():
                        _k_b = (pd.Timestamp(_rf["Fecha"]).normalize(), str(_rf["Tipo"]), round(float(_rf["Acciones"]), 6))
                        _idx_por_k.setdefault(_k_b, []).append((float(_rf["Precio"]), _i_row))
                    _p_orig_asign = pd.Series(np.nan, index=ops_f_df.index, dtype=float)
                    for _k_b, _pares in _idx_por_k.items():
                        _pares.sort(key=lambda x: x[0])
                        _vals_o = _buckets_orig.get(_k_b, [])
                        for _j, (_pb_v, _i_row) in enumerate(_pares):
                            if _j < len(_vals_o):
                                _p_orig_asign.at[_i_row] = _vals_o[_j]
                            else:
                                _p_orig_asign.at[_i_row] = _pb_v / max(fx_hoy_base, 1e-6)
                    ops_f_df["Precio Orig"] = _p_orig_asign.values

                _rows_ops_disp = []
                for _, r in ops_f_df.iterrows():
                    _p_orig_r = float(r.get("Precio Orig", 0.0))
                    _p_base_r = float(r["Precio"])
                    if r["Tipo"] == "Compra":
                        if es_otra_divisa and _p_orig_r > 0 and p_act_orig > 0:
                            _vs_act = ((p_act_orig - _p_orig_r) / _p_orig_r) * 100.0
                            _vs_txt = fmt_es(_vs_act, 2, signo=True, sufijo=" %")
                        elif (not es_otra_divisa) and _p_base_r > 0 and p_act_base > 0:
                            _vs_act = ((p_act_base - _p_base_r) / _p_base_r) * 100.0
                            _vs_txt = fmt_es(_vs_act, 2, signo=True, sufijo=" %")
                        else:
                            _vs_txt = "—"
                    else:
                        _vs_txt = "—"

                    _row_d = {
                        "Fecha": f"{r['Fecha'].day} {MESES_ES_CORTO.get(r['Fecha'].month, '')} {r['Fecha'].year}",
                        "Tipo": r["Tipo"],
                        "Acciones": fmt_acciones(r["Acciones"]),
                    }
                    if es_otra_divisa:
                        _row_d[f"Precio ({div_orig_f})"] = fmt_divisa(_p_orig_r, div_orig_f)
                        _row_d[f"Precio ({res['divisa_base']})"] = fmt_dinero(_p_base_r)
                    else:
                        _row_d[f"Precio ({res['divisa_base']})"] = fmt_dinero(_p_base_r)
                    _row_d["vs Actual"] = _vs_txt
                    _row_d[f"Total ({res['divisa_base']})"] = fmt_dinero(r["Importe"])
                    _rows_ops_disp.append(_row_d)

                df_ops_show = pd.DataFrame(_rows_ops_disp)

                def _col_tipo_op(v):
                    if v == "Compra":
                        return "color: #1fd655; font-weight: 700;"
                    if v == "Venta":
                        return "color: #ff5252; font-weight: 700;"
                    return ""

                def _col_vs_act(v):
                    if isinstance(v, str) and v.startswith("+"):
                        return "color: #1fd655; font-weight: 700;"
                    if isinstance(v, str) and v.startswith("-"):
                        return "color: #ff5252; font-weight: 700;"
                    return "color: #9ea4ac;"

                sty_op = df_ops_show.style
                if hasattr(sty_op, "map"):
                    sty_op = sty_op.map(_col_tipo_op, subset=["Tipo"]).map(_col_vs_act, subset=["vs Actual"])
                else:
                    sty_op = sty_op.applymap(_col_tipo_op, subset=["Tipo"]).applymap(_col_vs_act, subset=["vs Actual"])
                st.dataframe(sty_op, use_container_width=True, hide_index=True, height=min(360, 42 + len(df_ops_show) * 35))

        st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

        # --- FILA 3 DE LA FICHA: DIVIDENDOS (IZQUIERDA) + EVOLUCIÓN (DERECHA) ---
        cobros_df = ficha_calc.get("cobros_df", pd.DataFrame()) if ficha_calc.get("ok") else pd.DataFrame()
        cd_izq, cd_der = st.columns([1.0, 1.38], gap="medium")

        with cd_izq:
            with st.container(border=True):
                st.markdown("<div class='chart-title' style='margin-bottom:10px;'>DIVIDENDOS</div>", unsafe_allow_html=True)
                if cobros_df.empty:
                    st.info("Sin cobros de dividendos registrados para esta posición.")
                else:
                    df_cob_show = pd.DataFrame([
                        {
                            "Fecha": f"{r['Fecha'].day} {MESES_ES_CORTO.get(r['Fecha'].month, '')} {r['Fecha'].year}",
                            "Bruto": fmt_dinero(r["Bruto"]),
                            "Retenciones": fmt_dinero(r["Retenciones"]),
                            "Neto": fmt_dinero(r["Neto"]),
                        }
                        for _, r in cobros_df.iterrows()
                    ])
                    st.dataframe(df_cob_show, use_container_width=True, hide_index=True, height=min(340, 42 + len(df_cob_show) * 35))

        with cd_der:
            with st.container(border=True):
                ev_l, ev_r = st.columns([2.2, 1.4], vertical_alignment="center")
                with ev_l:
                    st.markdown("<div class='chart-title'>EVOLUCIÓN</div>", unsafe_allow_html=True)
                with ev_r:
                    modo_ev = st.segmented_control(
                        "Modo evolución",
                        ["Por año", "Por cobro"],
                        default="Por año",
                        label_visibility="collapsed",
                        key=f"ficha_ev_{ficha_tk}",
                    ) or "Por año"

                if cobros_df.empty:
                    st.info("Aún no hay histórico de dividendos para mostrar la evolución.")
                else:
                    fig_ev = go.Figure()
                    if modo_ev == "Por año":
                        c_yr = cobros_df.copy()
                        c_yr["Año"] = c_yr["Fecha"].dt.year
                        anual_f = c_yr.groupby("Año")["Neto"].sum().sort_index()
                        anio_hoy = datetime.now().year
                        if anio_hoy not in anual_f.index and renta_anual_pos > 0:
                            anual_f.loc[anio_hoy] = 0.0
                        anual_f = anual_f.sort_index()

                        x_yrs = [str(a) for a in anual_f.index]
                        x_pos_f = list(range(len(x_yrs)))
                        y_cobrados = anual_f.values.tolist()
                        y_pendiente = [
                            max(0.0, renta_anual_pos - float(anual_f.loc[a])) if a == anio_hoy else 0.0
                            for a in anual_f.index
                        ]
                        y_totales = [c + p for c, p in zip(y_cobrados, y_pendiente)]

                        # Etiquetas de crecimiento YoY sobre cada barra
                        yoy_labels = [""]
                        for i_y in range(1, len(y_totales)):
                            prev_v = y_totales[i_y - 1]
                            if prev_v > 0:
                                chg = ((y_totales[i_y] - prev_v) / prev_v) * 100.0
                                yoy_labels.append(fmt_es(chg, 1, signo=True, sufijo=" %"))
                            else:
                                yoy_labels.append("")

                        fig_ev.add_trace(go.Bar(
                            x=x_pos_f, y=y_cobrados, name="Cobrado neto",
                            customdata=x_yrs,
                            marker_color="#1fd655", width=0.36,
                            hovertemplate=f"<b>%{{customdata}}</b><br>Cobrado: %{{y:.2f}} {sym}<extra></extra>",
                        ))
                        if any(p > 0.01 for p in y_pendiente):
                            fig_ev.add_trace(go.Bar(
                                x=x_pos_f, y=y_pendiente, name="Estimado restante",
                                customdata=x_yrs,
                                marker_color="#9aa0a8", width=0.36,
                                hovertemplate=f"<b>%{{customdata}}</b><br>Restante est.: %{{y:.2f}} {sym}<extra></extra>",
                            ))
                        for xp, y_t, lbl_y in zip(x_pos_f, y_totales, yoy_labels):
                            if lbl_y:
                                fig_ev.add_annotation(
                                    x=xp, y=y_t, text=f"<b>{lbl_y}</b>",
                                    showarrow=False, yshift=14,
                                    font=dict(color="#1fd655", size=12),
                                )
                        fig_ev.update_layout(
                            barmode="stack",
                            xaxis=dict(
                                tickmode="array",
                                tickvals=x_pos_f,
                                ticktext=x_yrs,
                                range=[-0.6, len(x_pos_f) - 0.4],
                                showgrid=False,
                            ),
                        )
                    else:
                        c_ord = cobros_df.sort_values("Fecha")
                        x_cob = [f"{d.day} {MESES_ES_CORTO.get(d.month, '')} {str(d.year)[2:]}" for d in c_ord["Fecha"]]
                        fig_ev.add_trace(go.Bar(
                            x=x_cob, y=c_ord["Neto"].values, name="Cobro neto",
                            marker_color="#1fd655",
                            hovertemplate=f"<b>%{{x}}</b>: %{{y:.2f}} {sym}<extra></extra>",
                        ))

                    fig_ev.update_layout(
                        template="plotly_dark",
                        height=300,
                        margin=dict(l=6, r=10, t=26, b=6),
                        paper_bgcolor="rgba(0,0,0,0)",
                        plot_bgcolor="rgba(0,0,0,0)",
                        showlegend=False,
                        yaxis=dict(showgrid=True, gridcolor="rgba(255,255,255,0.06)", ticksuffix=f" {sym}", hoverformat=".2f"),
                    )
                    st.plotly_chart(fig_ev, use_container_width=True, config={"displayModeBar": False})

    # ------------------------------------------
    # SUBVISTA 2A: LISTADO GENERAL DE CARTERA (IGUAL A LA CAPTURA)
    # ------------------------------------------
    else:
        # Fila superior de 3 tarjetas resumen + botón "Actualizar cotizaciones"
        kc1, kc2, kc3, kc_sp, kc_ref = st.columns([1.45, 1.45, 1.45, 0.9, 1.5], vertical_alignment="center")
        with kc1:
            st.markdown(f"""
            <div class="dash-card" style="padding:14px 18px;">
                <div class="kpi-label">Valor de mercado</div>
                <div style="font-size:1.35rem; font-weight:800; color:#ffffff; margin-top:2px;">{fmt_dinero(res['valor_invertido'])}</div>
            </div>
            """, unsafe_allow_html=True)
        with kc2:
            st.markdown(f"""
            <div class="dash-card" style="padding:14px 18px;">
                <div class="kpi-label">Invertido</div>
                <div style="font-size:1.35rem; font-weight:800; color:#ffffff; margin-top:2px;">{fmt_dinero(res['coste_activo'])}</div>
            </div>
            """, unsafe_allow_html=True)
        with kc3:
            col_gl = "#1fd655" if res["ganancias_latentes"] >= 0 else "#ff5252"
            st.markdown(f"""
            <div class="dash-card" style="padding:14px 18px;">
                <div class="kpi-label">Ganancias latentes</div>
                <div style="font-size:1.35rem; font-weight:800; color:{col_gl}; margin-top:2px;">{fmt_dinero(res['ganancias_latentes'], signo=True)}</div>
            </div>
            """, unsafe_allow_html=True)
        with kc_ref:
            if st.button("🔄 Actualizar cotizaciones", use_container_width=True, key="btn_ref_cotiz"):
                st.cache_data.clear()
                st.rerun()

        st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)

        with st.container(border=True):
            sub_tab_c = st.segmented_control(
                "Estado posiciones",
                [f"Abiertas ({len(df_pos)})", f"Cerradas ({len(df_cerr)})"],
                default=f"Abiertas ({len(df_pos)})",
                label_visibility="collapsed",
                key="dash_cartera_subtab",
            ) or f"Abiertas ({len(df_pos)})"

            def _color_pn(v):
                if isinstance(v, str) and v.startswith("+"):
                    return "color: #1fd655; font-weight: 700;"
                if isinstance(v, str) and v.startswith("-"):
                    return "color: #ff5252; font-weight: 700;"
                return ""

            def _color_grp(v):
                mapa_c = {
                    "Núcleo": "color: #2dd4bf; font-weight: 700;",
                    "ETF": "color: #60a5fa; font-weight: 700;",
                    "Gasolina": "color: #fb923c; font-weight: 700;",
                    "Salida": "color: #9ca3af; font-weight: 700;",
                }
                return mapa_c.get(v, "color: #6b7280;")

            if sub_tab_c.startswith("Abiertas"):
                if df_pos.empty:
                    st.info("No hay posiciones abiertas en este momento.")
                else:
                    st.caption("👆 Haz clic en una fila para abrir la ficha detallada de la empresa (gráfico, operaciones y dividendos).")
                    rows_disp = []
                    for _, r in df_pos.iterrows():
                        tk_r = r["Ticker"]
                        grp_r = grupos_guardados.get(tk_r, "—")
                        rows_disp.append({
                            "Empresa": f"{r['Empresa']}  ({tk_r})",
                            "Grupo": grp_r,
                            "Acciones": fmt_acciones(r["Acciones"]),
                            "Precio medio": fmt_dinero(r["PMC"]),
                            "Precio": fmt_dinero(r["Precio"]),
                            "Hoy": fmt_es(r["Hoy %"], 2, signo=True, sufijo=" %"),
                            "Invertido": fmt_dinero(r["Coste"]),
                            "% Invertido": fmt_es(r.get("% Invertido", 0.0), 1, sufijo=" %"),
                            "Valor": fmt_dinero(r["Valor"]),
                            "P/G": fmt_dinero(r["Ganancia Latente"], signo=True),
                            "P/G %": fmt_es(r["Ganancia %"], 2, signo=True, sufijo=" %"),
                            "Peso": fmt_es(r["Peso %"], 1, sufijo=" %"),
                        })
                    df_show = pd.DataFrame(rows_disp)
                    sty = df_show.style
                    if hasattr(sty, "map"):
                        sty = sty.map(_color_pn, subset=["Hoy", "P/G", "P/G %"]).map(_color_grp, subset=["Grupo"])
                    else:
                        sty = sty.applymap(_color_pn, subset=["Hoy", "P/G", "P/G %"]).applymap(_color_grp, subset=["Grupo"])

                    ev_sel = st.dataframe(
                        sty,
                        use_container_width=True,
                        hide_index=True,
                        height=min(580, 44 + len(df_show) * 36),
                        on_select="rerun",
                        selection_mode="single-row",
                        key="tbl_cartera_abiertas",
                    )
                    if ev_sel and ev_sel.selection and ev_sel.selection.rows:
                        idx_sel = ev_sel.selection.rows[0]
                        st.session_state["dash_ficha_ticker"] = df_pos.iloc[idx_sel]["Ticker"]
                        st.rerun()

                    # Barra inferior de Total (igual a la captura)
                    pg_tot_pct = (res["ganancias_latentes"] / res["coste_activo"] * 100.0) if res["coste_activo"] > 0 else 0.0
                    c_hoy_t = "#1fd655" if res["cambio_hoy_abs"] >= 0 else "#ff5252"
                    c_pg_t = "#1fd655" if res["ganancias_latentes"] >= 0 else "#ff5252"
                    st.markdown(f"""
                    <div class="total-footer">
                        <div>
                            <b style="color:#ffffff;">Total</b>
                            <span style="color:#9ea4ac; margin-left:8px;">{len(df_pos)} posiciones · Hoy <b style="color:{c_hoy_t};">{fmt_dinero(res['cambio_hoy_abs'], signo=True)} ({fmt_es(res['cambio_hoy_pct'], 2, signo=True, sufijo=' %')})</b></span>
                        </div>
                        <div style="display:flex; gap:24px; flex-wrap:wrap; font-variant-numeric:tabular-nums;">
                            <span><span style="color:#9ea4ac;">Invertido:</span> <b style="color:#ffffff;">{fmt_dinero(res['coste_activo'])}</b></span>
                            <span><span style="color:#9ea4ac;">Valor:</span> <b style="color:#ffffff;">{fmt_dinero(res['valor_invertido'])}</b></span>
                            <span><span style="color:#9ea4ac;">P/G:</span> <b style="color:{c_pg_t};">{fmt_dinero(res['ganancias_latentes'], signo=True)} ({fmt_es(pg_tot_pct, 2, signo=True, sufijo=' %')})</b></span>
                            <span><b style="color:#ffffff;">100,0 %</b></span>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
            else:
                if df_cerr.empty:
                    st.info("No tienes posiciones cerradas completamente en tu historial.")
                else:
                    st.caption("👆 Haz clic en una posición cerrada para inspeccionar su historial completo.")
                    rows_c = []
                    for _, r in df_cerr.iterrows():
                        tk_r = r["Ticker"]
                        rows_c.append({
                            "Empresa": f"{r['Empresa']}  ({tk_r})",
                            "Grupo": grupos_guardados.get(tk_r, "—"),
                            "P/G Ventas": fmt_dinero(r["P/G Ventas"], signo=True),
                            "Dividendos Cobrados": fmt_dinero(r["Divs Cobrados"]),
                            "Ganancia Total": fmt_dinero(r["Ganancia Total"], signo=True),
                        })
                    df_c_show = pd.DataFrame(rows_c)
                    sty_c = df_c_show.style
                    if hasattr(sty_c, "map"):
                        sty_c = sty_c.map(_color_pn, subset=["P/G Ventas", "Ganancia Total"]).map(_color_grp, subset=["Grupo"])
                    else:
                        sty_c = sty_c.applymap(_color_pn, subset=["P/G Ventas", "Ganancia Total"]).applymap(_color_grp, subset=["Grupo"])

                    ev_c = st.dataframe(
                        sty_c,
                        use_container_width=True,
                        hide_index=True,
                        height=min(480, 44 + len(df_c_show) * 36),
                        on_select="rerun",
                        selection_mode="single-row",
                        key="tbl_cartera_cerradas",
                    )
                    if ev_c and ev_c.selection and ev_c.selection.rows:
                        idx_sel_c = ev_c.selection.rows[0]
                        st.session_state["dash_ficha_ticker"] = df_cerr.iloc[idx_sel_c]["Ticker"]
                        st.rerun()

# ==========================================
# VISTA 3: DIVIDENDOS (RÉPLICA DE LA CAPTURA: 8 KPIS + MAPA MESES + EVOLUCIÓN + CALENDARIO)
# ==========================================
elif vista_activa == "Dividendos":
    df_dh = res["divs_hist_df"].copy()
    df_det = res.get("divs_detalle_df", pd.DataFrame()).copy()
    df_prev = res.get("previstos_df", pd.DataFrame()).copy()

    hoy_ts = pd.Timestamp.today().normalize()
    anio_act = hoy_ts.year
    anio_ant = anio_act - 1

    # Métricas YTD, año anterior a la misma fecha, previsión año actual y próximo cobro
    cobrado_anio_act = float(df_dh[df_dh["Fecha"].dt.year == anio_act]["Dividendo Neto"].sum()) if not df_dh.empty else 0.0
    if not df_dh.empty:
        mismo_dia_ant = pd.Timestamp(year=anio_ant, month=hoy_ts.month, day=min(hoy_ts.day, 28 if hoy_ts.month == 2 else 30 if hoy_ts.month in (4, 6, 9, 11) else 31))
        cobrado_ant_misma_fecha = float(df_dh[(df_dh["Fecha"].dt.year == anio_ant) & (df_dh["Fecha"] <= mismo_dia_ant)]["Dividendo Neto"].sum())
        cobrado_ant_completo = float(df_dh[df_dh["Fecha"].dt.year == anio_ant]["Dividendo Neto"].sum())
    else:
        cobrado_ant_misma_fecha = 0.0
        cobrado_ant_completo = 0.0

    previsto_resto_anio = float(df_prev[df_prev["Año"] == anio_act]["Importe Neto"].sum()) if not df_prev.empty else 0.0
    prevision_anio_act = cobrado_anio_act + previsto_resto_anio
    # Si estamos a final de año sin pagos pendientes detectados pero la proyección anual es mayor, mantener lo real cobrado + previsto
    if prevision_anio_act <= 0 and res["div_anual_neto_proy"] > 0:
        prevision_anio_act = res["div_anual_neto_proy"]

    yoy_ytd_txt = (
        f"{fmt_es(((cobrado_anio_act - cobrado_ant_misma_fecha) / cobrado_ant_misma_fecha) * 100.0, 2, signo=True, sufijo=' %')} vs. {anio_ant} a la misma fecha"
        if cobrado_ant_misma_fecha > 0 else f"Primer ejercicio con registros"
    )
    yoy_prev_txt = (
        f"{fmt_es(((prevision_anio_act - cobrado_ant_completo) / cobrado_ant_completo) * 100.0, 2, signo=True, sufijo=' %')} vs. {anio_ant}"
        if cobrado_ant_completo > 0 else f"Estimación {anio_act}"
    )

    media_mensual_anio = prevision_anio_act / 12.0 if prevision_anio_act > 0 else res["div_mensual_neto"]

    # Próximo cobro previsto (usando fecha real de pago anunciada si existe, o pago estimado)
    if not df_prev.empty:
        prox = df_prev.iloc[0]
        prox_val_txt = f"{prox['Ticker']} · {fmt_dinero(prox['Importe Neto'])}"
        es_conf = bool(prox["Confirmado"]) if "Confirmado" in prox else False
        pref_pago = "Pago el" if es_conf else "Est. pago"
        prox_sub_txt = f"{pref_pago} {int(prox['Dia'])} {MESES_ES_CORTO.get(int(prox['Mes']), '')}"
    else:
        prox_val_txt = "—"
        prox_sub_txt = "Sin previsión"

    # Subtítulo general + selector rápido de modo fiscal (Neto en cuenta vs Tras IRPF 19%)
    dt_l, dt_r = st.columns([3.4, 2.2], vertical_alignment="center")
    with dt_l:
        n_reales_br = int(res.get("n_cobros_reales_broker", 0))
        if n_reales_br > 0:
            fuente_lbl = f"✅ {n_reales_br} cobros reales de tu hoja + cálculo automático para faltantes y previsiones"
        else:
            fuente_lbl = "doble retención por país + fechas de pago" if obj.get("doble_retencion", True) else f"retención única {fmt_es(st.session_state.get('cartera_retencion', 19.0), 0)} % (tras IRPF)"
        st.markdown(
            f"<div style='color:#c8cdd4; font-size:0.84rem; margin-bottom:8px;'>Total cobrado desde el inicio: <b style='color:#ffffff;'>{fmt_dinero(res['dividendos_totales'])}</b> <span style='color:#8e949c; font-size:0.76rem;'>({fuente_lbl})</span></div>",
            unsafe_allow_html=True,
        )
    with dt_r:
        opc_fisc = ["Neto en cuenta (doble ret.)", "Tras IRPF (19 %)"]
        fisc_actual = opc_fisc[0] if obj.get("doble_retencion", True) else opc_fisc[1]
        fisc_sel = st.segmented_control(
            "Modo fiscal",
            opc_fisc,
            default=fisc_actual,
            label_visibility="collapsed",
            key="dash_div_modo_fiscal",
        ) or fisc_actual
        nuevo_doble = (fisc_sel == opc_fisc[0])
        if nuevo_doble != bool(obj.get("doble_retencion", True)):
            obj_u = obj.copy()
            obj_u["doble_retencion"] = nuevo_doble
            st.session_state["dash_objetivos"] = obj_u
            guardar_objetivos(obj_u)
            st.rerun()

    # --- FILA SUPERIOR: 8 TARJETAS KPI (IZQUIERDA) + MAPA DE CALOR "COBROS POR MES" (DERECHA) ---
    col_d_kpis, col_d_heat = st.columns([1.58, 1.0], gap="medium")

    def _div_kpi_html(icon_key, label, val_str, val_color="#1fd655", sub_str="", info_tip=""):
        tip = f'<span class="info-tip">ⓘ<span class="tip-box">{info_tip}</span></span>' if info_tip else ""
        sub_h = f'<div class="div-kpi-sub">{sub_str}</div>' if sub_str else ""
        return (
            f'<div class="div-kpi-card">'
            f'<div class="div-kpi-icon">{SVG_ICONS[icon_key]}</div>'
            f'<div>'
            f'<div class="div-kpi-label">{label}{tip}</div>'
            f'<div class="div-kpi-val" style="color:{val_color};">{val_str}</div>'
            f'{sub_h}'
            f'</div>'
            f'</div>'
        )

    renta_bruta_anual = res.get("div_anual_bruto_proy", res["div_anual_neto_proy"] / max(1.0 - float(st.session_state.get("cartera_retencion", 19.0)) / 100.0, 0.01))

    with col_d_kpis:
        kpis_html = (
            '<div class="div-kpi-grid">'
            + _div_kpi_html("calendar", f"Cobrado en {anio_act}", fmt_dinero(cobrado_anio_act), "#1fd655", yoy_ytd_txt)
            + _div_kpi_html("trend", f"Previsión {anio_act}", fmt_dinero(prevision_anio_act), "#1fd655", yoy_prev_txt)
            + _div_kpi_html("coins", "Total cobrado", fmt_dinero(res["dividendos_totales"]), "#1fd655", "Desde el inicio")
            + _div_kpi_html("calendar", "Media mensual", fmt_dinero(media_mensual_anio), "#ffffff", f"Base {anio_act}")
            + _div_kpi_html(
                "sales", "Renta anual estimada", fmt_dinero(res["div_anual_neto_proy"]), "#1fd655",
                f"{fmt_dinero(res['div_mensual_neto'])} al mes",
                info_tip=f"Bruto anual: {fmt_dinero(renta_bruta_anual)}",
            )
            + _div_kpi_html(
                "percent", "Yield on cost", fmt_es(res["yoc_neto"], 2, sufijo=" %"), "#ffffff", "",
                info_tip=f"Bruto: {fmt_es(res['yoc_bruto'], 2, sufijo=' %')}",
            )
            + _div_kpi_html(
                "gauge", "Yield actual", fmt_es(res["yield_neto"], 2, sufijo=" %"), "#ffffff", "",
                info_tip=f"Bruto: {fmt_es(res['yield_bruto'], 2, sufijo=' %')}",
            )
            + _div_kpi_html("calendar", "Próximo cobro", prox_val_txt, "#ffffff", prox_sub_txt)
            + '</div>'
        )
        st.markdown(kpis_html, unsafe_allow_html=True)

    with col_d_heat:
        # Calcular totales por mes del AÑO EN CURSO (cobrado + previsión pendiente)
        tot_mes = {m: 0.0 for m in range(1, 13)}
        solo_prev_mes = {m: False for m in range(1, 13)}
        df_dh_act = df_dh[df_dh["Fecha"].dt.year == anio_act] if not df_dh.empty else pd.DataFrame()
        df_prev_act_h = df_prev[df_prev["Año"] == anio_act] if not df_prev.empty else pd.DataFrame()

        for m_i in range(1, 13):
            v_cob_m = float(df_dh_act[df_dh_act["Fecha"].dt.month == m_i]["Dividendo Neto"].sum()) if not df_dh_act.empty else 0.0
            v_prv_m = float(df_prev_act_h[df_prev_act_h["Mes"] == m_i]["Importe Neto"].sum()) if not df_prev_act_h.empty else 0.0
            tot_mes[m_i] = v_cob_m + v_prv_m
            solo_prev_mes[m_i] = (v_cob_m <= 0.01 and v_prv_m > 0.01)

        suma_todos_meses = sum(tot_mes.values())
        vals_m_list = [v for v in tot_mes.values() if v > 0]
        v_min_m = min(vals_m_list) if vals_m_list else 0.0
        v_max_m = max(vals_m_list) if vals_m_list else 1.0

        def _color_mes_heat(val: float):
            if v_max_m <= v_min_m or val <= 0:
                return "#3e4146", "#d7dce2"
            t = (val - v_min_m) / (v_max_m - v_min_m)
            stops = [
                (0.00, (235, 64, 52)),   # rojo
                (0.32, (245, 118, 42)),  # naranja
                (0.62, (245, 224, 38)),  # amarillo vivo
                (0.82, (132, 224, 32)),  # lima
                (1.00, (14, 209, 38)),   # verde brillante
            ]
            for idx_s in range(len(stops) - 1):
                p0, c0 = stops[idx_s]
                p1, c1 = stops[idx_s + 1]
                if p0 <= t <= p1:
                    f = (t - p0) / max(p1 - p0, 1e-6)
                    r = int(round(c0[0] + (c1[0] - c0[0]) * f))
                    g = int(round(c0[1] + (c1[1] - c0[1]) * f))
                    b = int(round(c0[2] + (c1[2] - c0[2]) * f))
                    lum = 0.299 * r + 0.587 * g + 0.114 * b
                    fg = "#181a1d" if lum > 170 else "#ffffff"
                    return f"rgb({r},{g},{b})", fg
            return "rgb(14,209,38)", "#ffffff"

        celdas_html = []
        for m_i in range(1, 13):
            v_m = tot_mes[m_i]
            pct_m = (v_m / suma_todos_meses * 100.0) if suma_todos_meses > 0 else 0.0
            bg_c, fg_c = _color_mes_heat(v_m)
            mes_up = MESES_ES_CORTO[m_i].upper() + (" ○" if solo_prev_mes[m_i] else "")
            celdas_html.append(
                f'<div class="mes-heat-cell" style="background:{bg_c}; color:{fg_c};">'
                f'<div class="mes-heat-m">{mes_up}</div>'
                f'<div class="mes-heat-v">{fmt_dinero(v_m)}</div>'
                f'<div class="mes-heat-p">{fmt_es(pct_m, 1, sufijo=" %")}</div>'
                f'</div>'
            )

        heat_card_html = (
            '<div class="dash-card" style="padding:14px 16px; height:100%;">'
            '<div style="display:flex; justify-content:space-between; align-items:center;">'
            '<span class="chart-title">COBROS POR MES</span>'
            f'<span style="color:#c8cdd4; font-size:0.75rem; font-weight:600;">{anio_act} (cobrado + previsto)</span>'
            '</div>'
            f'<div class="mes-heat-grid">{"".join(celdas_html)}</div>'
            '</div>'
        )
        st.markdown(heat_card_html, unsafe_allow_html=True)

    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

    # --- BLOQUE CENTRAL: EVOLUCIÓN DE LOS COBROS (ANUAL / MENSUAL) ---
    with st.container(border=True):
        ev_h_l, ev_h_r = st.columns([4.5, 1.3], vertical_alignment="center")
        with ev_h_l:
            st.markdown(
                "<div class='chart-title'>EVOLUCIÓN DE LOS COBROS</div>"
                "<div style='font-size:0.78rem; color:#c8cdd4; margin-top:4px;'>"
                "<span style='color:#38bdf8;'>●</span> Cobrado &nbsp;&nbsp; "
                "<span style='color:#9aa0a8;'>●</span> Previsto hasta el 31 de diciembre"
                "</div>",
                unsafe_allow_html=True,
            )
        with ev_h_r:
            modo_ev_div = st.segmented_control(
                "Modo evolución dividendos",
                ["Mensual", "Anual"],
                default="Anual",
                label_visibility="collapsed",
                key="dash_div_ev_modo",
            ) or "Anual"

        if df_dh.empty and df_prev.empty:
            st.info("Aún no se han registrado cobros de dividendos en el rango de fechas de tus operaciones.")
        else:
            fig_ev_d = go.Figure()
            if modo_ev_div == "Anual":
                anual_map = {}
                if not df_dh.empty:
                    for yr_i, v_y in df_dh.groupby(df_dh["Fecha"].dt.year)["Dividendo Neto"].sum().items():
                        anual_map[int(yr_i)] = float(v_y)
                if anio_act not in anual_map and prevision_anio_act > 0:
                    anual_map[anio_act] = 0.0

                yrs_ord = sorted(anual_map.keys())
                x_yrs = [str(y) for y in yrs_ord]
                x_pos = list(range(len(yrs_ord)))
                y_cob = [anual_map[y] for y in yrs_ord]
                y_prev = [previsto_resto_anio if y == anio_act else 0.0 for y in yrs_ord]
                y_tot = [c + p for c, p in zip(y_cob, y_prev)]

                yoy_txts = [""]
                yoy_cols = ["#1fd655"]
                for i_y in range(1, len(y_tot)):
                    if y_tot[i_y - 1] > 0:
                        g_pct = ((y_tot[i_y] - y_tot[i_y - 1]) / y_tot[i_y - 1]) * 100.0
                        yoy_txts.append(fmt_es(g_pct, 1, signo=True, sufijo=" %"))
                        yoy_cols.append("#1fd655" if g_pct >= 0 else "#ff5252")
                    else:
                        yoy_txts.append("")
                        yoy_cols.append("#1fd655")

                bar_w = 0.28 if len(x_yrs) <= 5 else 0.48
                fig_ev_d.add_trace(go.Bar(
                    x=x_pos, y=y_cob, name="Cobrado",
                    customdata=x_yrs,
                    marker_color="#38bdf8", width=bar_w,
                    hovertemplate=f"<b>%{{customdata}}</b><br>Cobrado: %{{y:,.2f}} {sym}<extra></extra>",
                ))
                if any(p > 0.01 for p in y_prev):
                    fig_ev_d.add_trace(go.Bar(
                        x=x_pos, y=y_prev, name="Previsto",
                        customdata=x_yrs,
                        marker_color="#9aa0a8", width=bar_w,
                        hovertemplate=f"<b>%{{customdata}}</b><br>Previsto restante: %{{y:,.2f}} {sym}<extra></extra>",
                    ))

                for xp, y_top, txt_y, col_y in zip(x_pos, y_tot, yoy_txts, yoy_cols):
                    if txt_y:
                        fig_ev_d.add_annotation(
                            x=xp, y=y_top, text=f"<b>{txt_y}</b>",
                            showarrow=False, yshift=14,
                            font=dict(color=col_y, size=12),
                        )

                fig_ev_d.update_layout(
                    barmode="stack",
                    showlegend=False,
                    xaxis=dict(
                        tickmode="array",
                        tickvals=x_pos,
                        ticktext=x_yrs,
                        range=[-0.55, len(x_pos) - 0.45],
                        showgrid=False,
                        tickfont=dict(color="#c8cdd4", size=12),
                    ),
                )
            else:
                # Vista Mensual: comparativa lado a lado de TODOS los años mes a mes (Ene .. Dic)
                anios_disp = sorted(set(
                    ([int(y) for y in df_dh["Fecha"].dt.year.unique()] if not df_dh.empty else [])
                    + ([anio_act] if not df_prev.empty else [])
                ))
                paleta_anios = ["#64748b", "#8b5cf6", "#f59e0b", "#14b8a6", "#1fd655", "#38bdf8"]
                meses_lbl = [MESES_ES_CORTO[m].capitalize() for m in range(1, 13)]

                for idx_y, yr_i in enumerate(anios_disp):
                    vals_yr = []
                    for m_i in range(1, 13):
                        v_c = float(df_dh[(df_dh["Fecha"].dt.year == yr_i) & (df_dh["Fecha"].dt.month == m_i)]["Dividendo Neto"].sum()) if not df_dh.empty else 0.0
                        v_p = float(df_prev[(df_prev["Año"] == yr_i) & (df_prev["Mes"] == m_i)]["Importe Neto"].sum()) if (yr_i == anio_act and not df_prev.empty) else 0.0
                        vals_yr.append(v_c + v_p)

                    # El año actual siempre destaca en azul celeste brillante (#38bdf8)
                    col_yr = "#38bdf8" if yr_i == anio_act else paleta_anios[idx_y % (len(paleta_anios) - 1)]
                    fig_ev_d.add_trace(go.Bar(
                        x=meses_lbl,
                        y=vals_yr,
                        name=str(yr_i),
                        marker_color=col_yr,
                        hovertemplate=f"<b>{yr_i} (%{{x}})</b>: %{{y:,.2f}} {sym}<extra></extra>",
                    ))

                fig_ev_d.update_layout(
                    barmode="group",
                    bargap=0.22,
                    bargroupgap=0.06,
                    showlegend=True,
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0, font=dict(color="#d7dce2", size=12)),
                    hovermode="x unified",
                    xaxis=dict(type="category", showgrid=False, tickfont=dict(color="#c8cdd4", size=12)),
                )

            fig_ev_d.update_layout(
                template="plotly_dark",
                height=350,
                margin=dict(l=8, r=12, t=32, b=8),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                yaxis=dict(showgrid=True, gridcolor="rgba(255,255,255,0.06)", ticksuffix=f" {sym}", hoverformat=".2f", tickfont=dict(color="#c8cdd4", size=11)),
            )
            st.plotly_chart(fig_ev_d, use_container_width=True, config={"displayModeBar": False})

    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

    # --- BLOQUE INFERIOR 1: CALENDARIO ANUAL DESPLEGABLE 6x2 (IGUAL A LA CAPTURA) ---
    MESES_ES_LARGO = {
        1: "ENERO", 2: "FEBRERO", 3: "MARZO", 4: "ABRIL", 5: "MAYO", 6: "JUNIO",
        7: "JULIO", 8: "AGOSTO", 9: "SEPTIEMBRE", 10: "OCTUBRE", 11: "NOVIEMBRE", 12: "DICIEMBRE",
    }

    with st.container(border=True):
        anios_cal = sorted(set(
            ([int(y) for y in df_det["Año"].unique()] if not df_det.empty else [])
            + [anio_act]
        ))
        cal_c1, cal_c2, cal_c3 = st.columns([1.2, 2.8, 2.2], vertical_alignment="center")
        with cal_c1:
            anio_cal_sel = st.selectbox(
                "Año calendario",
                anios_cal,
                index=anios_cal.index(anio_act),
                label_visibility="collapsed",
                key="dash_div_cal_yr",
            )
        df_det_yr = df_det[df_det["Año"] == anio_cal_sel] if not df_det.empty else pd.DataFrame()
        df_prev_yr = df_prev[df_prev["Año"] == anio_cal_sel] if (not df_prev.empty and anio_cal_sel == anio_act) else pd.DataFrame()

        tot_cal_cob = float(df_det_yr["Dividendo Neto"].sum()) if not df_det_yr.empty else 0.0
        tot_cal_prev = float(df_prev_yr["Importe Neto"].sum()) if not df_prev_yr.empty else 0.0

        with cal_c2:
            st.markdown(f"<div class='chart-title' style='margin-top:2px;'>CALENDARIO {anio_cal_sel}</div>", unsafe_allow_html=True)
        with cal_c3:
            st.markdown(
                f"<div style='text-align:right; font-size:0.82rem; color:#c8cdd4;'>"
                f"<span style='color:#1fd655;'>●</span> Cobrado <b style='color:#ffffff;'>{fmt_dinero(tot_cal_cob)}</b>"
                f" &nbsp;&nbsp; <span style='color:#9aa0a8;'>○</span> Previsto <b style='color:#ffffff;'>{fmt_dinero(tot_cal_prev)}</b>"
                f"</div>",
                unsafe_allow_html=True,
            )

        # Calcular totales por mes para escalar las barras de progreso
        tot_cob_m = {}
        tot_prev_m = {}
        for m_i in range(1, 13):
            tot_cob_m[m_i] = float(df_det_yr[df_det_yr["Mes"] == m_i]["Dividendo Neto"].sum()) if not df_det_yr.empty else 0.0
            tot_prev_m[m_i] = float(df_prev_yr[df_prev_yr["Mes"] == m_i]["Importe Neto"].sum()) if not df_prev_yr.empty else 0.0
        max_mes_cal = max([tot_cob_m[m] + tot_prev_m[m] for m in range(1, 13)] + [1.0])

        cajas_cal = []
        for m_i in range(1, 13):
            items_mes = []
            if not df_det_yr.empty:
                sub_c = df_det_yr[df_det_yr["Mes"] == m_i].sort_values(["Dia", "Ticker"])
                for _, r_c in sub_c.iterrows():
                    items_mes.append((int(r_c["Dia"]), False, r_c["Ticker"], float(r_c["Dividendo Neto"])))
            if not df_prev_yr.empty:
                sub_p = df_prev_yr[df_prev_yr["Mes"] == m_i].sort_values(["Dia", "Ticker"])
                for _, r_p in sub_p.iterrows():
                    items_mes.append((int(r_p["Dia"]), True, r_p["Ticker"], float(r_p["Importe Neto"])))
            items_mes.sort(key=lambda x: (x[0], x[2]))

            vc = tot_cob_m[m_i]
            vp = tot_prev_m[m_i]
            vtot = vc + vp
            w_cob = (vc / max_mes_cal) * 100.0
            w_prev = (vp / max_mes_cal) * 100.0

            filas_html = []
            for dia_i, es_prev, tk_m, imp_m in items_mes:
                dot = '<span style="color:#9aa0a8;">○</span>' if es_prev else '<span style="color:#1fd655;">●</span>'
                filas_html.append(
                    f'<div class="cal-row">'
                    f'<span style="color:#9ea4ac; white-space:nowrap;">{dia_i} {MESES_ES_CORTO[m_i]} &nbsp;{dot} <b style="color:#ffffff;">{tk_m}</b></span>'
                    f'<span style="color:#e5e7eb; font-weight:700; font-variant-numeric:tabular-nums;">{fmt_dinero(imp_m)}</span>'
                    f'</div>'
                )
            cuerpo_cal = "".join(filas_html) if filas_html else '<div style="color:#6b7280; font-size:0.74rem;">Sin cobros</div>'
            n_cob = len(items_mes)
            lbl_cob = f"{n_cob} cobro" if n_cob == 1 else f"{n_cob} cobros"

            cajas_cal.append(
                f'<details class="cal-det">'
                f'<summary class="cal-sum">'
                f'<div class="cal-sum-top"><span class="cal-sum-m">{MESES_ES_LARGO[m_i]}</span><span class="cal-sum-tot">{fmt_dinero(vtot)}</span></div>'
                f'<div class="cal-sum-sub">{lbl_cob} ▾</div>'
                f'<div class="cal-bar-track"><div class="cal-bar-cob" style="width:{w_cob:.1f}%;"></div><div class="cal-bar-prev" style="width:{w_prev:.1f}%;"></div></div>'
                f'</summary>'
                f'<div class="cal-body">{cuerpo_cal}</div>'
                f'</details>'
            )

        st.markdown(f'<div class="cal-grid">{"".join(cajas_cal)}</div>', unsafe_allow_html=True)
        st.caption("Haz clic en cualquier mes para desplegar los cobros día a día. Lo previsto se estima según tus acciones actuales y el calendario histórico de pagos de cada empresa.")

    # --- BLOQUE INFERIOR 2: DIVIDENDOS POR EMPRESA (TREEMAP TÉRMICO IGUAL A LA CAPTURA) ---
    if not df_det.empty:
        st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)
        with st.container(border=True):
            de_l, de_r = st.columns([3.5, 2.5], vertical_alignment="center")
            with de_l:
                st.markdown("<div class='chart-title'>DIVIDENDOS POR EMPRESA</div>", unsafe_allow_html=True)
            with de_r:
                st.markdown("<div style='text-align:right; color:#c8cdd4; font-size:0.78rem;'>Total cobrado de cada empresa en cartera</div>", unsafe_allow_html=True)

            por_emp = df_det.groupby("Ticker")["Dividendo Neto"].sum().sort_values(ascending=False).reset_index()
            por_emp = por_emp[por_emp["Dividendo Neto"] > 0.01]
            tot_emp_div = float(por_emp["Dividendo Neto"].sum())

            if not por_emp.empty and tot_emp_div > 0:
                v_min_e = float(por_emp["Dividendo Neto"].min())
                v_max_e = float(por_emp["Dividendo Neto"].max())

                def _color_div_emp(val: float):
                    t = (val - v_min_e) / max(v_max_e - v_min_e, 1e-6)
                    # Escala térmica igual a la captura: rojo -> naranja -> amarillo -> lima -> verde brillante
                    stops = [
                        (0.00, (235, 64, 52)),
                        (0.25, (245, 130, 42)),
                        (0.50, (245, 224, 38)),
                        (0.75, (130, 226, 30)),
                        (1.00, (12, 212, 36)),
                    ]
                    for idx_s in range(len(stops) - 1):
                        p0, c0 = stops[idx_s]
                        p1, c1 = stops[idx_s + 1]
                        if p0 <= t <= p1:
                            f = (t - p0) / max(p1 - p0, 1e-6)
                            r = int(round(c0[0] + (c1[0] - c0[0]) * f))
                            g = int(round(c0[1] + (c1[1] - c0[1]) * f))
                            b = int(round(c0[2] + (c1[2] - c0[2]) * f))
                            lum = 0.299 * r + 0.587 * g + 0.114 * b
                            fg = "#181a1d" if lum > 175 else "#ffffff"
                            return f"rgb({r},{g},{b})", fg
                    return "rgb(12,212,36)", "#ffffff"

                labels_de, parents_de, vals_de, cols_de, txt_de, cust_de = [], [], [], [], [], []
                for _, r_e in por_emp.iterrows():
                    tk_e = r_e["Ticker"]
                    v_e = float(r_e["Dividendo Neto"])
                    pct_e = (v_e / tot_emp_div) * 100.0
                    bg_e, fg_e = _color_div_emp(v_e)
                    val_fmt = fmt_es(v_e, 0 if v_e >= 100 else 2, sufijo=f" {sym}") if not ocultar else f"••• {sym}"
                    pct_fmt = fmt_es(pct_e, 1, sufijo=" %")

                    labels_de.append(tk_e)
                    parents_de.append("")
                    vals_de.append(v_e)
                    cols_de.append(bg_e)
                    txt_de.append(
                        f"<span style='color:{fg_e}'><b>{tk_e}</b><br>"
                        f"<span style='font-size:0.84em'>{val_fmt}</span><br>"
                        f"<span style='font-size:0.66em; opacity:0.82'>{pct_fmt}</span></span>"
                    )
                    cust_de.append([tk_e, fmt_dinero(v_e), pct_fmt])

                fig_de = go.Figure(go.Treemap(
                    labels=labels_de,
                    parents=parents_de,
                    values=vals_de,
                    text=txt_de,
                    textinfo="text",
                    textposition="middle center",
                    textfont=dict(size=16, family="sans-serif"),
                    marker=dict(colors=cols_de, line=dict(color="#242628", width=2)),
                    tiling=dict(packing="squarify", pad=2),
                    customdata=cust_de,
                    hovertemplate=(
                        "<b>%{customdata[0]}</b><br>"
                        "Total cobrado: <b>%{customdata[1]}</b><br>"
                        "Peso en dividendos: <b>%{customdata[2]}</b>"
                        "<extra></extra>"
                    ),
                    hoverlabel=dict(bgcolor="#232528", bordercolor="rgba(255,255,255,0.20)", font=dict(color="#ffffff", size=13)),
                ))
                fig_de.update_layout(
                    template="plotly_dark",
                    height=380,
                    margin=dict(l=2, r=2, t=6, b=2),
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    uniformtext=dict(minsize=9, mode="hide"),
                )
                st.plotly_chart(fig_de, use_container_width=True, config={"displayModeBar": False})

# ==========================================
# VISTA 4: ANÁLISIS (CONCENTRACIÓN Y MAYORES GANADORES/PERDEDORES)
# ==========================================
elif vista_activa == "Análisis":
    df_pos = res["posiciones_df"]
    if df_pos.empty:
        st.info("No hay posiciones activas para analizar.")
    else:
        ca1, ca2 = st.columns(2)
        with ca1:
            st.markdown("##### 🛡️ Peso por posición (% de cartera)")
            top_p = df_pos.head(15).sort_values("Peso %", ascending=True)
            _w_txts = [fmt_es(v, 2, sufijo=" %") for v in top_p["Peso %"]]
            fig_w = go.Figure(go.Bar(
                y=top_p["Ticker"],
                x=[round(float(v), 2) for v in top_p["Peso %"]],
                orientation="h",
                marker_color="#1fd655",
                text=_w_txts,
                customdata=_w_txts,
                hovertemplate="<b>%{y}</b>: %{customdata}<extra></extra>",
                textposition="auto",
            ))
            fig_w.update_layout(template="plotly_dark", height=420, margin=dict(l=0, r=16, t=10, b=0), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", xaxis=dict(hoverformat=".2f"))
            st.plotly_chart(fig_w, use_container_width=True)
        with ca2:
            st.markdown("##### 🎯 Ganancia / Pérdida latente por empresa")
            ord_g = df_pos.sort_values("Ganancia Latente", ascending=True)
            _g_txts = [fmt_dinero(x, signo=True) for x in ord_g["Ganancia Latente"]]
            fig_g = go.Figure(go.Bar(
                y=ord_g["Ticker"],
                x=[round(float(x), 2) for x in ord_g["Ganancia Latente"]],
                orientation="h",
                marker_color=["#1fd655" if x >= 0 else "#ff5252" for x in ord_g["Ganancia Latente"]],
                text=_g_txts,
                customdata=_g_txts,
                hovertemplate="<b>%{y}</b>: %{customdata}<extra></extra>",
                textposition="auto",
            ))
            fig_g.update_layout(template="plotly_dark", height=420, margin=dict(l=0, r=16, t=10, b=0), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", xaxis=dict(hoverformat=".2f"))
            st.plotly_chart(fig_g, use_container_width=True)

# ==========================================
# VISTA 5: IRPF / VENTAS REALIZADAS
# ==========================================
elif vista_activa == "IRPF":
    st.markdown("#### 🧾 Registro de Ventas Realizadas (P/G para IRPF)")
    df_v = res["ventas_df"]
    if df_v.empty:
        st.info("No constan operaciones de venta en tu historial cargado (P/G realizadas: 0,00).")
    else:
        anios_v = ["Todos"] + [str(a) for a in sorted(df_v["Año"].unique(), reverse=True)]
        yr_sel = st.selectbox("Filtrar ejercicio fiscal:", anios_v)
        df_vf = df_v if yr_sel == "Todos" else df_v[df_v["Año"] == int(yr_sel)]
        tot_pg = float(df_vf["P/G Realizada"].sum())
        col_pg = "#1fd655" if tot_pg >= 0 else "#ff5252"
        st.markdown(
            f"<div class='dash-card' style='margin-bottom:14px;'><div class='kpi-label'>BALANCE DE VENTAS ({yr_sel})</div>"
            f"<div class='hero-big' style='color:{col_pg}; font-size:1.8rem;'>{fmt_dinero(tot_pg, signo=True)}</div></div>",
            unsafe_allow_html=True,
        )
        df_v_disp = pd.DataFrame([
            {
                "Fecha": r["Fecha"].strftime("%d/%m/%Y"),
                "Ticker": r["Ticker"],
                "Acciones": fmt_acciones(r["Acciones"]),
                "Coste": fmt_dinero(r["Coste"]),
                "Importe Venta": fmt_dinero(r["Importe Venta"]),
                "P/G Realizada": fmt_dinero(r["P/G Realizada"], signo=True),
                "Rentabilidad %": fmt_es(r["Rentabilidad %"], 2, signo=True, sufijo=" %"),
            }
            for _, r in df_vf.sort_values("Fecha", ascending=False).iterrows()
        ])
        st.dataframe(df_v_disp, use_container_width=True, hide_index=True)
