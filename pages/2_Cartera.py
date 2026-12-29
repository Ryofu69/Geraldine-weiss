import importlib
import io
import json
import os
import sys
from datetime import datetime
import warnings
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf

_ROOT_DIR_C = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT_DIR_C not in sys.path:
    sys.path.insert(0, _ROOT_DIR_C)
import cartera_utils
if getattr(cartera_utils, "CARTERA_UTILS_VERSION", 0) < 11:
    importlib.reload(cartera_utils)
from cartera_utils import (
    extraer_dividendos_broker,
    finalizar_y_deduplicar_divs,
    leer_archivo_cartera as _leer_archivo_cartera_util,
    normalizar_archivo_broker as _normalizar_archivo_broker_util,
)

warnings.filterwarnings('ignore')

st.set_page_config(page_title="Control de Cartera DGI", page_icon="💼", layout="wide")

# ==========================================
# GESTIÓN DE CONFIGURACIÓN DGR GUARDADA
# ==========================================
DGR_FILE = "dgr_config.json"

def cargar_dgr_guardados():
    if os.path.exists(DGR_FILE):
        try:
            with open(DGR_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def guardar_dgr_archivo(data):
    try:
        with open(DGR_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)
        return True
    except Exception:
        return False

# ==========================================
# UTILIDADES DE LIMPIEZA Y FORMATEO ESPAÑOL
# ==========================================
def limpiar_numero_europeo(val):
    if pd.isna(val) or val is None:
        return 0.0
    val_str = str(val).strip().replace('€', '').replace('$', '').replace('£', '').replace(' ', '')
    if '.' in val_str and ',' in val_str:
        val_str = val_str.replace('.', '').replace(',', '.')
    elif ',' in val_str:
        val_str = val_str.replace(',', '.')
    try:
        return float(val_str)
    except (ValueError, TypeError):
        return 0.0

def fmt_es(val, dec=2, signo=False, sufijo=""):
    """Convierte números a formato español: 1.234,56 € o +5,20%"""
    if pd.isna(val) or val is None:
        return f"0,{dec * '0'}{sufijo}"
    try:
        val = float(val)
    except (ValueError, TypeError):
        return str(val)
    s = f"{val:{'+' if signo else ''},.{dec}f}"
    s_es = s.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{s_es}{sufijo}"

def fmt_acciones(acc):
    try:
        acc_fl = float(acc)
        if acc_fl.is_integer():
            return f"{int(acc_fl)}"
        return fmt_es(acc_fl, 2).rstrip('0').rstrip(',')
    except Exception:
        return str(acc)

# ==========================================
# ESTILOS VISUALES DE TARJETAS
# ==========================================
st.markdown("""
<style>
.metric-box {
    background: rgba(255, 255, 255, 0.03);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 12px;
    padding: 14px 18px;
    margin-bottom: 12px;
}
.metric-title {
    color: #9e9e9e;
    font-size: 0.82rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}
.metric-val {
    font-size: 1.55rem;
    font-weight: 700;
    margin-top: 4px;
    margin-bottom: 2px;
}
.metric-sub {
    font-size: 0.82rem;
    font-weight: 500;
}
</style>
""", unsafe_allow_html=True)

# ==========================================
# ENTRADA DE DATOS (100% EN MEMORIA VOLÁTIL)
# ==========================================
st.title("💼 Panel de Rendimiento y Análisis DGI")
st.markdown("> *Privacidad garantizada: Historial y operaciones procesados exclusivamente en memoria temporal de sesión.*")

col_c1, col_c2 = st.columns(2)
with col_c1:
    metodo_carga = st.radio("¿Cómo quieres cargar tu cartera?", ["📝 Pegar Texto", "📂 Subir Archivo"], horizontal=True)
with col_c2:
    impuesto_cart = st.number_input("Retención media de dividendos (%)", value=19.0, step=0.5, key="imp_cart_p3")

net_factor = 1.0 - (impuesto_cart / 100.0)
df_ops = None

# Equivalencias directas para ISINs europeos/UK que Yahoo Search suele fallar o renombrar
ISIN_FALLBACK = {
    "GB00B24CGK77": "RKT.L",   # Reckitt Benckiser Group
    "GB00B10RZP78": "ULVR.L",  # Unilever
    "GB0002875804": "BATS.L",  # British American Tobacco
    "GB0002374006": "DGE.L",   # Diageo
    "GB0005603997": "LGEN.L",  # Legal & General
    "GB0003718474": "GAW.L",   # Games Workshop
    "GB0006731235": "ABF.L",   # Associated British Foods
    "GB0009895292": "AZN.L",   # AstraZeneca
    "NL0000395903": "WKL.AS",  # Wolters Kluwer
    "NL0011794037": "AD.AS",   # Ahold Delhaize
    "FR0000121014": "MC.PA",   # LVMH
    "DE0007664039": "VOW3.DE", # Volkswagen
    "DK0062498333": "NOV.DE",  # Novo Nordisk
    "ES0184262212": "VIS.MC",  # Viscofan
    "ES0173516115": "REP.MC",  # Repsol
    "ES0130960018": "ENG.MC",  # Enagás
    "ES0173093024": "RED.MC",  # Redeia
    "ES0112501012": "EBRO.MC", # Ebro Foods
    "ES0105027009": "LOG.MC",  # Logista
    "ES0144580Y14": "IBE.MC",  # Iberdrola
    "ES0148396007": "ITX.MC",  # Inditex
    "ES0130670112": "ELE.MC",  # Endesa
    "ES0183746314": "VID.MC",  # Vidrala
    "ES0124244E34": "MAP.MC",  # Mapfre
    "ES0139140174": "COL.MC",  # Colonial
    "ES0105046009": "AENA.MC", # Aena
    "ES0105630315": "CIE.MC",  # CIE Automotive
    "NL0015001FS8": "FER.MC",  # Ferrovial
}

def _es_isin(texto: str) -> bool:
    t = str(texto or "").strip().upper()
    return len(t) == 12 and t[:2].isalpha() and t[2:].isalnum()

@st.cache_data(ttl=86400, show_spinner=False)
def resolver_isin_a_ticker(isin: str, valor: str = "", mercado: str = "", divisa: str = "") -> str:
    """Resuelve automáticamente un ISIN (o nombre de valor) al ticker exacto de Yahoo Finance."""
    isin_c = str(isin or "").strip().upper()
    valor_c = str(valor or "").strip()
    merc_c = str(mercado or "").strip().upper()
    div_c = str(divisa or "").strip().upper()

    # 0) Diccionario de respaldo inmediato para ISINs problemáticos
    if isin_c in ISIN_FALLBACK:
        return ISIN_FALLBACK[isin_c]

    # Preferencia de sufijo según mercado / divisa / prefijo ISIN
    suf_pref = ""
    if "CONTINUO" in merc_c or "MADRID" in merc_c or "MCE" in merc_c or isin_c.startswith("ES"):
        suf_pref = ".MC"
    elif "XETRA" in merc_c or "FRANKFURT" in merc_c or (isin_c.startswith("DE") and div_c == "EUR"):
        suf_pref = ".DE"
    elif "PARIS" in merc_c or (isin_c.startswith("FR") and div_c == "EUR"):
        suf_pref = ".PA"
    elif "AMSTERDAM" in merc_c or (isin_c.startswith("NL") and div_c == "EUR"):
        suf_pref = ".AS"
    elif "LONDRES" in merc_c or "LONDON" in merc_c or "LSE" in merc_c or div_c in ("GBP", "GBX", "GBP.") or isin_c.startswith("GB"):
        suf_pref = ".L"
    elif "NYSE" in merc_c or "NASDAQ" in merc_c or div_c == "USD":
        suf_pref = ""

    def _elegir_mejor_quote(quotes):
        equities = [q for q in quotes if q.get("symbol") and q.get("quoteType") in ("EQUITY", "ETF", "MUTUALFUND", None)]
        if not equities:
            equities = [q for q in quotes if q.get("symbol")]
        if not equities:
            return None
        if suf_pref:
            for q in equities:
                if str(q["symbol"]).upper().endswith(suf_pref):
                    return str(q["symbol"]).upper()
        elif div_c == "USD" or "NYSE" in merc_c or "NASDAQ" in merc_c or isin_c.startswith("US"):
            for q in equities:
                if "." not in str(q["symbol"]):
                    return str(q["symbol"]).upper()
        return str(equities[0]["symbol"]).upper()

    # 1) Búsqueda exacta por ISIN
    if _es_isin(isin_c):
        try:
            q_isin = yf.Search(isin_c, max_results=6).quotes
            sym_res = _elegir_mejor_quote(q_isin or [])
            if sym_res:
                return sym_res
        except Exception:
            pass

    # 2) Respaldo por nombre del valor (completo y versión limpia si está truncado)
    if valor_c and len(valor_c) >= 2 and not _es_isin(valor_c):
        candidatos_busqueda = [valor_c]
        palabras_ruido = {"INC", "CORP", "PLC", "SA", "NV", "AG", "LTD", "CO", "ORD", "CLASS", "CL", "SHS", "NEW"}
        tokens = [w for w in valor_c.replace("-", " ").replace(".", " ").split() if w.upper() not in palabras_ruido]
        if tokens:
            corto = " ".join(tokens[:2])
            if corto.lower() != valor_c.lower() and len(corto) >= 3:
                candidatos_busqueda.append(corto)
        for q_txt in candidatos_busqueda:
            try:
                q_val = yf.Search(q_txt, max_results=6).quotes
                sym_res = _elegir_mejor_quote(q_val or [])
                if sym_res:
                    return sym_res
            except Exception:
                continue

    return isin_c or valor_c.upper()


def parsear_fecha_mixta(serie: pd.Series) -> pd.Series:
    """Parsea correctamente fechas ISO (YYYY-MM-DD) y europeas (DD/MM/YYYY) sin invertir mes y día."""
    s = serie.astype(str).str.strip()
    es_iso = s.str.match(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}")
    res = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
    if es_iso.any():
        res.loc[es_iso] = pd.to_datetime(s.loc[es_iso], errors="coerce", dayfirst=False)
    if (~es_iso).any():
        res.loc[~es_iso] = pd.to_datetime(s.loc[~es_iso], errors="coerce", dayfirst=True)
    return res


def aplanar_columnas_df(df_leido: pd.DataFrame) -> pd.DataFrame:
    """Aplana encabezados MultiIndex (como tablas HTML de brókers con doble fila de cabecera)."""
    df_leido = df_leido.copy()
    if isinstance(df_leido.columns, pd.MultiIndex):
        nuevas = []
        vistos = {}
        for col_tuple in df_leido.columns:
            partes = [str(p).strip() for p in col_tuple if pd.notna(p) and str(p).strip() and not str(p).strip().startswith("Unnamed")]
            if len(partes) >= 2 and partes[0].lower() == "fechas":
                nombre = f"Fecha {partes[1]}"
            elif len(partes) >= 2 and partes[0].lower() in ("operación", "operacion") and partes[1].lower().startswith(("operación", "operacion")):
                nombre = "Tipo Operación" if "." in partes[1] else "ID Operación"
            elif len(partes) >= 2 and partes[0].lower() == partes[1].lower():
                nombre = partes[0]
            else:
                nombre = " ".join(dict.fromkeys(partes)) if partes else "Col"
            if nombre in vistos:
                vistos[nombre] += 1
                nombre = f"{nombre}_{vistos[nombre]}"
            else:
                vistos[nombre] = 0
            nuevas.append(nombre)
        df_leido.columns = nuevas
    else:
        df_leido.columns = [str(c).strip() for c in df_leido.columns]
    return df_leido


def leer_archivo_cartera(archivo):
    """Lee CSV, XLSX o XLS (binario xlrd, tabla HTML disfrazada de .xls o texto delimitado)."""
    nombre = archivo.name.lower()
    raw_bytes = archivo.getvalue()
    df_leido = None

    if nombre.endswith(".xlsx"):
        df_leido = pd.read_excel(io.BytesIO(raw_bytes), engine="openpyxl", dtype=str)
    elif nombre.endswith(".xls"):
        try:
            df_leido = pd.read_excel(io.BytesIO(raw_bytes), engine="xlrd", dtype=str)
        except Exception:
            df_leido = None
        if df_leido is None or df_leido.empty:
            for enc in ("utf-8", "latin-1", "cp1252"):
                try:
                    tablas = pd.read_html(io.BytesIO(raw_bytes), encoding=enc)
                    if tablas:
                        df_leido = max(tablas, key=lambda t: t.shape[0] * t.shape[1])
                        break
                except Exception:
                    continue
        if df_leido is None or df_leido.empty:
            for enc in ("utf-8", "latin-1", "cp1252"):
                try:
                    df_leido = pd.read_csv(io.BytesIO(raw_bytes), sep=None, engine="python", encoding=enc, dtype=str)
                    break
                except Exception:
                    continue
    else:
        for enc in ("utf-8", "latin-1", "cp1252"):
            try:
                df_leido = pd.read_csv(io.BytesIO(raw_bytes), sep=None, engine="python", encoding=enc, dtype=str)
                break
            except Exception:
                continue

    if df_leido is None or df_leido.empty:
        raise ValueError(f"No se pudo interpretar la tabla dentro de {archivo.name}.")

    df_leido = aplanar_columnas_df(df_leido)

    # Buscar la fila de cabecera real si el archivo tiene filas informativas arriba
    palabras_clave = (
        "fecha", "date", "time", "ticker", "symbol", "valor", "product", "instrument",
        "título", "titulo", "operaci", "tipo", "action", "side", "precio", "price",
        "cantidad", "quantity", "qty", "shares", "acciones", "isin", "importe", "total"
    )
    cols_str = " ".join(str(c).lower() for c in df_leido.columns)
    coincidencias_top = sum(1 for p in palabras_clave if p in cols_str)
    if coincidencias_top < 2:
        for idx_r in range(min(15, len(df_leido))):
            fila_txt = " ".join(str(v).lower() for v in df_leido.iloc[idx_r].values if pd.notna(v))
            if sum(1 for p in palabras_clave if p in fila_txt) >= 3:
                nuevas_cols = [str(v).strip() if pd.notna(v) and str(v).strip() else f"Col_{j}" for j, v in enumerate(df_leido.iloc[idx_r].values)]
                df_leido = df_leido.iloc[idx_r + 1:].copy()
                df_leido.columns = nuevas_cols
                df_leido = df_leido.reset_index(drop=True)
                break

    return df_leido.astype(str)


def normalizar_archivo_broker(df_raw: pd.DataFrame, etiqueta_origen: str = "archivo") -> pd.DataFrame:
    """
    Extrae ÚNICAMENTE lo imprescindible de cualquier bróker (Renta 4, DEGIRO, IBKR,
    Trade Republic, MyInvestor, ING, Trading 212, CSV manual...):
      Fecha, Ticker, Operacion (Compra/Venta), Acciones, Precio
    Ignora columnas extra del bróker y descarta filas que no sean compras/ventas.
    """
    df = df_raw.copy()
    cols = list(df.columns)

    def _buscar_col(patrones_exactos, patrones_contiene, excluir=()):
        for c in cols:
            cl = str(c).strip().lower()
            if any(ex in cl for ex in excluir):
                continue
            if cl in patrones_exactos:
                return c
        for c in cols:
            cl = str(c).strip().lower()
            if any(ex in cl for ex in excluir):
                continue
            if any(p in cl for p in patrones_contiene):
                return c
        return None

    col_fecha = _buscar_col(
        ("fecha operación", "fecha operacion", "fecha", "date", "trade date", "date/time", "datetime", "time"),
        ("fech", "date", "time"),
        excluir=("liquid", "settle", "valor", "value"),
    )
    col_ticker_dir = _buscar_col(
        ("ticker", "symbol", "símbolo", "simbolo"),
        ("tick", "symbol", "símbolo", "simbolo"),
    )
    col_isin = _buscar_col(("isin",), ("isin",))
    col_valor = _buscar_col(
        ("valor", "producto", "product", "instrument", "name", "empresa", "activo", "description"),
        ("valor", "product", "instrument", "empresa", "activo"),
        excluir=("fecha", "date", "importe", "total", "market"),
    )
    col_oper = _buscar_col(
        ("tipo operación", "tipo operacion", "operacion", "operación", "action", "side", "type", "tipo", "buy/sell"),
        ("tipo oper", "oper", "action", "side", "movim", "sentido", "tipo"),
        excluir=("fech", "date", "id ", "order", "núm", "num"),
    )
    # Descartar col_oper si contiene solo IDs numéricos
    if col_oper is not None:
        muestra = df[col_oper].dropna().astype(str).str.strip().head(15)
        if not muestra.empty and muestra.str.match(r"^\d+(\.0)?$").all():
            col_oper = None

    col_acc = _buscar_col(
        ("acciones", "títulos/nominal", "titulos/nominal", "títulos", "titulos", "cantidad", "quantity", "qty", "shares", "no. of shares", "unidades"),
        ("título", "titulo", "acc", "cant", "quant", "qty", "share", "unidad"),
        excluir=("precio", "price", "importe", "total", "valor"),
    )
    col_prec = _buscar_col(
        ("precio neto", "precio", "price", "t. price", "price / share", "precio ejecución", "precio ejecucion", "curso", "cotización"),
        ("precio", "price", "coste unit", "cotiz"),
        excluir=("total", "importe", "amount"),
    )
    col_imp = _buscar_col(
        ("importe neto", "importe", "total", "amount", "proceeds", "valor neto"),
        ("importe", "amount", "proceeds"),
    )
    col_merc = _buscar_col(("mercado", "market", "exchange", "bolsa"), ("mercad", "exchange", "bolsa"))
    col_div = _buscar_col(("divisa", "moneda", "currency", "ccy"), ("divisa", "moneda", "curr"))

    # Activo principal: Ticker directo > ISIN > Valor/Producto
    col_activo = col_ticker_dir or col_isin or col_valor

    # Si falta alguno de los 4 campos básicos (Fecha, Activo, Acciones, Precio/Importe), pedir mapeo manual solo para este archivo
    necesita_manual = (col_fecha is None) or (col_activo is None) or (col_acc is None) or (col_prec is None and col_imp is None)
    if necesita_manual:
        st.warning(f"⚠️ Formato no reconocido automáticamente en **{etiqueta_origen}**. Selecciona las columnas imprescindibles:")
        c_key = f"map_{abs(hash(etiqueta_origen)) % 100000}"
        mc1, mc2, mc3, mc4, mc5 = st.columns(5)
        def _idx(c_sel):
            return cols.index(c_sel) if c_sel in cols else 0
        with mc1:
            col_fecha = st.selectbox("Fecha", cols, index=_idx(col_fecha), key=f"{c_key}_f")
        with mc2:
            col_activo = st.selectbox("Ticker / ISIN / Valor", cols, index=_idx(col_activo), key=f"{c_key}_t")
        with mc3:
            op_opts = ["(Por signo de Acciones / Todas Compra)"] + cols
            op_idx = (cols.index(col_oper) + 1) if col_oper in cols else 0
            op_sel = st.selectbox("Operación", op_opts, index=op_idx, key=f"{c_key}_o")
            col_oper = None if op_sel.startswith("(") else op_sel
        with mc4:
            col_acc = st.selectbox("Acciones", cols, index=_idx(col_acc), key=f"{c_key}_a")
        with mc5:
            col_prec = st.selectbox("Precio unitario", cols, index=_idx(col_prec or col_imp), key=f"{c_key}_p")

    acc_raw = df[col_acc].apply(limpiar_numero_europeo)
    if col_prec is not None:
        prec_num = df[col_prec].apply(limpiar_numero_europeo).abs()
    else:
        imp_num = df[col_imp].apply(limpiar_numero_europeo).abs()
        prec_num = np.where(acc_raw.abs() > 0, imp_num / acc_raw.abs(), 0.0)

    if col_oper is not None:
        op_txt = df[col_oper].astype(str).str.strip().str.upper()
        es_excluida = op_txt.str.contains(
            r"DIVID|CUPON|CUPÓN|PRIMA|DERECHO|TRASPASO|CANJE|FUSI[OÓ]N|ESCISI[OÓ]N|SPLIT|REEMBOLSO|BAJA|ALTA|IMPUESTO|RETENCI|COMISI|CANON|INGRESO|REINTEGRO|LIQUIDACI",
            regex=True,
            na=False,
        )
        es_compra = (~es_excluida) & op_txt.str.contains(r"\b(?:COMPRA|BUY|MARKET BUY|LIMIT BUY)\b", regex=True, na=False)
        es_venta = (~es_excluida) & op_txt.str.contains(r"\b(?:VENTA|SELL|MARKET SELL|LIMIT SELL)\b", regex=True, na=False)
        oper_norm = pd.Series("", index=df.index, dtype=str)
        oper_norm.loc[es_compra] = "Compra"
        oper_norm.loc[es_venta] = "Venta"
    else:
        # Brókers como DEGIRO o IBKR sin columna de tipo: signo negativo = Venta, positivo = Compra
        oper_norm = pd.Series(np.where(acc_raw < 0, "Venta", "Compra"), index=df.index, dtype=str)

    out = pd.DataFrame({
        "Fecha": parsear_fecha_mixta(df[col_fecha]),
        "Ticker": df[col_activo].astype(str).str.strip().str.upper(),
        "Operacion": oper_norm,
        "Acciones": acc_raw.abs(),
        "Precio": pd.Series(prec_num, index=df.index, dtype=float),
    })

    # Pistas mínimas temporales solo si hace falta resolver un ISIN a Ticker Yahoo
    if col_isin is not None and col_ticker_dir is None:
        out["_ISIN"] = df[col_isin].astype(str).str.strip().str.upper()
    else:
        out["_ISIN"] = np.where(out["Ticker"].apply(_es_isin), out["Ticker"], "")
    out["_Valor"] = df[col_valor].astype(str).str.strip() if col_valor is not None else ""
    out["_Mercado"] = df[col_merc].astype(str).str.strip() if col_merc is not None else ""
    out["_Divisa"] = df[col_div].astype(str).str.strip() if col_div is not None else ""

    # Quedarse estrictamente con Compras y Ventas válidas (descarta dividendos, impuestos, traspasos, totales...)
    out = out[out["Operacion"].isin(["Compra", "Venta"])].copy()
    out = out.dropna(subset=["Fecha", "Ticker", "Acciones", "Precio"])
    out = out[(out["Ticker"] != "") & (out["Ticker"] != "NAN") & (out["Acciones"] > 0) & (out["Precio"] > 0)]
    return out.reset_index(drop=True)


df_divs_capturados = pd.DataFrame()
hay_cartera_previa = isinstance(st.session_state.get("cartera_df_ops"), pd.DataFrame) and not st.session_state["cartera_df_ops"].empty
sumar_a_existente = False

if metodo_carga == "📂 Subir Archivo":
    if hay_cartera_previa:
        sumar_a_existente = st.checkbox(
            f"➕ Sumar archivos subidos a la cartera ya cargada ({len(st.session_state['cartera_df_ops'])} operaciones)",
            value=True,
            key="cart_sumar_prev",
        )
    archivos_subidos = st.file_uploader(
        "Sube uno o varios historiales de cualquier bróker (CSV, XLSX, XLS u ODS — se extrae solo Fecha, Ticker/ISIN, Compra/Venta, Acciones y Precio)",
        type=["csv", "xlsx", "xls", "xlsm", "ods"],
        accept_multiple_files=True,
    )
    if archivos_subidos:
        dfs_norm = []
        dfs_divs = []
        for arch in archivos_subidos:
            try:
                df_tmp = _leer_archivo_cartera_util(arch)
                if df_tmp is not None and not df_tmp.empty:
                    df_d_br = extraer_dividendos_broker(df_tmp)
                    tiene_divs_arch = (not df_d_br.empty)
                    df_n = _normalizar_archivo_broker_util(df_tmp, etiqueta_origen=arch.name, key_prefix="cart_map")
                    if not df_n.empty:
                        df_n["Divs_En_Hoja"] = tiene_divs_arch
                        dfs_norm.append(df_n)
                    else:
                        st.warning(f"⚠️ **{arch.name}** leído, pero no se detectaron filas válidas de Compra/Venta.")
                    if tiene_divs_arch:
                        dfs_divs.append(df_d_br)
            except Exception as e:
                st.error(f"Error al leer **{arch.name}**: {e}")
        if dfs_norm:
            df_ops = pd.concat(dfs_norm, ignore_index=True)
            if sumar_a_existente and hay_cartera_previa:
                df_prev = st.session_state["cartera_df_ops"].copy()
                df_ops = pd.concat([df_prev, df_ops], ignore_index=True)
        if dfs_divs:
            df_divs_capturados = pd.concat(dfs_divs, ignore_index=True)
            if sumar_a_existente and isinstance(st.session_state.get("cartera_df_divs_broker"), pd.DataFrame) and not st.session_state["cartera_df_divs_broker"].empty:
                df_divs_capturados = pd.concat([st.session_state["cartera_df_divs_broker"], df_divs_capturados], ignore_index=True)
        elif sumar_a_existente and isinstance(st.session_state.get("cartera_df_divs_broker"), pd.DataFrame) and not st.session_state["cartera_df_divs_broker"].empty:
            df_divs_capturados = st.session_state["cartera_df_divs_broker"].copy()
else:
    st.info("Pega directamente tu historial. Encabezados: Fecha, Ticker, Operacion, Acciones, Precio (admite comas europeas y tabuladores de Excel).")
    texto_csv = st.text_area(
        "Pega aquí tus transacciones:",
        value="",
        height=140,
        placeholder="Fecha,Ticker,Operacion,Acciones,Precio\n01/01/2024,TICKER,Compra,10,25.50"
    )
    if texto_csv and texto_csv.strip():
        try:
            df_raw_txt = pd.read_csv(io.StringIO(texto_csv.strip()), sep=None, engine='python', dtype=str)
            df_ops = normalizar_archivo_broker(df_raw_txt, etiqueta_origen="Texto pegado")
        except Exception as e:
            st.error(f"Error al leer el texto pegado: {e}")

# Si no se subieron archivos en esta pestaña pero ya hay cartera en memoria (p. ej. desde Dashboard Cartera), reutilizarla
usando_memoria_compartida = False
if (df_ops is None or df_ops.empty) and isinstance(st.session_state.get("cartera_df_ops"), pd.DataFrame) and not st.session_state["cartera_df_ops"].empty:
    df_ops = st.session_state["cartera_df_ops"].copy()
    usando_memoria_compartida = True
    st.info(f"🔗 Usando la cartera ya cargada en sesión (**{len(df_ops)} operaciones**, {df_ops['Ticker'].nunique()} empresas). Puedes subir nuevos archivos arriba para reemplazarla.")

# ==========================================
# MOTOR DE PROCESAMIENTO (MULTI-BRÓKER: SOLO DATOS IMPRESCINDIBLES)
# ==========================================
if df_ops is not None and not df_ops.empty:
    try:
        # 1) Resolver automáticamente cualquier ISIN detectado a Ticker de Yahoo Finance
        if "_ISIN" in df_ops.columns:
            mask_isin = df_ops["_ISIN"].astype(str).apply(_es_isin)
        else:
            mask_isin = pd.Series(False, index=df_ops.index)
        if mask_isin.any():
            pares_unicos = (
                df_ops.loc[mask_isin, ["_ISIN", "_Valor", "_Mercado", "_Divisa"]]
                .drop_duplicates(subset=["_ISIN"])
            )
            mapa_isin_tk = {}
            with st.spinner(f"Identificando {len(pares_unicos)} empresas por ISIN en Yahoo Finance..."):
                for _, r_p in pares_unicos.iterrows():
                    isin_v = str(r_p["_ISIN"]).strip().upper()
                    mapa_isin_tk[isin_v] = resolver_isin_a_ticker(
                        isin_v,
                        str(r_p.get("_Valor", "")),
                        str(r_p.get("_Mercado", "")),
                        str(r_p.get("_Divisa", "")),
                    )

            # Permitir corregir o excluir cualquier ticker manualmente si un bróker trae un ISIN raro
            with st.expander(f"🔗 Equivalencias ISIN → Ticker ({len(mapa_isin_tk)} empresas — editable si alguna falla)", expanded=False):
                df_eq_base = pd.DataFrame([
                    {
                        "ISIN": k,
                        "Nombre (bróker)": str(pares_unicos.loc[pares_unicos["_ISIN"] == k, "_Valor"].iloc[0]),
                        "Ticker Yahoo": v,
                    }
                    for k, v in sorted(mapa_isin_tk.items(), key=lambda x: x[1])
                ])
                df_eq_edit = st.data_editor(
                    df_eq_base,
                    use_container_width=True,
                    hide_index=True,
                    disabled=["ISIN", "Nombre (bróker)"],
                    key="editor_isin_ticker",
                )
                mapa_isin_tk = {
                    str(r["ISIN"]).strip().upper(): str(r["Ticker Yahoo"]).strip().upper()
                    for _, r in df_eq_edit.iterrows()
                    if str(r["Ticker Yahoo"]).strip()
                }

            df_ops.loc[mask_isin, "Ticker"] = df_ops.loc[mask_isin, "_ISIN"].map(mapa_isin_tk).fillna(df_ops.loc[mask_isin, "Ticker"])
            if not df_divs_capturados.empty and "_ISIN" in df_divs_capturados.columns:
                mask_d_isin = df_divs_capturados["_ISIN"].astype(str).apply(_es_isin)
                if mask_d_isin.any():
                    # Resolver también ISINs que solo aparezcan en filas de dividendos
                    for _, r_dp in df_divs_capturados.loc[mask_d_isin, ["_ISIN", "_Valor", "_Mercado", "_Divisa"]].drop_duplicates(subset=["_ISIN"]).iterrows():
                        iv_d = str(r_dp["_ISIN"]).strip().upper()
                        if iv_d not in mapa_isin_tk:
                            mapa_isin_tk[iv_d] = resolver_isin_a_ticker(
                                iv_d, str(r_dp.get("_Valor", "")), str(r_dp.get("_Mercado", "")), str(r_dp.get("_Divisa", ""))
                            )
                    df_divs_capturados.loc[mask_d_isin, "Ticker"] = df_divs_capturados.loc[mask_d_isin, "_ISIN"].map(mapa_isin_tk).fillna(df_divs_capturados.loc[mask_d_isin, "Ticker"])

        # 2) Reducir estrictamente a las 5 columnas imprescindibles (preservando Divs_En_Hoja si existe) y deduplicar entre archivos/brókers
        _cols_keep = ["Fecha", "Ticker", "Operacion", "Acciones", "Precio"] + (["Divs_En_Hoja"] if "Divs_En_Hoja" in df_ops.columns else [])
        df_ops = df_ops[_cols_keep].copy()
        if "Divs_En_Hoja" in df_ops.columns:
            df_ops["Divs_En_Hoja"] = df_ops["Divs_En_Hoja"].fillna(False).astype(bool)
        df_ops["Ticker"] = df_ops["Ticker"].astype(str).str.strip().str.upper()
        df_ops = df_ops[(df_ops["Ticker"] != "") & (df_ops["Ticker"] != "NAN") & (df_ops["Acciones"] > 0)]

        n_antes_dedup = len(df_ops)
        df_ops["_f_key"] = df_ops["Fecha"].dt.strftime("%Y-%m-%d")
        df_ops["_a_key"] = df_ops["Acciones"].round(6)
        df_ops["_p_key"] = df_ops["Precio"].round(6)
        df_ops = df_ops.drop_duplicates(subset=["_f_key", "Ticker", "Operacion", "_a_key", "_p_key"], keep="first")
        df_ops = df_ops.drop(columns=["_f_key", "_a_key", "_p_key"]).sort_values("Fecha").reset_index(drop=True)
        n_dups_elim = n_antes_dedup - len(df_ops)
        if n_dups_elim > 0:
            st.caption(f"🧹 {n_dups_elim} operaciones duplicadas eliminadas automáticamente al unir archivos.")

        if df_ops.empty:
            st.warning("No hay transacciones válidas de Compra o Venta registradas.")
        else:
            # Guardar en memoria de sesión compartida para el Dashboard Cartera (sin escribir a disco)
            st.session_state["cartera_df_ops"] = df_ops.copy()
            st.session_state["cartera_retencion"] = float(impuesto_cart)
            if not usando_memoria_compartida:
                if not df_divs_capturados.empty:
                    st.session_state["cartera_df_divs_broker"] = finalizar_y_deduplicar_divs(df_divs_capturados)
                else:
                    st.session_state["cartera_df_divs_broker"] = pd.DataFrame()
            df_ops_global = df_ops.copy()
            tickers_global = sorted(df_ops_global['Ticker'].unique().tolist())

            años_unicos = sorted(df_ops['Fecha'].dt.year.dropna().unique())
            opciones_año = ["Todo el Historial"] + [str(int(a)) for a in años_unicos]
            opciones_ticker = ["Todas las Empresas"] + tickers_global

            st.divider()
            st.markdown("#### 🎯 Filtros Analíticos de Cartera")
            col_f1, col_f2 = st.columns(2)
            with col_f1: año_filtro = st.selectbox("📅 Selecciona Año de Compra (Modo Añada):", opciones_año)
            with col_f2: ticker_filtro = st.selectbox("🏢 Selecciona Empresa a Inspeccionar:", opciones_ticker)

            if año_filtro != "Todo el Historial":
                df_ops = df_ops[(df_ops['Fecha'].dt.year == int(año_filtro)) & (df_ops['Operacion'] == 'Compra')]
            if ticker_filtro != "Todas las Empresas":
                df_ops = df_ops[df_ops['Ticker'] == ticker_filtro]

            if df_ops.empty:
                st.warning("No hay operaciones válidas con los filtros seleccionados.")
            else:
                min_date_global = df_ops_global['Fecha'].min()

                dict_historicos = {}
                dict_dividendos = {}
                dict_forward_div = {}
                dict_dgr_sugerido = {}
                dict_meses_pago = {}
                dict_currency = {}

                with st.spinner("Descargando precios de mercado, dividendos e historial FX..."):
                    for t in tickers_global:
                        try:
                            tk = yf.Ticker(t)
                            hist = tk.history(start=min_date_global, auto_adjust=False)
                            if not hist.empty:
                                hist.index = hist.index.tz_localize(None).normalize()
                                hist = hist[~hist.index.duplicated(keep='last')]

                                if 'Dividends' in hist.columns and hist['Dividends'].sum() > 0:
                                    divs_finales = hist['Dividends']
                                else:
                                    divs_reales = tk.dividends
                                    if not divs_reales.empty:
                                        try:
                                            divs_reales.index = divs_reales.index.tz_localize(None).normalize()
                                        except Exception:
                                            pass
                                        divs_reales = divs_reales[~divs_reales.index.duplicated(keep='last')]
                                        divs_finales = divs_reales[divs_reales.index >= min_date_global]
                                    else:
                                        divs_finales = pd.Series(dtype=float)

                                info_tk = tk.info or {}
                                curr_tk = info_tk.get('currency', 'USD')
                                dict_currency[t] = curr_tk
                                es_uk = (curr_tk == 'GBp')
                                if es_uk:
                                    hist['Close'] = hist['Close'] / 100.0
                                    if not divs_finales.empty:
                                        divs_finales = divs_finales / 100.0

                                dict_historicos[t] = hist['Close']
                                dict_dividendos[t] = divs_finales

                                f_div = info_tk.get('dividendRate', info_tk.get('trailingAnnualDividendRate', 0.0))
                                if f_div is None or f_div == 0.0:
                                    f_div = divs_finales.tail(4).sum() if len(divs_finales) >= 4 else (divs_finales.iloc[-1] * 4 if not divs_finales.empty else 0.0)
                                if es_uk and f_div > 0:
                                    f_div = f_div / 100.0
                                dict_forward_div[t] = f_div

                                # ============================================================
                                # CÁLCULO DGR PURO Y MESES DE PAGO (SIN CONFLICTO DE TIMEZONE)
                                # ============================================================
                                div_hist_full = tk.dividends
                                if not div_hist_full.empty:
                                    try:
                                        div_hist_full.index = div_hist_full.index.tz_localize(None).normalize()
                                    except Exception:
                                        pass
                                    div_hist_full = div_hist_full[~div_hist_full.index.duplicated(keep='last')]

                                # Detección de meses de pago
                                if not div_hist_full.empty:
                                    cutoff_date = pd.Timestamp.now().normalize() - pd.DateOffset(years=2)
                                    div_recientes = div_hist_full[div_hist_full.index >= cutoff_date]
                                    if div_recientes.empty:
                                        div_recientes = div_hist_full.tail(4)
                                    meses_detectados = sorted(div_recientes.index.month.unique().tolist())
                                    dict_meses_pago[t] = meses_detectados if meses_detectados else [1, 7]
                                else:
                                    dict_meses_pago[t] = [1, 7]

                                # Cálculo de DGR (mínimo 5A y 12A)
                                dgr_calc = 0.0
                                if not div_hist_full.empty and len(div_hist_full) >= 2:
                                    divs_anuales = div_hist_full.groupby(div_hist_full.index.year).sum()
                                    año_act = datetime.now().year
                                    if f_div > 0:
                                        divs_anuales[año_act] = f_div

                                    divs_anuales = divs_anuales.sort_index()
                                    div_actual = divs_anuales.get(año_act, divs_anuales.iloc[-1])

                                    dgr_5y = None
                                    dgr_12y = None

                                    año_5 = año_act - 5
                                    if año_5 in divs_anuales.index and divs_anuales[año_5] > 0 and div_actual > 0:
                                        dgr_5y = ((div_actual / divs_anuales[año_5]) ** (1.0 / 5.0) - 1.0) * 100.0
                                    elif len(divs_anuales) >= 6 and divs_anuales.iloc[-6] > 0 and div_actual > 0:
                                        dgr_5y = ((div_actual / divs_anuales.iloc[-6]) ** (1.0 / 5.0) - 1.0) * 100.0

                                    año_12 = año_act - 12
                                    if año_12 in divs_anuales.index and divs_anuales[año_12] > 0 and div_actual > 0:
                                        dgr_12y = ((div_actual / divs_anuales[año_12]) ** (1.0 / 12.0) - 1.0) * 100.0
                                    elif len(divs_anuales) >= 13 and divs_anuales.iloc[-13] > 0 and div_actual > 0:
                                        dgr_12y = ((div_actual / divs_anuales.iloc[-13]) ** (1.0 / 12.0) - 1.0) * 100.0
                                    elif len(divs_anuales) >= 8 and divs_anuales.iloc[0] > 0 and div_actual > 0:
                                        n_disp = len(divs_anuales) - 1
                                        dgr_12y = ((div_actual / divs_anuales.iloc[0]) ** (1.0 / n_disp) - 1.0) * 100.0

                                    if dgr_5y is not None and dgr_12y is not None:
                                        dgr_calc = min(dgr_5y, dgr_12y)
                                    elif dgr_5y is not None:
                                        dgr_calc = dgr_5y
                                    elif dgr_12y is not None:
                                        dgr_calc = dgr_12y

                                dict_dgr_sugerido[t] = dgr_calc
                        except Exception:
                            pass

                # Omitir con aviso los tickers/ISINs sin cotización en Yahoo Finance (evita errores de índice)
                tickers_sin_datos = [t for t in tickers_global if t not in dict_historicos]
                if tickers_sin_datos:
                    st.warning(
                        f"⚠️ Sin datos de cotización en Yahoo Finance para: **{', '.join(tickers_sin_datos)}**. "
                        "Se han omitido temporalmente (puedes corregir su ticker arriba en *Equivalencias ISIN → Ticker*)."
                    )

                tickers_global = [t for t in tickers_global if t in dict_historicos]
                df_ops_global = df_ops_global[df_ops_global['Ticker'].isin(tickers_global)].copy()
                df_ops = df_ops[df_ops['Ticker'].isin(tickers_global)].copy()
                tickers_unicos = [t for t in df_ops['Ticker'].unique().tolist() if t in dict_historicos]

                if dict_historicos and tickers_unicos:
                    datos_historicos = pd.DataFrame(dict_historicos)
                    datos_dividendos = pd.DataFrame(dict_dividendos)
                    fecha_fin_rango = max(pd.Timestamp.today().normalize(), df_ops_global['Fecha'].max().normalize())
                    rango_fechas = pd.date_range(start=min_date_global.normalize(), end=fecha_fin_rango)
                    datos_historicos = datos_historicos.reindex(rango_fechas).ffill().fillna(0)
                    datos_dividendos = datos_dividendos.reindex(rango_fechas).fillna(0)

                    daily_shares = pd.DataFrame(0.0, index=datos_historicos.index, columns=tickers_unicos)
                    daily_invested = pd.Series(0.0, index=datos_historicos.index)

                    current_shares = {t: 0.0 for t in tickers_unicos}
                    current_cost = {t: 0.0 for t in tickers_unicos}
                    total_invested = 0.0

                    for date in datos_historicos.index:
                        ops_today = df_ops[df_ops['Fecha'].dt.date == date.date()]
                        for _, row in ops_today.iterrows():
                            t, op, acc, precio = row['Ticker'], row['Operacion'], float(row['Acciones']), float(row['Precio'])
                            if op == 'Compra':
                                current_shares[t] += acc
                                coste = acc * precio
                                current_cost[t] += coste
                                total_invested += coste
                            elif op == 'Venta' and current_shares.get(t, 0) > 0:
                                pmp = current_cost[t] / current_shares[t]
                                current_shares[t] -= acc
                                coste_red = acc * pmp
                                current_cost[t] -= coste_red
                                total_invested -= coste_red
                        for t in tickers_unicos:
                            daily_shares.at[date, t] = current_shares.get(t, 0.0)
                        daily_invested.at[date] = total_invested

                    daily_value = (daily_shares * datos_historicos[tickers_unicos]).sum(axis=1)
                    daily_shares_shifted = daily_shares.shift(1).fillna(0)
                    
                    daily_gross_divs = (daily_shares_shifted * datos_dividendos[tickers_unicos]).sum(axis=1)
                    daily_net_divs = daily_gross_divs * net_factor
                    accumulated_divs_net = daily_net_divs.cumsum()
                    total_patrimonio = daily_value + accumulated_divs_net

                    posiciones_activas = {t: current_shares[t] for t in tickers_unicos if current_shares[t] > 0.001}
                    if posiciones_activas:
                        fx_rates_hoy = {'EUR': 1.0, 'USD': 1.0, 'GBP': 1.0, 'GBp': 1.0}
                        historico_fx = {}
                        try:
                            fx_usd = yf.Ticker("EURUSD=X").history(start=min_date_global)['Close']
                            fx_usd.index = fx_usd.index.tz_localize(None).normalize()
                            historico_fx['USD'] = fx_usd
                            fx_rates_hoy['USD'] = float(fx_usd.iloc[-1]) if not fx_usd.empty else 1.0

                            fx_gbp = yf.Ticker("EURGBP=X").history(start=min_date_global)['Close']
                            fx_gbp.index = fx_gbp.index.tz_localize(None).normalize()
                            historico_fx['GBP'] = fx_gbp
                            historico_fx['GBp'] = fx_gbp
                            fx_rates_hoy['GBP'] = float(fx_gbp.iloc[-1]) if not fx_gbp.empty else 1.0
                            fx_rates_hoy['GBp'] = fx_rates_hoy['GBP']
                        except Exception:
                            pass

                        def get_fx_hist(divisa, fecha):
                            if divisa == 'EUR': return 1.0
                            serie = historico_fx.get(divisa)
                            if serie is not None and not serie.empty:
                                fecha_norm = pd.Timestamp(fecha).normalize()
                                if fecha_norm in serie.index: return float(serie.loc[fecha_norm])
                                idx = serie.index.get_indexer([fecha_norm], method='pad')[0]
                                if idx != -1: return float(serie.iloc[idx])
                            return fx_rates_hoy.get(divisa, 1.0)

                        divs_gross_per_ticker = (daily_shares_shifted * datos_dividendos[tickers_unicos]).sum(axis=0)
                        divs_net_per_ticker = divs_gross_per_ticker * net_factor
                        
                        resultados_tabla = []
                        global_inversion_eur = 0.0
                        global_mercado_eur = 0.0
                        global_divs_gross_eur = 0.0
                        global_divs_net_eur = 0.0
                        total_forward_div_bruto_eur = 0.0

                        for t, acc in posiciones_activas.items():
                            curr = dict_currency.get(t, 'USD')
                            fx_hoy = fx_rates_hoy.get(curr, 1.0)
                            p_actual = datos_historicos[t].iloc[-1]

                            coste_eur_total, acc_acumuladas, coste_orig_norm = 0.0, 0.0, 0.0
                            ops_t = df_ops[df_ops['Ticker'] == t].sort_values('Fecha')
                            for _, row in ops_t.iterrows():
                                op, a, p = row['Operacion'], float(row['Acciones']), float(row['Precio'])
                                # Solo dividir entre 100 si el bróker introdujo el precio en peniques (GBp) en vez de libras (£)
                                if curr == 'GBp' and p_actual > 0 and p > p_actual * 20:
                                    p = p / 100.0
                                fx_d = get_fx_hist(curr, row['Fecha'])
                                if op == 'Compra':
                                    acc_acumuladas += a
                                    coste_orig_norm += (a * p)
                                    coste_eur_total += (a * p) / fx_d
                                elif op == 'Venta' and acc_acumuladas > 0:
                                    pmp_eur = coste_eur_total / acc_acumuladas
                                    pmp_orig = coste_orig_norm / acc_acumuladas
                                    acc_acumuladas -= a
                                    coste_orig_norm -= (a * pmp_orig)
                                    coste_eur_total -= (a * pmp_eur)

                            p_medio = coste_orig_norm / acc if acc > 0 else 0
                            if coste_eur_total <= 0:
                                coste_eur_total = (coste_orig_norm / fx_hoy) if fx_hoy > 0 else coste_orig_norm

                            v_mercado_eur = (acc * p_actual) / fx_hoy
                            divs_g_eur = divs_gross_per_ticker[t] / fx_hoy
                            divs_n_eur = divs_net_per_ticker[t] / fx_hoy
                            plusvalia_eur = v_mercado_eur - coste_eur_total
                            
                            ret_bruto_eur = plusvalia_eur + divs_g_eur
                            ret_neto_eur = plusvalia_eur + divs_n_eur

                            rent_plusvalia_pct = (plusvalia_eur / coste_eur_total * 100) if coste_eur_total > 0 else 0.0
                            rent_divs_gross_pct = (divs_g_eur / coste_eur_total * 100) if coste_eur_total > 0 else 0.0
                            rent_divs_net_pct = (divs_n_eur / coste_eur_total * 100) if coste_eur_total > 0 else 0.0
                            rent_tot_bruto_pct = (ret_bruto_eur / coste_eur_total * 100) if coste_eur_total > 0 else 0.0
                            rent_tot_neto_pct = (ret_neto_eur / coste_eur_total * 100) if coste_eur_total > 0 else 0.0

                            global_inversion_eur += coste_eur_total
                            global_mercado_eur += v_mercado_eur
                            global_divs_gross_eur += divs_g_eur
                            global_divs_net_eur += divs_n_eur
                            sym_divisa = "€" if curr == "EUR" else ("£" if curr in ["GBP", "GBp"] else "$")

                            div_anual_unitario = dict_forward_div.get(t, 0.0)
                            forward_div_anual_pos_bruto = (acc * div_anual_unitario) / fx_hoy
                            forward_div_anual_pos_neto = forward_div_anual_pos_bruto * net_factor
                            total_forward_div_bruto_eur += forward_div_anual_pos_bruto

                            yoc_bruto = (div_anual_unitario / p_medio * 100) if p_medio > 0 else 0.0
                            yoc_neto = yoc_bruto * net_factor
                            yield_act_bruto = (div_anual_unitario / p_actual * 100) if p_actual > 0 else 0.0
                            yield_act_neto = yield_act_bruto * net_factor

                            resultados_tabla.append({
                                "Ticker": t,
                                "Acciones": acc,
                                "PMC": p_medio,
                                "Precio": p_actual,
                                "Moneda": sym_divisa,
                                "Coste EUR": coste_eur_total,
                                "Valor EUR": v_mercado_eur,
                                "Plusvalia EUR": plusvalia_eur,
                                "Rent Plusvalia Pct": rent_plusvalia_pct,
                                "Divs Gross EUR": divs_g_eur,
                                "Divs Net EUR": divs_n_eur,
                                "Rent Divs Gross Pct": rent_divs_gross_pct,
                                "Rent Divs Net Pct": rent_divs_net_pct,
                                "Total Bruto EUR": ret_bruto_eur,
                                "Total Neto EUR": ret_neto_eur,
                                "Rent Tot Bruto Pct": rent_tot_bruto_pct,
                                "Rent Tot Neto Pct": rent_tot_neto_pct,
                                "Renta Anual Proyectada Neto": forward_div_anual_pos_neto,
                                "YoC Bruto": yoc_bruto,
                                "YoC Neto": yoc_neto,
                                "Yield Act Bruto": yield_act_bruto,
                                "Yield Act Neto": yield_act_neto,
                                "DGR_Sugerido": dict_dgr_sugerido.get(t, 0.0),
                                "Meses_Pago": dict_meses_pago.get(t, [1, 7])
                            })

                        plusvalia_global_eur = global_mercado_eur - global_inversion_eur
                        ret_tot_global_bruto_eur = plusvalia_global_eur + global_divs_gross_eur
                        ret_tot_global_neto_eur = plusvalia_global_eur + global_divs_net_eur
                        
                        pct_plusvalia_global = (plusvalia_global_eur / global_inversion_eur * 100) if global_inversion_eur > 0 else 0.0
                        pct_divs_gross_global = (global_divs_gross_eur / global_inversion_eur * 100) if global_inversion_eur > 0 else 0.0
                        pct_divs_net_global = (global_divs_net_eur / global_inversion_eur * 100) if global_inversion_eur > 0 else 0.0
                        pct_ret_bruto_global = (ret_tot_global_bruto_eur / global_inversion_eur * 100) if global_inversion_eur > 0 else 0.0
                        pct_ret_neto_global = (ret_tot_global_neto_eur / global_inversion_eur * 100) if global_inversion_eur > 0 else 0.0

                        total_forward_div_neto_eur = total_forward_div_bruto_eur * net_factor
                        sueldo_pasivo_mes_neto = total_forward_div_neto_eur / 12.0

                        yoc_global_bruto = (total_forward_div_bruto_eur / global_inversion_eur * 100) if global_inversion_eur > 0 else 0.0
                        yoc_global_neto = yoc_global_bruto * net_factor
                        yield_global_bruto = (total_forward_div_bruto_eur / global_mercado_eur * 100) if global_mercado_eur > 0 else 0.0
                        yield_global_neto = yield_global_bruto * net_factor

                        for r in resultados_tabla:
                            r['Peso Capital Pct'] = (r['Valor EUR'] / global_mercado_eur * 100) if global_mercado_eur > 0 else 0.0
                            r['Peso Renta Pct'] = (r['Renta Anual Proyectada Neto'] / total_forward_div_neto_eur * 100) if total_forward_div_neto_eur > 0 else 0.0

                        # ==========================================
                        # 1. TARJETAS KPIS CON BRUTO Y NETO
                        # ==========================================
                        st.markdown(f"#### 🌐 Resumen de Rendimiento ({año_filtro})")
                        
                        k1, k2, k3, k4, k5 = st.columns(5)
                        
                        with k1:
                            st.markdown(f"""
                            <div class="metric-box">
                                <div class="metric-title">💰 Valor Cartera vs Coste</div>
                                <div class="metric-val" style="color: #00d4ff;">{fmt_es(global_mercado_eur, 2, sufijo=" €")}</div>
                                <div class="metric-sub" style="color: #aaa;">Coste: {fmt_es(global_inversion_eur, 2, sufijo=" €")}</div>
                            </div>
                            """, unsafe_allow_html=True)
                            
                        with k2:
                            col_p = "#21c354" if plusvalia_global_eur >= 0 else "#ff4b4b"
                            st.markdown(f"""
                            <div class="metric-box">
                                <div class="metric-title">📈 Plusvalía Latente</div>
                                <div class="metric-val" style="color: {col_p};">{fmt_es(plusvalia_global_eur, 2, signo=True, sufijo=" €")}</div>
                                <div class="metric-sub" style="color: {col_p};">{fmt_es(pct_plusvalia_global, 2, signo=True, sufijo="% s/ Coste")}</div>
                            </div>
                            """, unsafe_allow_html=True)
                            
                        with k3:
                            st.markdown(f"""
                            <div class="metric-box">
                                <div class="metric-title">💵 Dividendos Cobrados</div>
                                <div class="metric-val" style="color: #00d4ff;">{fmt_es(global_divs_net_eur, 2, sufijo=" €")} <span style="font-size: 0.82rem; color: #aaa;">Neto</span></div>
                                <div class="metric-sub" style="color: #aaa;"><b>{fmt_es(pct_divs_net_global, 2, sufijo="%")} Neto</b> | Bruto: {fmt_es(global_divs_gross_eur, 2, sufijo=" €")} ({fmt_es(pct_divs_gross_global, 2, sufijo="%)")}</div>
                            </div>
                            """, unsafe_allow_html=True)

                        with k4:
                            col_tot = "#21c354" if ret_tot_global_neto_eur >= 0 else "#ff4b4b"
                            st.markdown(f"""
                            <div class="metric-box" style="border-color: rgba(33, 195, 84, 0.35); background: rgba(33, 195, 84, 0.05);">
                                <div class="metric-title" style="color: #21c354;">🚀 Retorno Total Real</div>
                                <div class="metric-val" style="color: {col_tot};">{fmt_es(ret_tot_global_neto_eur, 2, signo=True, sufijo=" €")} <span style="font-size: 0.82rem;">Neto</span></div>
                                <div class="metric-sub" style="color: {col_tot};"><b>{fmt_es(pct_ret_neto_global, 2, signo=True, sufijo="% Neto")}</b> | Bruto: {fmt_es(pct_ret_bruto_global, 2, signo=True, sufijo="%")} ({fmt_es(ret_tot_global_bruto_eur, 2, signo=True, sufijo=" €")})</div>
                            </div>
                            """, unsafe_allow_html=True)

                        with k5:
                            st.markdown(f"""
                            <div class="metric-box">
                                <div class="metric-title">⏳ Rendimientos DGI (Yields)</div>
                                <div class="metric-val" style="color: #faca2b;">{fmt_es(yoc_global_neto, 2, sufijo="%")} <span style="font-size: 0.82rem; color: #aaa;">YoC Neto</span></div>
                                <div class="metric-sub" style="color: #aaa;">YoC Bruto: <b>{fmt_es(yoc_global_bruto, 2, sufijo="%")}</b> | Yield Mkt: <b>{fmt_es(yield_global_neto, 2, sufijo="%")} Neto</b> ({fmt_es(yield_global_bruto, 2, sufijo="%")} Bruto)</div>
                            </div>
                            """, unsafe_allow_html=True)

                        # ==========================================
                        # 2. HERRAMIENTAS GRÁFICAS DE ESTRATEGIA DGI
                        # ==========================================
                        st.divider()
                        col_g1, col_g2 = st.columns(2)
                        
                        df_analytics = pd.DataFrame(resultados_tabla).sort_values(by="Total Neto EUR", ascending=True)

                        with col_g1:
                            st.markdown("#### 🎯 Retorno Total: Plusvalía vs Dividendos (€)")
                            fig_comp_eur = go.Figure()
                            fig_comp_eur.add_trace(go.Bar(
                                y=df_analytics['Ticker'],
                                x=df_analytics['Plusvalia EUR'],
                                name='Plusvalía Latente (€)',
                                orientation='h',
                                marker_color=['#21c354' if x >= 0 else '#ff4b4b' for x in df_analytics['Plusvalia EUR']],
                                text=[fmt_es(x, 0, signo=True, sufijo=" €") for x in df_analytics['Plusvalia EUR']],
                                textposition='auto'
                            ))
                            fig_comp_eur.add_trace(go.Bar(
                                y=df_analytics['Ticker'],
                                x=df_analytics['Divs Net EUR'],
                                name='Dividendos Cobrados Netos (€)',
                                orientation='h',
                                marker_color='#00d4ff',
                                text=[fmt_es(x, 0, sufijo=" €") for x in df_analytics['Divs Net EUR']],
                                textposition='auto'
                            ))
                            fig_comp_eur.update_layout(
                                template='plotly_dark',
                                barmode='relative',
                                height=340,
                                margin=dict(l=0, r=20, t=10, b=10),
                                paper_bgcolor='rgba(0,0,0,0)',
                                plot_bgcolor='rgba(0,0,0,0)',
                                legend=dict(orientation="h", yanchor="top", y=-0.15, xanchor="center", x=0.5),
                                xaxis=dict(title="Beneficio Total (€)")
                            )
                            st.plotly_chart(fig_comp_eur, use_container_width=True)

                        with col_g2:
                            st.markdown("#### 🛡️ Radar de Concentración: Capital vs Flujo de Renta (%)")
                            fig_conc = go.Figure()
                            fig_conc.add_trace(go.Bar(
                                x=df_analytics['Ticker'],
                                y=df_analytics['Peso Capital Pct'],
                                name='% de tu Patrimonio (Capital)',
                                marker_color='#9c27b0',
                                text=[fmt_es(x, 1, sufijo="%") for x in df_analytics['Peso Capital Pct']],
                                textposition='auto'
                            ))
                            fig_conc.add_trace(go.Bar(
                                x=df_analytics['Ticker'],
                                y=df_analytics['Peso Renta Pct'],
                                name='% de tu Renta Total (Dividendos)',
                                marker_color='#00d4ff',
                                text=[fmt_es(x, 1, sufijo="%") for x in df_analytics['Peso Renta Pct']],
                                textposition='auto'
                            ))
                            fig_conc.update_layout(
                                barmode='group',
                                template='plotly_dark',
                                height=340,
                                margin=dict(l=0, r=10, t=10, b=10),
                                paper_bgcolor='rgba(0,0,0,0)',
                                plot_bgcolor='rgba(0,0,0,0)',
                                legend=dict(orientation="h", yanchor="top", y=-0.15, xanchor="center", x=0.5),
                                yaxis=dict(title="Porcentaje (%)")
                            )
                            st.plotly_chart(fig_conc, use_container_width=True)

                        # ============================================================
                        # PROYECCIÓN COMPUESTA BOLA DE NIEVE (CON CONTROL Y GUARDADO)
                        # ============================================================
                        st.divider()
                        st.markdown("#### 🔮 Proyección a 10 Años: Efecto Bola de Nieve (Sin Aportar Más Capital)")

                        dgr_guardados = cargar_dgr_guardados()
                        
                        for r in resultados_tabla:
                            tk = r['Ticker']
                            key_name = f"dgr_ctrl_{tk}"
                            if key_name not in st.session_state:
                                if tk in dgr_guardados:
                                    st.session_state[key_name] = float(dgr_guardados[tk])
                                else:
                                    st.session_state[key_name] = round(float(r['DGR_Sugerido']), 1)

                        modificados_count = sum(
                            1 for r in resultados_tabla
                            if abs(float(st.session_state.get(f"dgr_ctrl_{r['Ticker']}", r['DGR_Sugerido'])) - round(float(r['DGR_Sugerido']), 1)) > 0.05
                        )

                        titulo_expander = f"⚙️ Ajustar Crecimiento del Dividendo (DGR %) por Empresa — ✏️ {modificados_count} manual(es)" if modificados_count > 0 else "⚙️ Ajustar Crecimiento del Dividendo (DGR %) por Empresa — Todo en automático"

                        with st.expander(titulo_expander, expanded=True):
                            st.caption("Modifica manualmente la tasa anual estimada de cada empresa. Las casillas modificadas se marcan con la insignia dorada.")
                            
                            num_cols = min(max(len(resultados_tabla), 1), 4)
                            grid_cols = st.columns(num_cols)
                            
                            for idx, r in enumerate(resultados_tabla):
                                t = r['Ticker']
                                val_sugerido = round(float(r['DGR_Sugerido']), 1)
                                val_actual = float(st.session_state.get(f"dgr_ctrl_{t}", val_sugerido))
                                es_modificado = abs(val_actual - val_sugerido) > 0.05
                                col_target = grid_cols[idx % num_cols]
                                
                                with col_target:
                                    if es_modificado:
                                        st.markdown(
                                            f"""<div style='display: flex; justify-content: space-between; align-items: center; margin-bottom: 2px;'>
                                                <b style='color: #00d4ff;'>{t}</b>
                                                <span style='background: rgba(250, 202, 43, 0.2); color: #faca2b; border: 1px solid #faca2b; padding: 1px 6px; border-radius: 4px; font-size: 0.72rem; font-weight: bold;'>✏️ MODIFICADO</span>
                                            </div>
                                            <div style='color: #888; font-size: 0.75rem; margin-bottom: 4px;'>Calculado: {fmt_es(val_sugerido, 1, signo=True, sufijo='%')}</div>
                                            """,
                                            unsafe_allow_html=True
                                        )
                                    else:
                                        st.markdown(
                                            f"""<div style='display: flex; justify-content: space-between; align-items: center; margin-bottom: 2px;'>
                                                <b style='color: #fff;'>{t}</b>
                                                <span style='color: #777; font-size: 0.72rem;'>⚙️ Automático</span>
                                            </div>
                                            <div style='color: #888; font-size: 0.75rem; margin-bottom: 4px;'>Calculado: {fmt_es(val_sugerido, 1, signo=True, sufijo='%')}</div>
                                            """,
                                            unsafe_allow_html=True
                                        )
                                    
                                    st.number_input(
                                        label=f"DGR {t}",
                                        value=val_actual,
                                        step=0.5,
                                        format="%.1f",
                                        key=f"dgr_ctrl_{t}",
                                        label_visibility="collapsed"
                                    )

                            st.markdown("<div style='margin-top: 10px;'></div>", unsafe_allow_html=True)
                            col_b1, col_b2, col_b3 = st.columns([1.3, 1.6, 2])
                            
                            with col_b1:
                                if st.button("💾 Guardar Cambios DGR", key="btn_save_dgr", use_container_width=True):
                                    guardados_actuales = cargar_dgr_guardados()
                                    for r in resultados_tabla:
                                        tk = r['Ticker']
                                        guardados_actuales[tk] = float(st.session_state.get(f"dgr_ctrl_{tk}", r['DGR_Sugerido']))
                                    guardar_dgr_archivo(guardados_actuales)
                                    st.toast("✅ Configuración de DGR guardada con éxito.", icon="💾")
                                    st.rerun()

                            with col_b2:
                                if st.button("🔄 Restablecer a Calculados", key="btn_reset_dgr", use_container_width=True):
                                    if os.path.exists(DGR_FILE):
                                        try:
                                            guardados_actuales = cargar_dgr_guardados()
                                            for r in resultados_tabla:
                                                guardados_actuales.pop(r['Ticker'], None)
                                            if guardados_actuales:
                                                guardar_dgr_archivo(guardados_actuales)
                                            else:
                                                os.remove(DGR_FILE)
                                        except Exception:
                                            pass
                                    for r in resultados_tabla:
                                        tk = r['Ticker']
                                        st.session_state[f"dgr_ctrl_{tk}"] = round(float(r['DGR_Sugerido']), 1)
                                    st.toast("🔄 Valores restablecidos a los cálculos originales.", icon="🔄")
                                    st.rerun()

                        for r in resultados_tabla:
                            tk = r['Ticker']
                            val_f = float(st.session_state.get(f"dgr_ctrl_{tk}", r['DGR_Sugerido']))
                            r['DGR_Final'] = val_f
                            r['DGR_Modificado'] = abs(val_f - round(float(r['DGR_Sugerido']), 1)) > 0.05

                        dgr_medio_cartera = float(np.average(
                            [r['DGR_Final'] for r in resultados_tabla],
                            weights=[r['Renta Anual Proyectada Neto'] for r in resultados_tabla]
                        )) if total_forward_div_neto_eur > 0 else 0.0

                        año_base = datetime.now().year
                        años_futuros = list(range(1, 11))
                        labels_futuros = [str(año_base + y) for y in años_futuros]

                        renta_proy_conservadora = [total_forward_div_neto_eur * ((1 + 0.04) ** y) for y in años_futuros]
                        
                        factor_crec = max(0.0, 1.0 + (dgr_medio_cartera / 100.0))
                        renta_proy_cartera = [total_forward_div_neto_eur * (factor_crec ** y) for y in años_futuros]
                        renta_proy_fuerte = [total_forward_div_neto_eur * ((1 + 0.09) ** y) for y in años_futuros]

                        fig_snow = go.Figure()
                        etiqueta_ritmo = f'Ritmo Cartera (DGR: {fmt_es(dgr_medio_cartera, 1, signo=True, sufijo="%")}{" ✏️" if modificados_count > 0 else ""})'
                        fig_snow.add_trace(go.Bar(
                            x=labels_futuros,
                            y=renta_proy_cartera,
                            name=etiqueta_ritmo,
                            marker_color='#21c354' if dgr_medio_cartera >= 0 else '#ff4b4b',
                            text=[fmt_es(val, 0, sufijo=" €") for val in renta_proy_cartera],
                            textposition='auto'
                        ))
                        fig_snow.add_trace(go.Scatter(
                            x=labels_futuros,
                            y=renta_proy_conservadora,
                            mode='lines+markers',
                            name='Escenario Base (+4%)',
                            line=dict(color='#ff9800', width=2, dash='dot')
                        ))
                        fig_snow.add_trace(go.Scatter(
                            x=labels_futuros,
                            y=renta_proy_fuerte,
                            mode='lines+markers',
                            name='Escenario Alto (+9%)',
                            line=dict(color='#00d4ff', width=2, dash='dash')
                        ))
                        fig_snow.update_layout(
                            template='plotly_dark',
                            height=350,
                            margin=dict(l=0, r=0, t=10, b=10),
                            paper_bgcolor='rgba(0,0,0,0)',
                            plot_bgcolor='rgba(0,0,0,0)',
                            legend=dict(orientation="h", yanchor="top", y=-0.15, xanchor="center", x=0.5),
                            yaxis=dict(title="Renta Pasiva Neta / Año (€)")
                        )
                        st.plotly_chart(fig_snow, use_container_width=True)

                        # ============================================================
                        # PREVISIÓN DE DIVIDENDOS MENSUALES (AÑO SELECCIONABLE)
                        # ============================================================
                        st.divider()
                        st.markdown("#### 🗓️ Previsión Mensual de Cobros Futuros (Mes a Mes)")
                        st.caption("Visualiza el calendario detallado de cobros según los meses en que paga cada empresa y su crecimiento previsto.")

                        lista_años_futuros = [año_base + i for i in range(11)]
                        col_sel_yr, col_info_yr = st.columns([1.5, 3.5])
                        with col_sel_yr:
                            año_mensual_sel = st.selectbox(
                                "📅 Selecciona Año a Prever:",
                                lista_años_futuros,
                                index=0,
                                key="sel_año_mensual_proy"
                            )

                        delta_años = año_mensual_sel - año_base
                        meses_nombres = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic']
                        cobros_matriz = {m: 0.0 for m in range(1, 13)}
                        cobros_por_ticker_mes = {r['Ticker']: {m: 0.0 for m in range(1, 13)} for r in resultados_tabla}

                        total_neto_año_sel = 0.0

                        for r in resultados_tabla:
                            tk = r['Ticker']
                            renta_base_t = float(r['Renta Anual Proyectada Neto'])
                            dgr_t = float(r['DGR_Final'])
                            factor_t = max(0.0, (1.0 + (dgr_t / 100.0)) ** delta_años)
                            renta_futura_t = renta_base_t * factor_t
                            total_neto_año_sel += renta_futura_t

                            meses_p = r.get('Meses_Pago', [1, 7])
                            if not meses_p:
                                meses_p = [1, 7]
                            cuota_mes = renta_futura_t / len(meses_p)
                            for m in meses_p:
                                if 1 <= m <= 12:
                                    cobros_por_ticker_mes[tk][m] += cuota_mes
                                    cobros_matriz[m] += cuota_mes

                        promedio_mes_neto = total_neto_año_sel / 12.0
                        dif_pct_respecto_base = ((total_neto_año_sel - total_forward_div_neto_eur) / total_forward_div_neto_eur * 100.0) if total_forward_div_neto_eur > 0 else 0.0

                        with col_info_yr:
                            st.markdown(f"""
                            <div style="display: flex; gap: 15px; margin-top: 5px;">
                                <div class="metric-box" style="flex: 1; padding: 10px 14px; margin-bottom: 0;">
                                    <div class="metric-title">Renta Neta {año_mensual_sel}</div>
                                    <div class="metric-val" style="font-size: 1.3rem; color: #00d4ff;">{fmt_es(total_neto_año_sel, 2, sufijo=" €")}</div>
                                </div>
                                <div class="metric-box" style="flex: 1; padding: 10px 14px; margin-bottom: 0;">
                                    <div class="metric-title">Media Mensual Limpia</div>
                                    <div class="metric-val" style="font-size: 1.3rem; color: #21c354;">~{fmt_es(promedio_mes_neto, 2, sufijo=" €/mes")}</div>
                                </div>
                                <div class="metric-box" style="flex: 1; padding: 10px 14px; margin-bottom: 0;">
                                    <div class="metric-title">Crecimiento vs Actual</div>
                                    <div class="metric-val" style="font-size: 1.3rem; color: #faca2b;">{fmt_es(dif_pct_respecto_base, 1, signo=True, sufijo="%")}</div>
                                </div>
                            </div>
                            """, unsafe_allow_html=True)

                        fig_mes_futuro = go.Figure()
                        for r in resultados_tabla:
                            tk = r['Ticker']
                            y_vals = [cobros_por_ticker_mes[tk][m] for m in range(1, 13)]
                            fig_mes_futuro.add_trace(go.Bar(
                                x=meses_nombres,
                                y=y_vals,
                                name=tk,
                                hovertemplate=f"<b>{tk}</b>: %{{y:.2f}} € netos<extra></extra>"
                            ))

                        totales_mensuales = [cobros_matriz[m] for m in range(1, 13)]
                        texto_totales = [fmt_es(v, 0, sufijo="€") if v > 0.5 else "" for v in totales_mensuales]

                        fig_mes_futuro.add_trace(go.Scatter(
                            x=meses_nombres,
                            y=[v * 1.02 for v in totales_mensuales],
                            mode='text',
                            text=texto_totales,
                            textposition='top center',
                            textfont=dict(color='#00d4ff', size=11, weight='bold'),
                            showlegend=False,
                            hoverinfo='skip'
                        ))

                        fig_mes_futuro.update_layout(
                            barmode='stack',
                            template='plotly_dark',
                            height=360,
                            margin=dict(l=0, r=0, t=20, b=10),
                            paper_bgcolor='rgba(0,0,0,0)',
                            plot_bgcolor='rgba(0,0,0,0)',
                            yaxis=dict(title="Dividendos Netos (€)"),
                            legend=dict(orientation="h", yanchor="top", y=-0.15, xanchor="center", x=0.5)
                        )
                        st.plotly_chart(fig_mes_futuro, use_container_width=True)

                        # ==========================================
                        # 3. EVOLUCIÓN PATRIMONIAL ADAPTADA A LA AÑADA
                        # ==========================================
                        st.divider()
                        st.markdown(f"#### 📈 Evolución Patrimonial ({'Desde ' + año_filtro if año_filtro != 'Todo el Historial' else 'Histórico Completo'})")
                        
                        if año_filtro != "Todo el Historial":
                            fecha_corte_inicio = pd.Timestamp(f"{int(año_filtro)}-01-01")
                        else:
                            fecha_corte_inicio = min_date_global

                        mask_chart = daily_invested.index >= fecha_corte_inicio
                        di_plot = daily_invested[mask_chart]
                        dv_plot = daily_value[mask_chart]
                        ad_plot = accumulated_divs_net[mask_chart]
                        tp_plot = total_patrimonio[mask_chart]

                        fig_cartera = go.Figure()
                        fig_cartera.add_trace(go.Scatter(
                            x=di_plot.index, y=di_plot.values, mode='lines',
                            line=dict(color='#faca2b', width=2, dash='dash'), name='Capital Aportado'
                        ))
                        fig_cartera.add_trace(go.Scatter(
                            x=dv_plot.index, y=dv_plot.values, mode='lines',
                            line=dict(color='#21c354', width=2), name='Valor de Mercado'
                        ))
                        fig_cartera.add_trace(go.Scatter(
                            x=ad_plot.index, y=ad_plot.values, fill='tozeroy', mode='lines',
                            line=dict(color='#00d4ff', width=2), fillcolor='rgba(0, 212, 255, 0.15)', name='Divs Netos Acumulados'
                        ))
                        fig_cartera.add_trace(go.Scatter(
                            x=tp_plot.index, y=tp_plot.values, mode='lines',
                            line=dict(color='#e040fb', width=2.5), name='Patrimonio Total (Mercado + Divs)'
                        ))
                        fig_cartera.update_layout(
                            template='plotly_dark', margin=dict(l=0, r=0, t=10, b=10), height=400,
                            hovermode="x unified", paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                            legend=dict(orientation="h", yanchor="top", y=-0.15, xanchor="center", x=0.5)
                        )
                        st.plotly_chart(fig_cartera, use_container_width=True)

                        # ==========================================
                        # 4. TABLA DETALLADA DE POSICIONES
                        # ==========================================
                        st.divider()
                        st.markdown("#### 📋 Desglose Detallado de Posiciones (Bruto y Neto)")
                        
                        df_pos_sorted = pd.DataFrame(resultados_tabla).sort_values(by="Total Neto EUR", ascending=False)

                        rows_display = []
                        for _, r in df_pos_sorted.iterrows():
                            sym = r['Moneda']
                            dgr_str = f"{fmt_es(r['DGR_Final'], 1, signo=True, sufijo='%')} ✏️" if r.get('DGR_Modificado', False) else fmt_es(r['DGR_Final'], 1, signo=True, sufijo='%')
                            rows_display.append({
                                "Ticker": r['Ticker'],
                                "Acciones": fmt_acciones(r['Acciones']),
                                "PMC": f"{fmt_es(r['PMC'], 2)} {sym}",
                                "Precio": f"{fmt_es(r['Precio'], 2)} {sym}",
                                "Coste (€)": fmt_es(r['Coste EUR'], 2, sufijo=" €"),
                                "Valor (€)": fmt_es(r['Valor EUR'], 2, sufijo=" €"),
                                "Plusvalía (€)": fmt_es(r['Plusvalia EUR'], 2, signo=True, sufijo=" €"),
                                "Plusvalía (%)": fmt_es(r['Rent Plusvalia Pct'], 2, signo=True, sufijo="%"),
                                "Divs Brutos (€)": fmt_es(r['Divs Gross EUR'], 2, sufijo=" €"),
                                "Divs Netos (€)": fmt_es(r['Divs Net EUR'], 2, sufijo=" €"),
                                "Ret. Total Bruto (€)": fmt_es(r['Total Bruto EUR'], 2, signo=True, sufijo=" €"),
                                "Ret. Total Neto (€)": fmt_es(r['Total Neto EUR'], 2, signo=True, sufijo=" €"),
                                "Ret. Bruto (%)": fmt_es(r['Rent Tot Bruto Pct'], 2, signo=True, sufijo="%"),
                                "Ret. Neto (%)": fmt_es(r['Rent Tot Neto Pct'], 2, signo=True, sufijo="%"),
                                "YoC Bruto (%)": fmt_es(r['YoC Bruto'], 2, sufijo="%"),
                                "YoC Neto (%)": fmt_es(r['YoC Neto'], 2, sufijo="%"),
                                "Yield Act. Bruto (%)": fmt_es(r['Yield Act Bruto'], 2, sufijo="%"),
                                "Yield Act. Neto (%)": fmt_es(r['Yield Act Neto'], 2, sufijo="%"),
                                "DGR Aplicado (%)": dgr_str,
                                "Peso Cap. (%)": fmt_es(r['Peso Capital Pct'], 1, sufijo="%"),
                                "Peso Renta (%)": fmt_es(r['Peso Renta Pct'], 1, sufijo="%")
                            })

                        df_disp = pd.DataFrame(rows_display)

                        def estilo_positivo_negativo(val):
                            if isinstance(val, str) and (val.startswith('+') or val.startswith(' +')):
                                return 'color: #21c354; font-weight: bold;'
                            elif isinstance(val, str) and (val.startswith('-') or val.startswith(' -')):
                                return 'color: #ff4b4b; font-weight: bold;'
                            return ''

                        styler = df_disp.style
                        cols_target = ['Plusvalía (€)', 'Plusvalía (%)', 'Ret. Total Bruto (€)', 'Ret. Total Neto (€)', 'Ret. Bruto (%)', 'Ret. Neto (%)', 'DGR Aplicado (%)']
                        if hasattr(styler, 'map'):
                            styler = styler.map(estilo_positivo_negativo, subset=cols_target)
                        else:
                            styler = styler.applymap(estilo_positivo_negativo, subset=cols_target)

                        st.dataframe(styler, use_container_width=True, hide_index=True)

                        # ==========================================
                        # 5. CALENDARIO DE DIVIDENDOS HISTÓRICOS
                        # ==========================================
                        df_divs_hist = pd.DataFrame({'Fecha': daily_net_divs.index, 'Dividendo': daily_net_divs.values})
                        df_divs_hist = df_divs_hist[df_divs_hist['Dividendo'] > 0]
                        if not df_divs_hist.empty:
                            st.divider()
                            st.markdown("#### 📜 Histórico Real de Cobros Pasados y Crecimiento")
                            df_divs_hist['Año'], df_divs_hist['Mes'] = df_divs_hist['Fecha'].dt.year, df_divs_hist['Fecha'].dt.month
                            agrup_meses = df_divs_hist.groupby(['Año', 'Mes'])['Dividendo'].sum().reset_index()
                            anual_divs = df_divs_hist.groupby('Año')['Dividendo'].sum().reset_index()
                            anual_divs['Crec. YoY (%)'] = anual_divs['Dividendo'].pct_change() * 100

                            col_m1, col_m2 = st.columns([2.5, 1])
                            with col_m1:
                                st.markdown("##### 📊 Ingresos Mensuales por Año Cobrado")
                                fig_meses = go.Figure()
                                meses_str = {1: 'Ene', 2: 'Feb', 3: 'Mar', 4: 'Abr', 5: 'May', 6: 'Jun', 7: 'Jul', 8: 'Ago', 9: 'Sep', 10: 'Oct', 11: 'Nov', 12: 'Dic'}
                                for año in sorted(agrup_meses['Año'].unique()):
                                    d_a = agrup_meses[agrup_meses['Año'] == año]
                                    fig_meses.add_trace(go.Bar(x=list(meses_str.values()), y=[d_a[d_a['Mes'] == m]['Dividendo'].values[0] if not d_a[d_a['Mes'] == m].empty else 0.0 for m in range(1, 13)], name=str(año)))
                                fig_meses.update_layout(barmode='group', template='plotly_dark', margin=dict(l=0, r=0, t=10, b=0), height=340, hovermode="x unified", paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5))
                                st.plotly_chart(fig_meses, use_container_width=True)
                            with col_m2:
                                st.markdown("##### 📝 Crecimiento Anual (YoY)")
                                df_anual_disp = anual_divs.copy()
                                df_anual_disp['Dividendo'] = df_anual_disp['Dividendo'].apply(lambda v: fmt_es(v, 2, sufijo=" €"))
                                df_anual_disp['Crec. YoY (%)'] = df_anual_disp['Crec. YoY (%)'].apply(lambda v: fmt_es(v, 2, signo=True, sufijo="%") if pd.notna(v) else "-")
                                st.dataframe(df_anual_disp, use_container_width=True, hide_index=True)

                            st.markdown("<br>", unsafe_allow_html=True)
                            st.markdown("##### 📈 Efecto Bola de Nieve Real (Dividendos Pasados Cobrados)")
                            text_bolanieve = [fmt_es(val, 2, sufijo=" €") for val in anual_divs['Dividendo']]
                            fig_anual = go.Figure(go.Bar(x=anual_divs['Año'].astype(str), y=anual_divs['Dividendo'], name='Total Cobrado', marker_color='#00d4ff', text=text_bolanieve, textposition='auto'))
                            fig_anual.update_layout(template='plotly_dark', margin=dict(l=0, r=0, t=10, b=0), height=320, hovermode="x unified", paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', yaxis=dict(title="Dividendos Netos (€)"))
                            st.plotly_chart(fig_anual, use_container_width=True)

                    # ==========================================
                    # 6. RADIOGRAFÍA ANUAL FIJA (REDISENADA)
                    # ==========================================
                    st.divider()
                    st.markdown("### 📸 Radiografía del Año Natural (Toda la Cartera)")
                    st.markdown("> *Muestra el comportamiento del 1 de enero al 31 de diciembre del año elegido para el conjunto total de tu cartera.*")

                    año_minimo = int(df_ops_global['Fecha'].dt.year.min())
                    año_actual_num = int(pd.Timestamp.today().year)
                    opciones_radio = [str(a) for a in range(año_minimo, año_actual_num + 1)]

                    año_radio = st.selectbox("Selecciona Año a Inspeccionar:", opciones_radio, index=len(opciones_radio)-1, key="año_rad_ind")

                    if año_radio:
                        año_int = int(año_radio)

                        daily_shares_g = pd.DataFrame(0.0, index=datos_historicos.index, columns=tickers_global)
                        daily_invested_g = pd.Series(0.0, index=datos_historicos.index)

                        curr_sh_g = {t: 0.0 for t in tickers_global}
                        curr_c_g = {t: 0.0 for t in tickers_global}
                        tot_inv_g = 0.0

                        for date in datos_historicos.index:
                            ops_today = df_ops_global[df_ops_global['Fecha'].dt.date == date.date()]
                            for _, row in ops_today.iterrows():
                                t, op, acc, precio = row['Ticker'], row['Operacion'], float(row['Acciones']), float(row['Precio'])
                                if op == 'Compra':
                                    curr_sh_g[t] += acc
                                    curr_c_g[t] += (acc * precio)
                                    tot_inv_g += (acc * precio)
                                elif op == 'Venta' and curr_sh_g.get(t, 0) > 0:
                                    pmp = curr_c_g[t] / curr_sh_g[t]
                                    curr_sh_g[t] -= acc
                                    curr_c_g[t] -= (acc * pmp)
                                    tot_inv_g -= (acc * pmp)
                            for t in tickers_global:
                                daily_shares_g.at[date, t] = curr_sh_g.get(t, 0.0)
                            daily_invested_g.at[date] = tot_inv_g

                        daily_value_g = (daily_shares_g * datos_historicos[tickers_global]).sum(axis=1)
                        daily_net_divs_g = (daily_shares_g.shift(1).fillna(0) * datos_dividendos[tickers_global]).sum(axis=1) * net_factor

                        mask_y = daily_invested_g.index.year == año_int
                        di_y = daily_invested_g[mask_y]
                        dv_y = daily_value_g[mask_y]
                        dd_y = daily_net_divs_g[mask_y]

                        if not di_y.empty:
                            acc_divs_y = dd_y.cumsum()
                            tot_pat_y = dv_y + acc_divs_y

                            inv_ini, inv_fin = di_y.iloc[0], di_y.iloc[-1]
                            val_ini, val_fin = dv_y.iloc[0], dv_y.iloc[-1]
                            div_tot = acc_divs_y.iloc[-1]

                            aportaciones = inv_fin - inv_ini
                            b_mercado = (val_fin - val_ini) - aportaciones
                            b_total = b_mercado + div_tot

                            base_pct = val_ini + aportaciones if (val_ini + aportaciones) > 0 else 1.0
                            
                            # TOTAL CIERRE: VALOR MERCADO FINAL + DIVIDENDOS NETOS COBRADOS
                            total_cierre_anual = val_fin + div_tot

                            # ==========================================
                            # TARJETAS VISUALES ESTILIZADAS CON CSS
                            # ==========================================
                            c1, c2, c3, c4, c5 = st.columns(5)
                            
                            with c1:
                                st.markdown(f"""
                                <div class="metric-box">
                                    <div class="metric-title">💰 Base Inicial ({año_radio})</div>
                                    <div class="metric-val" style="color: #00d4ff;">{fmt_es(base_pct, 2, sufijo=" €")}</div>
                                    <div class="metric-sub" style="color: #aaa;">Aportación: {fmt_es(aportaciones, 2, signo=True, sufijo=" €")}</div>
                                </div>
                                """, unsafe_allow_html=True)
                                
                            with c2:
                                col_pm = "#21c354" if b_mercado >= 0 else "#ff4b4b"
                                st.markdown(f"""
                                <div class="metric-box">
                                    <div class="metric-title">📈 P/L Cotización</div>
                                    <div class="metric-val" style="color: {col_pm};">{fmt_es(b_mercado, 2, signo=True, sufijo=" €")}</div>
                                    <div class="metric-sub" style="color: {col_pm};">{fmt_es((b_mercado/base_pct)*100, 2, signo=True, sufijo="% s/ Base")}</div>
                                </div>
                                """, unsafe_allow_html=True)
                                
                            with c3:
                                st.markdown(f"""
                                <div class="metric-box">
                                    <div class="metric-title">💵 Dividendos Netos</div>
                                    <div class="metric-val" style="color: #00d4ff;">{fmt_es(div_tot, 2, sufijo=" €")}</div>
                                    <div class="metric-sub" style="color: #00d4ff;">+{fmt_es((div_tot/base_pct)*100, 2, sufijo="% s/ Base")}</div>
                                </div>
                                """, unsafe_allow_html=True)

                            with c4:
                                col_bt = "#21c354" if b_total >= 0 else "#ff4b4b"
                                st.markdown(f"""
                                <div class="metric-box">
                                    <div class="metric-title">🚀 Beneficio Neto Anual</div>
                                    <div class="metric-val" style="color: {col_bt};">{fmt_es(b_total, 2, signo=True, sufijo=" €")}</div>
                                    <div class="metric-sub" style="color: {col_bt}; font-weight: bold;">{fmt_es((b_total/base_pct)*100, 2, signo=True, sufijo="% Ganancia")}</div>
                                </div>
                                """, unsafe_allow_html=True)

                            with c5:
                                st.markdown(f"""
                                <div class="metric-box" style="border-color: rgba(224, 64, 251, 0.45); background: rgba(224, 64, 251, 0.08);">
                                    <div class="metric-title" style="color: #e040fb;">🏁 Total al Cierre (Precio + Divs)</div>
                                    <div class="metric-val" style="color: #e040fb;">{fmt_es(total_cierre_anual, 2, sufijo=" €")}</div>
                                    <div class="metric-sub" style="color: #aaa;">Mercado: {fmt_es(val_fin, 2, sufijo=" €")} + Divs</div>
                                </div>
                                """, unsafe_allow_html=True)

                            fig_y = go.Figure()
                            fig_y.add_trace(go.Scatter(x=di_y.index, y=di_y.values, mode='lines', line=dict(color='#faca2b', width=2, dash='dash'), name='Capital Global Invertido'))
                            fig_y.add_trace(go.Scatter(x=dv_y.index, y=dv_y.values, mode='lines', line=dict(color='#21c354', width=2), name='Valor Mercado'))
                            fig_y.add_trace(go.Scatter(x=acc_divs_y.index, y=acc_divs_y.values, fill='tozeroy', mode='lines', line=dict(color='#00d4ff', width=2), fillcolor='rgba(0, 212, 255, 0.15)', name=f'Divs Acumulados ({año_radio})'))
                            fig_y.add_trace(go.Scatter(x=tot_pat_y.index, y=tot_pat_y.values, mode='lines', line=dict(color='#e040fb', width=2.5), name='Patrimonio Total'))
                            fig_y.update_layout(template='plotly_dark', margin=dict(l=0, r=0, t=20, b=0), height=380, hovermode="x unified", paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', legend=dict(orientation="h", yanchor="top", y=-0.15, xanchor="center", x=0.5))
                            st.plotly_chart(fig_y, use_container_width=True)

                            st.markdown(f"#### 📊 Cobros Mensuales en {año_radio}")
                            df_d_y = pd.DataFrame({'Fecha': dd_y.index, 'Dividendo': dd_y.values})
                            df_d_y = df_d_y[df_d_y['Dividendo'] > 0]
                            if not df_d_y.empty:
                                df_d_y['Mes'] = df_d_y['Fecha'].dt.month
                                agrup_m = df_d_y.groupby('Mes')['Dividendo'].sum()
                                y_vals = [agrup_m.get(m, 0.0) for m in range(1, 13)]
                                text_vals = [fmt_es(v, 2, sufijo=" €") if v > 0 else "" for v in y_vals]

                                fig_d = go.Figure(go.Bar(x=['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic'], y=y_vals, marker_color='#00d4ff', text=text_vals, textposition='auto'))
                                fig_d.update_layout(template='plotly_dark', margin=dict(l=0, r=0, t=10, b=0), height=300, yaxis_title="Dividendos Netos (€)", paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)')
                                st.plotly_chart(fig_d, use_container_width=True)
                            else:
                                st.info(f"No se cobraron dividendos en {año_radio}.")
    except Exception as e:
        st.error(f"No se pudo procesar la cartera. Detalle: {e}")
