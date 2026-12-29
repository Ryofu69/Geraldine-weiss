import io
import json
import os
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime
import numpy as np
import pandas as pd
import streamlit as st
import yfinance as yf

CARTERA_UTILS_VERSION = 11


def retencion_origen_por_pais(ticker: str, country: str = "") -> float:
    """Retención habitual en origen para residente fiscal en España (con W-8BEN en EE. UU.)."""
    c = str(country or "").strip().lower()
    t = str(ticker or "").strip().upper()

    if "spain" in c or "españ" in c or t.endswith(".MC"):
        return 0.0
    if "united kingdom" in c or "uk" == c or t.endswith(".L"):
        return 0.0
    if "united states" in c or "usa" in c:
        return 0.15
    if "netherlands" in c or t.endswith(".AS"):
        return 0.15
    if "canada" in c or t.endswith(".TO"):
        return 0.15
    if "denmark" in c or t.endswith(".CO"):
        return 0.27
    if "germany" in c or t.endswith(".DE"):
        return 0.26375
    if "france" in c or t.endswith(".PA"):
        return 0.25
    if "switzerland" in c or t.endswith(".SW"):
        return 0.35
    if "italy" in c or t.endswith(".MI"):
        return 0.26
    if "belgium" in c or t.endswith(".BR"):
        return 0.30
    if "ireland" in c:
        return 0.25
    if "portugal" in c or t.endswith(".LS"):
        return 0.25
    # Sin sufijo suele ser acción/ETF cotizado en EE. UU.
    if "." not in t:
        return 0.15
    return 0.15


def desfase_pago_dias(ticker: str, pay_info_entry: dict | None = None) -> int:
    """Desfase estimado (en días naturales) entre fecha ex-dividendo y fecha real de pago."""
    if isinstance(pay_info_entry, dict) and pay_info_entry.get("offset_days") is not None:
        return int(pay_info_entry["offset_days"])
    t = str(ticker or "").strip().upper()
    if t.endswith(".MC"):
        return 2
    if t.endswith((".DE", ".PA", ".AS", ".MI", ".BR", ".LS")):
        return 3
    if t.endswith(".L"):
        return 28
    return 15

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
    """Convierte números a formato español: 1.234,56 € o +5,20 %"""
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
# RESOLUCIÓN DE ISIN -> TICKER YAHOO FINANCE
# ==========================================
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


def es_isin(texto: str) -> bool:
    t = str(texto or "").strip().upper()
    return len(t) == 12 and t[:2].isalpha() and t[2:].isalnum()


@st.cache_data(ttl=86400, show_spinner=False)
def resolver_isin_a_ticker(isin: str, valor: str = "", mercado: str = "", divisa: str = "") -> str:
    """Resuelve automáticamente un ISIN (o nombre de valor) al ticker exacto de Yahoo Finance."""
    isin_c = str(isin or "").strip().upper()
    valor_c = str(valor or "").strip()
    merc_c = str(mercado or "").strip().upper()
    div_c = str(divisa or "").strip().upper()

    if isin_c in ISIN_FALLBACK:
        return ISIN_FALLBACK[isin_c]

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

    if es_isin(isin_c):
        try:
            q_isin = yf.Search(isin_c, max_results=6).quotes
            sym_res = _elegir_mejor_quote(q_isin or [])
            if sym_res:
                return sym_res
        except Exception:
            pass

    if valor_c and len(valor_c) >= 2 and not es_isin(valor_c):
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


# ==========================================
# LECTURA Y NORMALIZACIÓN MULTI-BRÓKER
# ==========================================
def parsear_fecha_mixta(serie: pd.Series) -> pd.Series:
    s = serie.astype(str).str.strip()
    es_iso = s.str.match(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}")
    es_serial = s.str.match(r"^\d{5}(\.\d+)?$")
    res = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
    if es_serial.any():
        nums = pd.to_numeric(s.loc[es_serial], errors="coerce")
        valid_ser = nums.between(20000, 70000)
        if valid_ser.any():
            res.loc[valid_ser.index[valid_ser]] = pd.to_datetime(nums.loc[valid_ser], unit="D", origin="1899-12-30", errors="coerce")
    if es_iso.any():
        res.loc[es_iso] = pd.to_datetime(s.loc[es_iso], errors="coerce", dayfirst=False)
    resto = (~es_iso) & (~es_serial)
    if resto.any():
        res.loc[resto] = pd.to_datetime(s.loc[resto], errors="coerce", dayfirst=True)
    return res


def _leer_ods_bytes(raw_bytes: bytes) -> pd.DataFrame | None:
    """Lee la primera hoja con datos de un archivo .ods (LibreOffice Calc) sin dependencias externas."""
    try:
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            xml_data = zf.read("content.xml")
        root = ET.fromstring(xml_data)
        ns = {
            "table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
            "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
            "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
        }
        for table in root.findall(".//table:table", ns):
            filas = []
            for row in table.findall("table:table-row", ns):
                rep_r = int(row.attrib.get(f"{{{ns['table']}}}number-rows-repeated", "1"))
                vals_fila = []
                for cell in row.findall("table:table-cell", ns):
                    rep_c = int(cell.attrib.get(f"{{{ns['table']}}}number-columns-repeated", "1"))
                    val_type = cell.attrib.get(f"{{{ns['office']}}}value-type", "")
                    if val_type == "date" and f"{{{ns['office']}}}date-value" in cell.attrib:
                        v = cell.attrib[f"{{{ns['office']}}}date-value"]
                    elif val_type in ("float", "currency", "percentage") and f"{{{ns['office']}}}value" in cell.attrib:
                        v = cell.attrib[f"{{{ns['office']}}}value"]
                    else:
                        textos = ["".join(p.itertext()).strip() for p in cell.findall("text:p", ns)]
                        v = " ".join(t for t in textos if t).strip()
                    if rep_c > 50 and v == "":
                        continue
                    vals_fila.extend([v] * min(rep_c, 50))
                while vals_fila and vals_fila[-1] == "":
                    vals_fila.pop()
                if any(x != "" for x in vals_fila):
                    for _ in range(min(rep_r, 50)):
                        filas.append(vals_fila)
            if len(filas) >= 2:
                max_c = max(len(r) for r in filas)
                filas_pad = [r + [""] * (max_c - len(r)) for r in filas]
                hdr = [c if c else f"Col_{i}" for i, c in enumerate(filas_pad[0])]
                return pd.DataFrame(filas_pad[1:], columns=hdr)
    except Exception:
        return None
    return None


def _leer_xlsx_xml_fallback(raw_bytes: bytes) -> pd.DataFrame | None:
    """Respaldo directo XML para .xlsx/.xlsm si openpyxl falla por estilos o dibujos corruptos."""
    try:
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            shared = []
            if "xl/sharedStrings.xml" in zf.namelist():
                sr = ET.fromstring(zf.read("xl/sharedStrings.xml"))
                for si in sr:
                    shared.append("".join(si.itertext()))
            sheets = sorted([n for n in zf.namelist() if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")])
            if not sheets:
                return None
            sh_root = ET.fromstring(zf.read(sheets[0]))
            ns_m = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
            filas_dict = []
            max_col = 0

            def _col_idx(ref_str: str) -> int:
                letters = "".join(ch for ch in ref_str if ch.isalpha()).upper()
                idx = 0
                for ch in letters:
                    idx = idx * 26 + (ord(ch) - ord("A") + 1)
                return max(idx - 1, 0)

            for r_el in sh_root.findall(".//m:sheetData/m:row", ns_m):
                row_map = {}
                for c_el in r_el.findall("m:c", ns_m):
                    ref = c_el.attrib.get("r", "")
                    ci = _col_idx(ref) if ref else len(row_map)
                    t_attr = c_el.attrib.get("t", "")
                    v_el = c_el.find("m:v", ns_m)
                    is_el = c_el.find("m:is", ns_m)
                    val = ""
                    if t_attr == "s" and v_el is not None and v_el.text is not None:
                        si_i = int(v_el.text)
                        val = shared[si_i] if 0 <= si_i < len(shared) else ""
                    elif t_attr == "inlineStr" and is_el is not None:
                        val = "".join(is_el.itertext())
                    elif v_el is not None and v_el.text is not None:
                        val = v_el.text
                    if str(val).strip() != "":
                        row_map[ci] = str(val).strip()
                        if ci + 1 > max_col:
                            max_col = ci + 1
                if row_map:
                    filas_dict.append(row_map)
            if len(filas_dict) >= 2 and max_col > 0:
                mat = [[rm.get(j, "") for j in range(max_col)] for rm in filas_dict]
                hdr = [c if c else f"Col_{i}" for i, c in enumerate(mat[0])]
                return pd.DataFrame(mat[1:], columns=hdr)
    except Exception:
        return None
    return None


def aplanar_columnas_df(df_leido: pd.DataFrame) -> pd.DataFrame:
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
    """Lee CSV, XLSX, XLSM, ODS o XLS (binario xlrd, tabla HTML disfrazada de .xls, XML directo o texto delimitado)."""
    nombre = archivo.name.lower()
    raw_bytes = archivo.getvalue()
    df_leido = None

    if nombre.endswith((".xlsx", ".xlsm")):
        try:
            df_leido = pd.read_excel(io.BytesIO(raw_bytes), engine="openpyxl", dtype=str)
        except Exception:
            df_leido = None
        if df_leido is None or df_leido.empty:
            df_leido = _leer_xlsx_xml_fallback(raw_bytes)
    elif nombre.endswith(".ods"):
        try:
            df_leido = pd.read_excel(io.BytesIO(raw_bytes), engine="odf", dtype=str)
        except Exception:
            df_leido = None
        if df_leido is None or df_leido.empty:
            df_leido = _leer_ods_bytes(raw_bytes)
    elif nombre.endswith(".xls"):
        try:
            df_leido = pd.read_excel(io.BytesIO(raw_bytes), engine="xlrd", dtype=str)
        except Exception:
            df_leido = None
        if df_leido is None or df_leido.empty:
            try:
                df_leido = pd.read_excel(io.BytesIO(raw_bytes), engine="openpyxl", dtype=str)
            except Exception:
                df_leido = None
        if df_leido is None or df_leido.empty:
            df_leido = _leer_xlsx_xml_fallback(raw_bytes)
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

    df_leido = df_leido.dropna(how="all").dropna(axis=1, how="all").reset_index(drop=True)
    df_leido = aplanar_columnas_df(df_leido)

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


def normalizar_archivo_broker(df_raw: pd.DataFrame, etiqueta_origen: str = "archivo", key_prefix: str = "map") -> pd.DataFrame:
    """Extrae ÚNICAMENTE Fecha, Ticker, Operacion (Compra/Venta), Acciones, Precio."""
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

    col_activo = col_ticker_dir or col_isin or col_valor

    necesita_manual = (col_fecha is None) or (col_activo is None) or (col_acc is None) or (col_prec is None and col_imp is None)
    if necesita_manual:
        st.warning(f"⚠️ Formato no reconocido automáticamente en **{etiqueta_origen}**. Selecciona las columnas imprescindibles:")
        c_key = f"{key_prefix}_{abs(hash(etiqueta_origen)) % 100000}"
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
        # Excluir explícitamente dividendos, derechos, traspasos, canjes, splits y ajustes del bróker
        es_excluida = op_txt.str.contains(
            r"DIVID|CUPON|CUPÓN|PRIMA|DERECHO|TRASPASO|CANJE|FUSI[OÓ]N|ESCISI[OÓ]N|SPLIT|REEMBOLSO|BAJA|ALTA|IMPUESTO|RETENCI|COMISI|CANON|INGRESO|REINTEGRO|LIQUIDACI",
            regex=True,
            na=False,
        )
        es_compra = (~es_excluida) & op_txt.str.contains(r"\b(?:COMPRAS?|BUY|MARKET BUY|LIMIT BUY)\b", regex=True, na=False)
        es_venta = (~es_excluida) & op_txt.str.contains(r"\b(?:VENTAS?|SELL|MARKET SELL|LIMIT SELL)\b", regex=True, na=False)
        oper_norm = pd.Series("", index=df.index, dtype=str)
        oper_norm.loc[es_compra] = "Compra"
        oper_norm.loc[es_venta] = "Venta"
    else:
        oper_norm = pd.Series(np.where(acc_raw < 0, "Venta", "Compra"), index=df.index, dtype=str)

    out = pd.DataFrame({
        "Fecha": parsear_fecha_mixta(df[col_fecha]),
        "Ticker": df[col_activo].astype(str).str.strip().str.upper(),
        "Operacion": oper_norm,
        "Acciones": acc_raw.abs(),
        "Precio": pd.Series(prec_num, index=df.index, dtype=float),
    })

    if col_isin is not None and col_ticker_dir is None:
        out["_ISIN"] = df[col_isin].astype(str).str.strip().str.upper()
    else:
        out["_ISIN"] = np.where(out["Ticker"].apply(es_isin), out["Ticker"], "")
    out["_Valor"] = df[col_valor].astype(str).str.strip() if col_valor is not None else ""
    out["_Mercado"] = df[col_merc].astype(str).str.strip() if col_merc is not None else ""
    out["_Divisa"] = df[col_div].astype(str).str.strip() if col_div is not None else ""

    out = out[out["Operacion"].isin(["Compra", "Venta"])].copy()
    out = out.dropna(subset=["Fecha", "Ticker", "Acciones", "Precio"])
    out = out[(out["Ticker"] != "") & (out["Ticker"] != "NAN") & (out["Acciones"] > 0) & (out["Precio"] > 0)]
    return out.reset_index(drop=True)


def finalizar_y_deduplicar_ops(df_ops: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Limpia a las 5 columnas esenciales (preservando Divs_En_Hoja si existe) y deduplica operaciones repetidas."""
    cols_base = ["Fecha", "Ticker", "Operacion", "Acciones", "Precio"]
    tiene_flag = "Divs_En_Hoja" in df_ops.columns
    df = df_ops[cols_base + (["Divs_En_Hoja"] if tiene_flag else [])].copy()
    df["Fecha"] = pd.to_datetime(df["Fecha"], errors="coerce")
    df["Ticker"] = df["Ticker"].astype(str).str.strip().str.upper()
    df["Acciones"] = pd.to_numeric(df["Acciones"], errors="coerce")
    df["Precio"] = pd.to_numeric(df["Precio"], errors="coerce")
    if tiene_flag:
        df["Divs_En_Hoja"] = df["Divs_En_Hoja"].fillna(False).astype(bool)
    df = df.dropna(subset=["Fecha", "Ticker", "Operacion", "Acciones", "Precio"])
    df = df[(df["Ticker"] != "") & (df["Ticker"] != "NAN") & (df["Acciones"] > 0) & (df["Precio"] > 0)]

    n_antes = len(df)
    df["_f_key"] = df["Fecha"].dt.strftime("%Y-%m-%d")
    df["_a_key"] = df["Acciones"].round(6)
    df["_p_key"] = df["Precio"].round(6)
    df = df.drop_duplicates(subset=["_f_key", "Ticker", "Operacion", "_a_key", "_p_key"], keep="first")
    df = df.drop(columns=["_f_key", "_a_key", "_p_key"]).sort_values("Fecha").reset_index(drop=True)
    return df, (n_antes - len(df))


def extraer_dividendos_broker(df_raw: pd.DataFrame) -> pd.DataFrame:
    """
    Extrae opcionalmente los cobros reales de dividendos si el archivo del bróker los incluye.
    Si el archivo no trae filas de dividendos, devuelve un DataFrame vacío sin errores.
    """
    df = df_raw.copy()
    cols = list(df.columns)

    def _buscar(exactos, contiene, excluir=()):
        for c in cols:
            cl = str(c).strip().lower()
            if any(ex in cl for ex in excluir):
                continue
            if cl in exactos:
                return c
        for c in cols:
            cl = str(c).strip().lower()
            if any(ex in cl for ex in excluir):
                continue
            if any(p in cl for p in contiene):
                return c
        return None

    col_oper = _buscar(
        ("tipo operación", "tipo operacion", "operacion", "operación", "action", "side", "type", "tipo"),
        ("tipo oper", "oper", "action", "movim", "tipo"),
        excluir=("fech", "date", "id ", "order", "núm", "num"),
    )
    if col_oper is None:
        return pd.DataFrame()
    muestra = df[col_oper].dropna().astype(str).str.strip().head(15)
    if not muestra.empty and muestra.str.match(r"^\d+(\.0)?$").all():
        return pd.DataFrame()

    op_txt = df[col_oper].astype(str).str.strip().str.upper()
    mask_div = op_txt.str.contains(r"DIVID|CUPON|CUPÓN|PRIMA", regex=True, na=False)
    if not mask_div.any():
        return pd.DataFrame()

    df_d = df[mask_div].copy()
    col_fecha = _buscar(
        ("fecha operación", "fecha operacion", "fecha", "date", "pay date", "payment date", "datetime"),
        ("fech", "date"),
        excluir=("liquid", "settle", "valor", "value"),
    )
    col_ticker_dir = _buscar(("ticker", "symbol", "símbolo", "simbolo"), ("tick", "symbol", "símbolo", "simbolo"))
    col_isin = _buscar(("isin",), ("isin",))
    col_valor = _buscar(
        ("valor", "producto", "product", "instrument", "name", "empresa", "activo", "description"),
        ("valor", "product", "instrument", "empresa", "activo"),
        excluir=("fecha", "date", "importe", "total", "market"),
    )
    col_imp = _buscar(
        ("importe neto", "importe", "net amount", "total", "amount"),
        ("importe neto", "importe", "net amount", "amount", "total"),
    )
    col_acc = _buscar(
        ("acciones", "títulos/nominal", "titulos/nominal", "títulos", "titulos", "cantidad", "quantity", "shares"),
        ("título", "titulo", "acc", "cant", "quant", "share"),
        excluir=("precio", "price", "importe", "total"),
    )
    col_prec = _buscar(
        ("precio neto", "precio", "price"),
        ("precio", "price"),
        excluir=("total", "importe", "amount"),
    )
    col_merc = _buscar(("mercado", "market", "exchange", "bolsa"), ("mercad", "exchange", "bolsa"))
    col_div = _buscar(("divisa", "moneda", "currency", "ccy"), ("divisa", "moneda", "curr"))

    col_activo = col_ticker_dir or col_isin or col_valor
    if col_fecha is None or col_activo is None:
        return pd.DataFrame()

    if col_imp is not None:
        imp_num = df_d[col_imp].apply(limpiar_numero_europeo).abs()
    elif col_acc is not None and col_prec is not None:
        imp_num = (df_d[col_acc].apply(limpiar_numero_europeo) * df_d[col_prec].apply(limpiar_numero_europeo)).abs()
    else:
        return pd.DataFrame()

    out = pd.DataFrame({
        "Fecha": parsear_fecha_mixta(df_d[col_fecha]),
        "Ticker": df_d[col_activo].astype(str).str.strip().str.upper(),
        "Importe": imp_num,
        "Divisa": df_d[col_div].astype(str).str.strip().str.upper() if col_div is not None else "",
    })
    if col_isin is not None and col_ticker_dir is None:
        out["_ISIN"] = df_d[col_isin].astype(str).str.strip().str.upper()
    else:
        out["_ISIN"] = np.where(out["Ticker"].apply(es_isin), out["Ticker"], "")
    out["_Valor"] = df_d[col_valor].astype(str).str.strip() if col_valor is not None else ""
    out["_Mercado"] = df_d[col_merc].astype(str).str.strip() if col_merc is not None else ""
    out["_Divisa"] = out["Divisa"]

    out = out.dropna(subset=["Fecha", "Ticker", "Importe"])
    out = out[(out["Ticker"] != "") & (out["Ticker"] != "NAN") & (out["Importe"] > 0)]
    return out.reset_index(drop=True)


def finalizar_y_deduplicar_divs(df_divs: pd.DataFrame) -> pd.DataFrame:
    """Limpia a Fecha, Ticker, Importe, Divisa y deduplica cobros reales repetidos entre archivos."""
    if df_divs is None or df_divs.empty:
        return pd.DataFrame(columns=["Fecha", "Ticker", "Importe", "Divisa"])
    df = df_divs[["Fecha", "Ticker", "Importe", "Divisa"]].copy()
    df["Fecha"] = pd.to_datetime(df["Fecha"], errors="coerce")
    df["Ticker"] = df["Ticker"].astype(str).str.strip().str.upper()
    df["Importe"] = pd.to_numeric(df["Importe"], errors="coerce")
    df["Divisa"] = df["Divisa"].astype(str).str.strip().str.upper().replace("NAN", "")
    df = df.dropna(subset=["Fecha", "Ticker", "Importe"])
    df = df[(df["Ticker"] != "") & (df["Ticker"] != "NAN") & (df["Importe"] > 0)]
    df["_fk"] = df["Fecha"].dt.strftime("%Y-%m-%d")
    df["_ik"] = df["Importe"].round(4)
    df = df.drop_duplicates(subset=["_fk", "Ticker", "_ik", "Divisa"], keep="first")
    df = df.drop(columns=["_fk", "_ik"]).sort_values("Fecha").reset_index(drop=True)
    return df


# ==========================================
# PERSISTENCIA LOCAL DE OBJETIVOS (SOLO METAS UI, NO OPERACIONES)
# ==========================================
OBJETIVOS_FILE = "objetivos_cartera.json"

DEFAULT_OBJETIVOS = {
    "nombre_cartera": "Mi cartera DGI",
    "divisa_base": "EUR",
    "doble_retencion": True,
    "liquidez": 0.0,
    "objetivo_inversion": 75000.0,
    "objetivo_div_mensual": 150.0,
    "etiqueta_meta_3": "Alquiler",
    "objetivo_meta_3": 250.0,
    "grupos": {},
}


def cargar_objetivos() -> dict:
    res = DEFAULT_OBJETIVOS.copy()
    if os.path.exists(OBJETIVOS_FILE):
        try:
            with open(OBJETIVOS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                res.update(data)
        except Exception:
            pass
    return res


def guardar_objetivos(data: dict) -> bool:
    try:
        with open(OBJETIVOS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        return True
    except Exception:
        return False


# ==========================================
# DESCARGA CACHEADA DE MERCADO Y BENCHMARKS
# ==========================================
@st.cache_data(ttl=1800, show_spinner=False)
def descargar_mercado_cartera(tickers_tuple: tuple, min_date_iso: str):
    """Descarga precios históricos, dividendos, divisa, forward dividend y FX (cacheado 30 min)."""
    min_date = pd.Timestamp(min_date_iso) - pd.DateOffset(days=5)
    dict_hist = {}
    dict_divs = {}
    dict_curr = {}
    dict_fdiv = {}
    dict_name = {}
    dict_country = {}
    dict_pay_info = {}

    for t in tickers_tuple:
        try:
            tk = yf.Ticker(t)
            hist = tk.history(start=min_date, auto_adjust=False)
            if hist.empty:
                continue
            hist.index = hist.index.tz_localize(None).normalize()
            hist = hist[~hist.index.duplicated(keep="last")]

            if "Dividends" in hist.columns and hist["Dividends"].sum() > 0:
                divs = hist["Dividends"]
            else:
                d_raw = tk.dividends
                if not d_raw.empty:
                    try:
                        d_raw.index = d_raw.index.tz_localize(None).normalize()
                    except Exception:
                        pass
                    d_raw = d_raw[~d_raw.index.duplicated(keep="last")]
                    divs = d_raw[d_raw.index >= min_date]
                else:
                    divs = pd.Series(dtype=float)

            info = tk.info or {}
            curr = info.get("currency", "USD")
            es_uk = (curr == "GBp")
            close_s = hist["Close"].copy()
            if es_uk:
                close_s = close_s / 100.0
                if not divs.empty:
                    divs = divs / 100.0

            f_div = info.get("dividendRate", info.get("trailingAnnualDividendRate", 0.0))
            if f_div is None or f_div == 0.0:
                f_div = float(divs.tail(4).sum()) if len(divs) >= 4 else (float(divs.iloc[-1]) * 4.0 if not divs.empty else 0.0)
            if es_uk and f_div > 0:
                f_div = f_div / 100.0

            dict_hist[t] = close_s
            dict_divs[t] = divs
            dict_curr[t] = curr
            dict_fdiv[t] = float(f_div or 0.0)
            dict_name[t] = info.get("shortName") or info.get("longName") or t
            dict_country[t] = info.get("country") or ""

            # Fecha real de pago anunciada (dividendDate) + desfase respecto a exDividendDate
            ex_ts = info.get("exDividendDate")
            pay_ts = info.get("dividendDate")
            ex_dt = pd.to_datetime(int(ex_ts), unit="s").normalize() if ex_ts else None
            pay_dt = pd.to_datetime(int(pay_ts), unit="s").normalize() if pay_ts else None
            offset_d = None
            if ex_dt is not None and pay_dt is not None and 0 <= (pay_dt - ex_dt).days <= 90:
                offset_d = int((pay_dt - ex_dt).days)
            dict_pay_info[t] = {
                "ex_dt": ex_dt,
                "pay_dt": pay_dt,
                "offset_days": offset_d,
            }
        except Exception:
            continue

    # Tipos de cambio históricos frente al EUR (EURXXX=X => cuántas unidades de XXX por 1 EUR)
    fx_hist = {}
    fx_hoy = {"EUR": 1.0, "USD": 1.0, "GBP": 1.0, "GBp": 1.0, "CHF": 1.0, "CAD": 1.0, "DKK": 7.45}
    pares = [("USD", "EURUSD=X"), ("GBP", "EURGBP=X"), ("CHF", "EURCHF=X"), ("CAD", "EURCAD=X"), ("DKK", "EURDKK=X")]
    for div_code, sym_fx in pares:
        try:
            s_fx = yf.Ticker(sym_fx).history(start=min_date)["Close"]
            if not s_fx.empty:
                s_fx.index = s_fx.index.tz_localize(None).normalize()
                s_fx = s_fx[~s_fx.index.duplicated(keep="last")]
                fx_hist[div_code] = s_fx
                fx_hoy[div_code] = float(s_fx.iloc[-1])
                if div_code == "GBP":
                    fx_hist["GBp"] = s_fx
                    fx_hoy["GBp"] = fx_hoy["GBP"]
        except Exception:
            pass

    return {
        "hist": dict_hist,
        "divs": dict_divs,
        "curr": dict_curr,
        "fdiv": dict_fdiv,
        "name": dict_name,
        "country": dict_country,
        "pay_info": dict_pay_info,
        "fx_hist": fx_hist,
        "fx_hoy": fx_hoy,
    }


@st.cache_data(ttl=1800, show_spinner=False)
def descargar_benchmark(
    nombre_bench: str,
    min_date_iso: str,
    divisa_base: str = "EUR",
    con_dividendos: bool = True,
) -> pd.Series:
    """
    Descarga el benchmark elegido (S&P 500, MSCI World, STOXX 600 o IBEX 35) y lo convierte a la
    divisa base de la cartera (EUR o USD) para que la comparativa incluya el efecto divisa.
    También respeta el modo Con dividendos (Total Return) vs Sin dividendos (Precio).
    """
    if not nombre_bench or nombre_bench == "Sin índice":
        return pd.Series(dtype=float)

    min_date = pd.Timestamp(min_date_iso) - pd.DateOffset(days=10)
    if nombre_bench == "S&P 500":
        # (ticker, divisa_nativa, auto_adjust)
        if con_dividendos:
            candidatos = [("^SP500TR", "USD", True), ("SPY", "USD", True), ("^GSPC", "USD", False)]
        else:
            candidatos = [("^GSPC", "USD", False)]
    elif nombre_bench == "STOXX 600":
        if con_dividendos:
            candidatos = [("EXSA.DE", "EUR", True), ("^STOXX", "EUR", False)]
        else:
            candidatos = [("^STOXX", "EUR", False), ("EXSA.DE", "EUR", False)]
    elif nombre_bench == "IBEX 35":
        if con_dividendos:
            candidatos = [("BBVAI.MC", "EUR", True), ("LYXIB.MC", "EUR", True), ("^IBEX", "EUR", False)]
        else:
            candidatos = [("^IBEX", "EUR", False), ("BBVAI.MC", "EUR", False)]
    else:
        if con_dividendos:
            candidatos = [("URTH", "USD", True), ("IWDA.AS", "EUR", True)]
        else:
            candidatos = [("URTH", "USD", False), ("IWDA.AS", "EUR", False)]

    serie_raw = pd.Series(dtype=float)
    div_nativa = "USD"
    for sym, div_nat, adj in candidatos:
        try:
            h = yf.Ticker(sym).history(start=min_date, auto_adjust=adj)
            if not h.empty:
                s = h["Close"].copy()
                s.index = s.index.tz_localize(None).normalize()
                s = s[~s.index.duplicated(keep="last")]
                serie_raw = s
                div_nativa = div_nat
                break
        except Exception:
            continue

    if serie_raw.empty:
        return serie_raw

    # Convertir divisa nativa del índice -> divisa_base de la cartera
    if div_nativa != divisa_base:
        try:
            fx_h = yf.Ticker("EURUSD=X").history(start=min_date)["Close"]
            if not fx_h.empty:
                fx_h.index = fx_h.index.tz_localize(None).normalize()
                fx_h = fx_h[~fx_h.index.duplicated(keep="last")]
                fx_al = fx_h.reindex(serie_raw.index).ffill().bfill()
                if div_nativa == "USD" and divisa_base == "EUR":
                    serie_raw = serie_raw / fx_al.replace(0, np.nan)
                elif div_nativa == "EUR" and divisa_base == "USD":
                    serie_raw = serie_raw * fx_al
                serie_raw = serie_raw.dropna()
        except Exception:
            pass

    return serie_raw


# ==========================================
# MOTOR ANALÍTICO DEL DASHBOARD (TWR, P/G VENTAS, DIARIO, DIVIDENDOS)
# ==========================================
def calcular_metricas_dashboard(
    df_ops: pd.DataFrame,
    mercado: dict,
    retencion_pct: float = 19.0,
    divisa_base: str = "EUR",
    liquidez: float = 0.0,
    doble_retencion: bool = True,
    df_divs_broker: pd.DataFrame | None = None,
) -> dict:
    """
    Calcula todas las métricas del Dashboard en la divisa base elegida (EUR o USD):
    - Valor cartera, variación diaria real (€/$ y %)
    - Rentabilidad total (con y sin dividendos)
    - Ganancias latentes, P/G realizadas de ventas (y registro IRPF), Dividendos totales y año en curso
    - Doble retención por país (origen + destino) y desplazamiento a fecha real de pago
    - Yield on Cost, Yield actual, Dividendo mensual neto proyectado, Posiciones
    - Serie diaria TWR (Time-Weighted Return) con y sin dividendos para comparar vs S&P 500 / MSCI World
    """
    ret_destino = retencion_pct / 100.0
    net_factor_base = 1.0 - ret_destino
    dict_hist = mercado["hist"]
    dict_divs = mercado["divs"]
    dict_curr = mercado["curr"]
    dict_fdiv = mercado["fdiv"]
    dict_name = mercado["name"]
    dict_country = mercado.get("country", {})
    dict_pay_info = mercado.get("pay_info", {})
    fx_hist = mercado["fx_hist"]
    fx_hoy = mercado["fx_hoy"]

    tickers_todos = sorted(df_ops["Ticker"].unique().tolist())
    tickers_validos = [t for t in tickers_todos if t in dict_hist]
    tickers_omitidos = [t for t in tickers_todos if t not in dict_hist]

    if not tickers_validos:
        return {"ok": False, "omitidos": tickers_omitidos}

    df_v = df_ops[df_ops["Ticker"].isin(tickers_validos)].sort_values("Fecha").copy()
    min_date = df_v["Fecha"].min().normalize()
    max_date = max(pd.Timestamp.today().normalize(), df_v["Fecha"].max().normalize())
    rango = pd.date_range(start=min_date, end=max_date, freq="D")

    # Construir matrices de precios y dividendos en EUR primero, y luego multiplicar por factor EUR->divisa_base
    precios_df = pd.DataFrame({t: dict_hist[t] for t in tickers_validos}).reindex(rango).ffill().bfill().fillna(0.0)
    divs_df = pd.DataFrame({t: dict_divs[t] for t in tickers_validos}).reindex(rango).fillna(0.0)

    # Series FX diarias (unidades de divisa por 1 EUR)
    fx_df = pd.DataFrame(1.0, index=rango, columns=["EUR"])
    for div_c, s_fx in fx_hist.items():
        fx_df[div_c] = s_fx.reindex(rango).ffill().bfill().fillna(fx_hoy.get(div_c, 1.0))

    eur_a_base_serie = fx_df["USD"] if (divisa_base == "USD" and "USD" in fx_df.columns) else pd.Series(1.0, index=rango)
    eur_a_base_hoy = float(eur_a_base_serie.iloc[-1])

    def _serie_a_base(div_code: str) -> pd.Series:
        # 1 unidad de div_code -> divisa_base
        if div_code == "EUR":
            en_eur = pd.Series(1.0, index=rango)
        elif div_code in fx_df.columns:
            en_eur = 1.0 / fx_df[div_code].replace(0, np.nan).fillna(1.0)
        else:
            en_eur = pd.Series(1.0 / max(fx_hoy.get(div_code, 1.0), 1e-6), index=rango)
        return en_eur * eur_a_base_serie

    precios_base = pd.DataFrame(index=rango, columns=tickers_validos, dtype=float)
    divs_base = pd.DataFrame(index=rango, columns=tickers_validos, dtype=float)
    conv_ticker = {}
    for t in tickers_validos:
        c_t = dict_curr.get(t, "USD")
        s_conv = _serie_a_base(c_t)
        conv_ticker[t] = s_conv
        precios_base[t] = precios_df[t] * s_conv
        divs_base[t] = divs_df[t] * s_conv

    # Recorrer operaciones cronológicamente: posiciones, coste medio, P/G realizadas de ventas y flujos diarios
    has_div_flag = "Divs_En_Hoja" in df_v.columns
    sh_actual = {t: 0.0 for t in tickers_validos}
    sh_con_hoja = {t: 0.0 for t in tickers_validos}
    sh_sin_hoja = {t: 0.0 for t in tickers_validos}
    coste_base_actual = {t: 0.0 for t in tickers_validos}
    coste_orig_actual = {t: 0.0 for t in tickers_validos}
    pg_ventas_total = 0.0
    ventas_log = []

    ops_por_dia = {}
    for _, row in df_v.iterrows():
        f_d = row["Fecha"].normalize()
        ops_por_dia.setdefault(f_d, []).append(row)

    shares_mat = np.zeros((len(rango), len(tickers_validos)), dtype=float)
    shares_con_mat = np.zeros((len(rango), len(tickers_validos)), dtype=float)
    shares_sin_mat = np.zeros((len(rango), len(tickers_validos)), dtype=float)
    t_idx = {t: i for i, t in enumerate(tickers_validos)}
    coste_activo_diario = np.zeros(len(rango), dtype=float)
    pg_ventas_acum_diario = np.zeros(len(rango), dtype=float)
    buys_cost_diario = np.zeros(len(rango), dtype=float)
    sells_proceeds_diario = np.zeros(len(rango), dtype=float)
    trade_pnl_intraday = np.zeros(len(rango), dtype=float)

    for i_d, dt in enumerate(rango):
        if dt in ops_por_dia:
            for row in ops_por_dia[dt]:
                t = row["Ticker"]
                op = row["Operacion"]
                a = float(row["Acciones"])
                p_orig = float(row["Precio"])
                es_con_hoja = bool(row["Divs_En_Hoja"]) if has_div_flag else False
                curr_t = dict_curr.get(t, "USD")
                p_ref_orig = float(precios_df.at[dt, t])
                # Ajuste seguro peniques GBp vs libras GBP
                if curr_t == "GBp" and p_ref_orig > 0 and p_orig > p_ref_orig * 20:
                    p_orig = p_orig / 100.0
                fx_conv_d = float(conv_ticker[t].at[dt])
                p_base = p_orig * fx_conv_d
                p_close_base = float(precios_base.at[dt, t])

                if op == "Compra":
                    sh_actual[t] += a
                    if es_con_hoja:
                        sh_con_hoja[t] += a
                    else:
                        sh_sin_hoja[t] += a
                    coste_orig_actual[t] += a * p_orig
                    coste_base_actual[t] += a * p_base
                    buys_cost_diario[i_d] += a * p_base
                    trade_pnl_intraday[i_d] += a * (p_close_base - p_base)
                elif op == "Venta" and sh_actual[t] > 0:
                    a_eff = min(a, sh_actual[t])
                    pmp_base = coste_base_actual[t] / sh_actual[t]
                    pmp_orig = coste_orig_actual[t] / sh_actual[t]
                    coste_vendido_base = a_eff * pmp_base
                    importe_venta_base = a_eff * p_base
                    pg_op = importe_venta_base - coste_vendido_base
                    pg_ventas_total += pg_op

                    p_prev_base = float(precios_base.iloc[i_d - 1, t_idx[t]]) if i_d > 0 else p_base
                    trade_pnl_intraday[i_d] += a_eff * (p_base - p_prev_base)
                    sells_proceeds_diario[i_d] += importe_venta_base

                    sh_actual[t] -= a_eff
                    if es_con_hoja:
                        q_v = min(a_eff, sh_con_hoja[t])
                        sh_con_hoja[t] -= q_v
                        sh_sin_hoja[t] = max(0.0, sh_sin_hoja[t] - (a_eff - q_v))
                    else:
                        q_v = min(a_eff, sh_sin_hoja[t])
                        sh_sin_hoja[t] -= q_v
                        sh_con_hoja[t] = max(0.0, sh_con_hoja[t] - (a_eff - q_v))
                    coste_base_actual[t] = max(0.0, coste_base_actual[t] - coste_vendido_base)
                    coste_orig_actual[t] = max(0.0, coste_orig_actual[t] - a_eff * pmp_orig)

                    ventas_log.append({
                        "Fecha": dt,
                        "Año": dt.year,
                        "Ticker": t,
                        "Acciones": a_eff,
                        "Precio Compra Medio": pmp_base,
                        "Precio Venta": p_base,
                        "Coste": coste_vendido_base,
                        "Importe Venta": importe_venta_base,
                        "P/G Realizada": pg_op,
                        "Rentabilidad %": (pg_op / coste_vendido_base * 100.0) if coste_vendido_base > 0 else 0.0,
                    })

        for t, idx_col in t_idx.items():
            shares_mat[i_d, idx_col] = sh_actual[t]
            shares_con_mat[i_d, idx_col] = sh_con_hoja[t]
            shares_sin_mat[i_d, idx_col] = sh_sin_hoja[t]
        coste_activo_diario[i_d] = sum(coste_base_actual.values())
        pg_ventas_acum_diario[i_d] = pg_ventas_total

    daily_shares = pd.DataFrame(shares_mat, index=rango, columns=tickers_validos)
    daily_shares_prev = daily_shares.shift(1).fillna(0.0)
    daily_shares_con_prev = pd.DataFrame(shares_con_mat, index=rango, columns=tickers_validos).shift(1).fillna(0.0)
    daily_shares_sin_prev = pd.DataFrame(shares_sin_mat, index=rango, columns=tickers_validos).shift(1).fillna(0.0)
    daily_value_series = (daily_shares * precios_base).sum(axis=1)

    # Factor neto por empresa (doble retención origen + destino o solo destino 19 %)
    net_factor_ticker = {}
    ret_origen_ticker = {}
    for t in tickers_validos:
        r_orig = retencion_origen_por_pais(t, dict_country.get(t, ""))
        ret_origen_ticker[t] = r_orig
        net_factor_ticker[t] = ((1.0 - r_orig) * (1.0 - ret_destino)) if doble_retencion else (1.0 - ret_destino)

    # Modo híbrido de dividendos históricos:
    # 1) Si el archivo del bróker trajo cobros reales (df_divs_broker), se usan EXACTOS para
    #    las empresas presentes en esa hoja (hasta la última fecha cubierta por la hoja del bróker).
    # 2) Para fechas posteriores a la hoja del bróker, empresas sin dividendos en la hoja
    #    (p. ej. otro bróker que solo exporte compras/ventas) y todas las previsiones futuras,
    #    se usa el cálculo automático con doble retención por país + fecha real de pago.
    hoy_ts = pd.Timestamp.today().normalize()
    fin_proy_ts = hoy_ts + pd.DateOffset(months=12)
    divs_gross_mat = pd.DataFrame(0.0, index=rango, columns=tickers_validos)
    divs_net_mat = pd.DataFrame(0.0, index=rango, columns=tickers_validos)
    pagos_ya_devengados_futuros = []

    tickers_con_div_real = set()
    min_fecha_div_por_ticker = {}
    max_fecha_div_broker = None
    n_cobros_reales_usados = 0
    if isinstance(df_divs_broker, pd.DataFrame) and not df_divs_broker.empty:
        dfb = df_divs_broker[df_divs_broker["Ticker"].isin(tickers_validos)].copy()
        if not dfb.empty:
            dfb["Fecha"] = pd.to_datetime(dfb["Fecha"], errors="coerce").dt.normalize()
            dfb = dfb.dropna(subset=["Fecha"])
            if not dfb.empty:
                max_fecha_div_broker = dfb["Fecha"].max()
                tickers_con_div_real = set(dfb["Ticker"].unique().tolist())
                min_fecha_div_por_ticker = dfb.groupby("Ticker")["Fecha"].min().to_dict()
                # Cachear serie de conversión para divisas presentes en dfb
                conv_div_cache = {}
                for _, r_db in dfb.iterrows():
                    t_b = r_db["Ticker"]
                    dt_b = r_db["Fecha"]
                    if dt_b > hoy_ts:
                        continue
                    imp_net_orig = float(r_db["Importe"])
                    div_b = str(r_db.get("Divisa", "")).strip().upper()
                    if div_b == "GBX":
                        imp_net_orig = imp_net_orig / 100.0
                        div_b = "GBP"
                    if not div_b:
                        c_t = dict_curr.get(t_b, "USD")
                        div_b = "GBP" if c_t == "GBp" else c_t
                    if div_b not in conv_div_cache:
                        conv_div_cache[div_b] = _serie_a_base(div_b)
                    s_c_b = conv_div_cache[div_b]
                    fx_b = float(s_c_b.at[dt_b]) if dt_b in s_c_b.index else (float(s_c_b.iloc[0]) if dt_b < s_c_b.index[0] else float(s_c_b.iloc[-1]))
                    net_val_b = imp_net_orig * fx_b
                    nf_est = max(net_factor_ticker.get(t_b, 0.81), 0.1)
                    gross_val_b = net_val_b / nf_est
                    dt_slot = dt_b if dt_b in divs_net_mat.index else (divs_net_mat.index[0] if dt_b < divs_net_mat.index[0] else divs_net_mat.index[-1])
                    divs_net_mat.at[dt_slot, t_b] += net_val_b
                    divs_gross_mat.at[dt_slot, t_b] += gross_val_b
                    n_cobros_reales_usados += 1

    real_net_mat = divs_net_mat.copy()

    for t in tickers_validos:
        s_d_orig = divs_df[t]
        ex_dates = s_d_orig[s_d_orig > 1e-8]
        if ex_dates.empty:
            continue
        p_info = dict_pay_info.get(t, {})
        offset_d = desfase_pago_dias(t, p_info)
        ex_anunc = p_info.get("ex_dt")
        pay_anunc = p_info.get("pay_dt")
        nf_t = net_factor_ticker[t]
        nf_doble_t = (1.0 - ret_origen_ticker[t]) * (1.0 - ret_destino)
        s_conv_t = conv_ticker[t]
        usa_real_t = (t in tickers_con_div_real) and (max_fecha_div_broker is not None)
        min_f_t = min_fecha_div_por_ticker.get(t)

        for ex_dt, div_u_orig in ex_dates.items():
            sh_ex = float(daily_shares_prev.at[ex_dt, t])
            if sh_ex <= 0.001:
                continue
            if ex_anunc is not None and pay_anunc is not None and abs((ex_dt - ex_anunc).days) <= 4:
                pay_dt = pay_anunc
                es_conf_pay = True
            else:
                pay_dt = ex_dt + pd.Timedelta(days=int(offset_d))
                es_conf_pay = False

            fx_pay = float(s_conv_t.at[pay_dt]) if pay_dt in s_conv_t.index else float(s_conv_t.iloc[-1])
            gross_val = sh_ex * float(div_u_orig) * fx_pay
            net_val = gross_val * nf_t

            if pay_dt <= hoy_ts:
                en_rango_real = (
                    usa_real_t
                    and min_f_t is not None
                    and (min_f_t - pd.Timedelta(days=15)) <= pay_dt <= max_fecha_div_broker
                )
                sh_auto = sh_ex
                if en_rango_real:
                    if has_div_flag:
                        # Acciones procedentes de archivos SIN dividendos (p. ej. La Caixa) SIEMPRE se calculan automáticamente;
                        # las procedentes del bróker CON dividendos ya vienen en real_net_mat.
                        sh_auto = float(daily_shares_sin_prev.at[ex_dt, t])
                    else:
                        # Respaldo si aún no se re-subió con Divs_En_Hoja: comprobar si el cobro real del bróker
                        # solo cubre una parte de las acciones totales (segundo bróker sin dividendos apuntados).
                        w_ini = max(rango[0], pay_dt - pd.Timedelta(days=30))
                        w_fin = min(rango[-1], pay_dt + pd.Timedelta(days=30))
                        real_net_win = float(real_net_mat[t].loc[w_ini:w_fin].sum())
                        expected_net_doble = sh_ex * float(div_u_orig) * fx_pay * max(nf_doble_t, 0.1)
                        if real_net_win <= 0.01:
                            sh_auto = sh_ex
                        elif expected_net_doble > 0.01 and real_net_win < expected_net_doble * 0.78:
                            sh_cubiertas = sh_ex * (real_net_win / expected_net_doble)
                            sh_auto = max(0.0, sh_ex - sh_cubiertas)
                        else:
                            sh_auto = 0.0
                if sh_auto <= 0.001:
                    continue
                g_add = sh_auto * float(div_u_orig) * fx_pay
                n_add = g_add * nf_t
                dt_slot = pay_dt if pay_dt in divs_gross_mat.index else divs_gross_mat.index[-1]
                divs_gross_mat.at[dt_slot, t] += g_add
                divs_net_mat.at[dt_slot, t] += n_add
            elif pay_dt <= fin_proy_ts and net_val > 0.01:
                pagos_ya_devengados_futuros.append({
                    "Fecha": pay_dt,
                    "Año": pay_dt.year,
                    "Mes": pay_dt.month,
                    "Dia": pay_dt.day,
                    "Ticker": t,
                    "Importe Neto": float(net_val),
                    "Confirmado": es_conf_pay,
                })

    daily_divs_gross = divs_gross_mat.sum(axis=1)
    daily_divs_net = divs_net_mat.sum(axis=1)

    # Cálculo exacto de TWR diario (inmune a aportaciones/retiradas de capital)
    p_vals = precios_base.values
    sh_prev_vals = daily_shares_prev.values
    v_prev = daily_value_series.shift(1).fillna(0.0).values

    # Cambio de mercado puro sobre acciones que ya estaban en cartera ayer
    delta_p = np.vstack([np.zeros((1, len(tickers_validos))), np.diff(p_vals, axis=0)])
    mkt_pnl_prev_shares = (sh_prev_vals * delta_p).sum(axis=1)
    mkt_pnl_total = mkt_pnl_prev_shares + trade_pnl_intraday

    base_capital = v_prev + buys_cost_diario
    r_sin_div = np.zeros(len(rango), dtype=float)
    r_con_div = np.zeros(len(rango), dtype=float)
    div_net_vals = daily_divs_net.values

    for i_d in range(len(rango)):
        if base_capital[i_d] > 1.0:
            r_s = mkt_pnl_total[i_d] / base_capital[i_d]
            r_c = (mkt_pnl_total[i_d] + div_net_vals[i_d]) / base_capital[i_d]
            # Clamping de seguridad contra picos anómalos de datos en días sin volumen
            r_sin_div[i_d] = float(np.clip(r_s, -0.5, 0.5))
            r_con_div[i_d] = float(np.clip(r_c, -0.5, 0.5))

    df_twr = pd.DataFrame({
        "valor": daily_value_series.values,
        "coste": coste_activo_diario,
        "pg_ventas": pg_ventas_acum_diario,
        "compras": buys_cost_diario,
        "ventas": sells_proceeds_diario,
        "div_net": div_net_vals,
        "div_net_acum": np.cumsum(div_net_vals),
        "r_sin_div": r_sin_div,
        "r_con_div": r_con_div,
    }, index=rango)

    # Cambio de hoy (último día hábil con movimiento de mercado real)
    valor_invertido_hoy = float(daily_value_series.iloc[-1])
    cambio_hoy_abs = 0.0
    cambio_hoy_pct = 0.0
    ultima_fecha_mercado = rango[-1]
    # Buscar último día en que hubo precio real en al menos un ticker activo
    fechas_reales = [dict_hist[t].index.max() for t in tickers_validos if sh_actual[t] > 0.001 and not dict_hist[t].empty]
    if fechas_reales:
        ultima_fecha_mercado = max(fechas_reales)
        # Variación diaria respecto al cierre anterior real de cada acción activa
        valor_prev_real = 0.0
        for t in tickers_validos:
            acc_t = sh_actual[t]
            if acc_t <= 0.001:
                continue
            s_t = dict_hist[t]
            fx_t_hoy = float(conv_ticker[t].iloc[-1])
            p_ult = float(s_t.iloc[-1]) * fx_t_hoy
            p_ant = float(s_t.iloc[-2]) * fx_t_hoy if len(s_t) >= 2 else p_ult
            cambio_hoy_abs += acc_t * (p_ult - p_ant)
            valor_prev_real += acc_t * p_ant
        if valor_prev_real > 0:
            cambio_hoy_pct = (cambio_hoy_abs / valor_prev_real) * 100.0

    # Posiciones activas y cerradas detalladas
    posiciones_rows = []
    cerradas_rows = []
    coste_activo_total = 0.0
    valor_activo_total = 0.0
    div_anual_bruto_proy = 0.0
    div_anual_neto_proy = 0.0
    divs_net_por_ticker = divs_net_mat.sum(axis=0)
    pg_ventas_por_ticker = {}
    for v_item in ventas_log:
        pg_ventas_por_ticker[v_item["Ticker"]] = pg_ventas_por_ticker.get(v_item["Ticker"], 0.0) + v_item["P/G Realizada"]

    for t in tickers_validos:
        acc_t = sh_actual[t]
        div_cob_t = float(divs_net_por_ticker.get(t, 0.0))
        pg_v_t = float(pg_ventas_por_ticker.get(t, 0.0))
        if acc_t <= 0.001:
            cerradas_rows.append({
                "Ticker": t,
                "Empresa": dict_name.get(t, t),
                "P/G Ventas": pg_v_t,
                "Divs Cobrados": div_cob_t,
                "Ganancia Total": pg_v_t + div_cob_t,
            })
            continue
        curr_t = dict_curr.get(t, "USD")
        fx_t_hoy = float(conv_ticker[t].iloc[-1])
        nf_t = net_factor_ticker[t]
        s_t = dict_hist[t]
        p_ult_orig = float(s_t.iloc[-1])
        p_ant_orig = float(s_t.iloc[-2]) if len(s_t) >= 2 else p_ult_orig
        var_dia_pct = ((p_ult_orig - p_ant_orig) / p_ant_orig * 100.0) if p_ant_orig > 0 else 0.0

        val_t = acc_t * p_ult_orig * fx_t_hoy
        cost_t = coste_base_actual[t]
        lat_t = val_t - cost_t
        lat_pct = (lat_t / cost_t * 100.0) if cost_t > 0 else 0.0

        fdiv_u_base = dict_fdiv.get(t, 0.0) * fx_t_hoy
        div_anual_bruto_t = acc_t * fdiv_u_base
        div_anual_neto_t = div_anual_bruto_t * nf_t

        pmc_base = cost_t / acc_t if acc_t > 0 else 0.0
        pmc_orig = coste_orig_actual[t] / acc_t if acc_t > 0 else 0.0
        curr_norm_t = "GBP" if curr_t == "GBp" else curr_t
        p_act_base = p_ult_orig * fx_t_hoy
        yoc_bruto_t = (fdiv_u_base / pmc_base * 100.0) if pmc_base > 0 else 0.0
        yld_bruto_t = (fdiv_u_base / p_act_base * 100.0) if p_act_base > 0 else 0.0
        yoc_t = yoc_bruto_t * nf_t
        yld_t = yld_bruto_t * nf_t

        coste_activo_total += cost_t
        valor_activo_total += val_t
        div_anual_bruto_proy += div_anual_bruto_t
        div_anual_neto_proy += div_anual_neto_t

        posiciones_rows.append({
            "Ticker": t,
            "Empresa": dict_name.get(t, t),
            "Acciones": acc_t,
            "PMC": pmc_base,
            "PMC Orig": pmc_orig,
            "Precio": p_act_base,
            "Precio Orig": p_ult_orig,
            "Divisa Orig": curr_norm_t,
            "Hoy %": var_dia_pct,
            "Coste": cost_t,
            "Valor": val_t,
            "Ganancia Latente": lat_t,
            "Ganancia %": lat_pct,
            "P/G Ventas": pg_v_t,
            "Divs Cobrados": div_cob_t,
            "Div Anual Neto": div_anual_neto_t,
            "DPA Anual": fdiv_u_base,
            "YoC %": yoc_t,
            "YoC Bruto %": yoc_bruto_t,
            "Yield %": yld_t,
            "Yield Bruto %": yld_bruto_t,
            "Ret Efectiva %": (1.0 - nf_t) * 100.0,
        })

    posiciones_df = pd.DataFrame(posiciones_rows)
    if not posiciones_df.empty:
        posiciones_df["Peso %"] = (posiciones_df["Valor"] / valor_activo_total * 100.0) if valor_activo_total > 0 else 0.0
        posiciones_df["% Invertido"] = (posiciones_df["Coste"] / coste_activo_total * 100.0) if coste_activo_total > 0 else 0.0
        posiciones_df = posiciones_df.sort_values("Valor", ascending=False).reset_index(drop=True)
    cerradas_df = pd.DataFrame(cerradas_rows)
    if not cerradas_df.empty:
        cerradas_df = cerradas_df.sort_values("Ganancia Total", ascending=False).reset_index(drop=True)

    ganancias_latentes = valor_activo_total - coste_activo_total
    dividendos_totales = float(daily_divs_net.sum())
    anio_actual = datetime.now().year
    dividendos_anio_actual = float(daily_divs_net[daily_divs_net.index.year == anio_actual].sum())
    div_mensual_neto = div_anual_neto_proy / 12.0

    yoc_cartera = (div_anual_bruto_proy / coste_activo_total * 100.0) if coste_activo_total > 0 else 0.0
    yield_actual_cartera = (div_anual_bruto_proy / valor_activo_total * 100.0) if valor_activo_total > 0 else 0.0
    yoc_neto_cartera = (div_anual_neto_proy / coste_activo_total * 100.0) if coste_activo_total > 0 else 0.0
    yield_neto_cartera = (div_anual_neto_proy / valor_activo_total * 100.0) if valor_activo_total > 0 else 0.0

    # Rentabilidad acumulada sobre capital (igual al Hero Card de la captura)
    base_rent = coste_activo_total if coste_activo_total > 0 else 1.0
    rent_desde_inicio_con_div = ((ganancias_latentes + pg_ventas_total + dividendos_totales) / base_rent) * 100.0
    rent_desde_inicio_sin_div = ((ganancias_latentes + pg_ventas_total) / base_rent) * 100.0

    # Dividendos diarios positivos (agregados y detallados por empresa, YA en fecha real de pago)
    divs_hist_df = pd.DataFrame({
        "Fecha": daily_divs_net.index,
        "Dividendo Neto": daily_divs_net.values,
        "Dividendo Bruto": daily_divs_gross.values,
    })
    divs_hist_df = divs_hist_df[divs_hist_df["Dividendo Neto"] > 0].reset_index(drop=True)

    # Detalle de cada cobro por empresa y fecha real de pago
    detalle_rows = []
    for t in tickers_validos:
        s_dn = divs_net_mat[t]
        pos_mask = s_dn > 1e-6
        if pos_mask.any():
            for dt_c, val_n in s_dn[pos_mask].items():
                detalle_rows.append({
                    "Fecha": dt_c,
                    "Año": dt_c.year,
                    "Mes": dt_c.month,
                    "Dia": dt_c.day,
                    "Ticker": t,
                    "Dividendo Neto": float(val_n),
                    "Dividendo Bruto": float(divs_gross_mat.at[dt_c, t]),
                })
    divs_detalle_df = pd.DataFrame(detalle_rows)
    if not divs_detalle_df.empty:
        divs_detalle_df = divs_detalle_df.sort_values("Fecha").reset_index(drop=True)

    # Previsión de próximos cobros (próximos 12 meses):
    # primero los ya devengados pendientes de pago (ex-div <= hoy, pago > hoy), y luego los próximos pagos proyectados
    previstos_rows = list(pagos_ya_devengados_futuros)
    for t in tickers_validos:
        acc_t = sh_actual[t]
        if acc_t <= 0.001:
            continue
        fx_t_hoy = float(conv_ticker[t].iloc[-1])
        nf_t = net_factor_ticker[t]
        fdiv_u_net = dict_fdiv.get(t, 0.0) * fx_t_hoy * nf_t
        s_div_t = dict_divs.get(t, pd.Series(dtype=float))
        s_div_t = s_div_t[s_div_t > 0] if not s_div_t.empty else pd.Series(dtype=float)

        if s_div_t.empty:
            continue

        hace_13m = hoy_ts - pd.DateOffset(months=13)
        rec = s_div_t[s_div_t.index >= hace_13m]
        if rec.empty:
            rec = s_div_t.tail(4)
        if len(rec) > 12:
            rec = rec.tail(12)

        suma_rec_orig = float(rec.sum())
        p_info = dict_pay_info.get(t, {})
        pay_anunciado = p_info.get("pay_dt")
        offset_dias = desfase_pago_dias(t, p_info)

        fechas_ya_en_prev = [r["Fecha"] for r in previstos_rows if r["Ticker"] == t]

        if pay_anunciado is not None and hoy_ts < pay_anunciado <= fin_proy_ts:
            if not any(abs((pay_anunciado - fy).days) <= 18 for fy in fechas_ya_en_prev):
                ult_val_orig = float(rec.iloc[-1])
                est_anunc = (acc_t * fdiv_u_net * (ult_val_orig / suma_rec_orig)) if (fdiv_u_net > 0 and suma_rec_orig > 0) else (acc_t * ult_val_orig * fx_t_hoy * nf_t)
                if est_anunc > 0.01:
                    fechas_ya_en_prev.append(pay_anunciado)
                    previstos_rows.append({
                        "Fecha": pay_anunciado,
                        "Año": pay_anunciado.year,
                        "Mes": pay_anunciado.month,
                        "Dia": pay_anunciado.day,
                        "Ticker": t,
                        "Importe Neto": float(est_anunc),
                        "Confirmado": True,
                    })

        for dt_p, val_orig in rec.items():
            dt_pay_est = dt_p + pd.Timedelta(days=int(offset_dias))
            while dt_pay_est <= hoy_ts:
                dt_pay_est = dt_pay_est + pd.DateOffset(years=1)
            if dt_pay_est <= fin_proy_ts:
                if any(abs((dt_pay_est - fy).days) <= 18 for fy in fechas_ya_en_prev):
                    continue
                est_neto = (acc_t * fdiv_u_net * (float(val_orig) / suma_rec_orig)) if (fdiv_u_net > 0 and suma_rec_orig > 0) else (acc_t * float(val_orig) * fx_t_hoy * nf_t)
                if est_neto > 0.01:
                    fechas_ya_en_prev.append(dt_pay_est)
                    previstos_rows.append({
                        "Fecha": dt_pay_est,
                        "Año": dt_pay_est.year,
                        "Mes": dt_pay_est.month,
                        "Dia": dt_pay_est.day,
                        "Ticker": t,
                        "Importe Neto": float(est_neto),
                        "Confirmado": False,
                    })

    previstos_df = pd.DataFrame(previstos_rows)
    if not previstos_df.empty:
        previstos_df = previstos_df.sort_values("Fecha").reset_index(drop=True)

    return {
        "ok": True,
        "omitidos": tickers_omitidos,
        "ultima_fecha": ultima_fecha_mercado,
        "divisa_base": divisa_base,
        "simbolo": "€" if divisa_base == "EUR" else "$",
        "valor_invertido": valor_activo_total,
        "valor_cartera": valor_activo_total + float(liquidez),
        "liquidez": float(liquidez),
        "coste_activo": coste_activo_total,
        "cambio_hoy_abs": cambio_hoy_abs,
        "cambio_hoy_pct": cambio_hoy_pct,
        "ganancias_latentes": ganancias_latentes,
        "pg_ventas": pg_ventas_total,
        "dividendos_totales": dividendos_totales,
        "dividendos_anio_actual": dividendos_anio_actual,
        "div_anual_bruto_proy": div_anual_bruto_proy,
        "div_anual_neto_proy": div_anual_neto_proy,
        "div_mensual_neto": div_mensual_neto,
        "yoc_bruto": yoc_cartera,
        "yoc_neto": yoc_neto_cartera,
        "yield_bruto": yield_actual_cartera,
        "yield_neto": yield_neto_cartera,
        "num_posiciones": len(posiciones_rows),
        "rent_inicio_con_div": rent_desde_inicio_con_div,
        "rent_inicio_sin_div": rent_desde_inicio_sin_div,
        "df_twr": df_twr,
        "posiciones_df": posiciones_df,
        "cerradas_df": cerradas_df,
        "divs_hist_df": divs_hist_df,
        "divs_detalle_df": divs_detalle_df,
        "previstos_df": previstos_df,
        "n_cobros_reales_broker": n_cobros_reales_usados,
        "ventas_df": pd.DataFrame(ventas_log),
        "eur_a_base_hoy": eur_a_base_hoy,
    }


@st.cache_data(ttl=1800, show_spinner=False)
def obtener_info_ficha_empresa(ticker: str) -> dict:
    """Obtiene metadatos de mercado de una empresa individual (PER, BPA, Cap, Beta, 52W, ex-div, sector, país)."""
    try:
        info = yf.Ticker(ticker).info or {}
    except Exception:
        info = {}
    es_uk = info.get("currency") == "GBp"
    div_100 = 100.0 if es_uk else 1.0

    def _safe_p(key):
        v = info.get(key)
        return (float(v) / div_100) if v is not None else None

    ex_div_ts = info.get("exDividendDate")
    ex_div_dt = None
    if ex_div_ts:
        try:
            ex_div_dt = pd.to_datetime(int(ex_div_ts), unit="s")
        except Exception:
            ex_div_dt = None

    return {
        "nombre": info.get("longName") or info.get("shortName") or ticker,
        "exchange": info.get("exchange") or info.get("fullExchangeName") or "",
        "sector": info.get("sector") or info.get("category") or "",
        "pais": info.get("country") or "",
        "divisa": "GBP" if es_uk else (info.get("currency") or "USD"),
        "per": info.get("trailingPE"),
        "bpa": _safe_p("trailingEps"),
        "market_cap": info.get("marketCap"),
        "beta": info.get("beta"),
        "low_52": _safe_p("fiftyTwoWeekLow"),
        "high_52": _safe_p("fiftyTwoWeekHigh"),
        "precio_orig": _safe_p("currentPrice") or _safe_p("regularMarketPrice"),
        "ex_div_dt": ex_div_dt,
        "dpa_orig": _safe_p("dividendRate") or _safe_p("trailingAnnualDividendRate") or 0.0,
        "quote_type": info.get("quoteType") or "EQUITY",
    }


def calcular_ficha_empresa(
    ticker: str,
    df_ops: pd.DataFrame,
    mercado: dict,
    retencion_pct: float = 19.0,
    divisa_base: str = "EUR",
    doble_retencion: bool = True,
    df_divs_broker: pd.DataFrame | None = None,
) -> dict:
    """Calcula serie diaria TWR de la posición individual, marcas de compra/venta, operaciones y cobros de dividendos."""
    ret_dest = retencion_pct / 100.0
    country_t = mercado.get("country", {}).get(ticker, "")
    ret_orig_t = retencion_origen_por_pais(ticker, country_t) if doble_retencion else 0.0
    net_factor = (1.0 - ret_orig_t) * (1.0 - ret_dest)
    ret_factor = 1.0 - net_factor

    df_t = df_ops[df_ops["Ticker"] == ticker].sort_values("Fecha").copy()
    s_hist = mercado["hist"].get(ticker, pd.Series(dtype=float))
    s_divs = mercado["divs"].get(ticker, pd.Series(dtype=float))
    curr_t = mercado["curr"].get(ticker, "USD")
    fx_hist = mercado["fx_hist"]
    fx_hoy = mercado["fx_hoy"]

    if df_t.empty or s_hist.empty:
        return {"ok": False}

    min_date = df_t["Fecha"].min().normalize()
    max_date = max(pd.Timestamp.today().normalize(), df_t["Fecha"].max().normalize(), s_hist.index.max())
    rango = pd.date_range(start=min_date, end=max_date, freq="D")

    p_orig_s = s_hist.reindex(rango).ffill().bfill().fillna(0.0)
    d_orig_s = s_divs.reindex(rango).fillna(0.0)

    # Conversión diaria a divisa_base
    if "USD" in fx_hist:
        eur_usd_s = fx_hist["USD"].reindex(rango).ffill().bfill().fillna(fx_hoy.get("USD", 1.0))
    else:
        eur_usd_s = pd.Series(fx_hoy.get("USD", 1.0), index=rango)

    eur_a_base = eur_usd_s if divisa_base == "USD" else pd.Series(1.0, index=rango)
    if curr_t == "EUR":
        en_eur = pd.Series(1.0, index=rango)
    elif curr_t in fx_hist:
        fx_c = fx_hist[curr_t].reindex(rango).ffill().bfill().fillna(fx_hoy.get(curr_t, 1.0))
        en_eur = 1.0 / fx_c.replace(0, np.nan).fillna(1.0)
    else:
        en_eur = pd.Series(1.0 / max(fx_hoy.get(curr_t, 1.0), 1e-6), index=rango)

    conv_s = en_eur * eur_a_base
    p_base_s = p_orig_s * conv_s
    d_base_s = d_orig_s * conv_s

    has_div_flag_f = "Divs_En_Hoja" in df_t.columns
    sh = 0.0
    sh_con_f = 0.0
    sh_sin_f = 0.0
    coste_b = 0.0
    coste_o = 0.0
    pg_ventas_b = 0.0
    curr_norm_f = "GBP" if curr_t == "GBp" else curr_t
    ops_por_dia = {}
    ops_tabla = []

    for _, row in df_t.iterrows():
        dt = row["Fecha"].normalize()
        op = row["Operacion"]
        a = float(row["Acciones"])
        p_o = float(row["Precio"])
        es_con_f = bool(row["Divs_En_Hoja"]) if has_div_flag_f else False
        p_ref = float(p_orig_s.at[dt]) if dt in p_orig_s.index else 0.0
        if curr_t == "GBp" and p_ref > 0 and p_o > p_ref * 20:
            p_o = p_o / 100.0
        p_b = p_o * float(conv_s.at[dt])
        ops_por_dia.setdefault(dt, []).append((op, a, p_b, p_o, es_con_f))
        ops_tabla.append({
            "Fecha": dt,
            "Tipo": op,
            "Acciones": a,
            "Precio": p_b,
            "Precio Orig": p_o,
            "Importe": a * p_b,
            "Importe Orig": a * p_o,
            "Divisa Orig": curr_norm_f,
        })

    n = len(rango)
    sh_arr = np.zeros(n, dtype=float)
    sh_sin_arr = np.zeros(n, dtype=float)
    coste_arr = np.zeros(n, dtype=float)
    pg_ventas_arr = np.zeros(n, dtype=float)
    buys_arr = np.zeros(n, dtype=float)
    sells_arr = np.zeros(n, dtype=float)
    intraday_arr = np.zeros(n, dtype=float)
    fechas_compra = []
    fechas_venta = []

    for i_d, dt in enumerate(rango):
        if dt in ops_por_dia:
            for op, a, p_b, p_o, es_con_f in ops_por_dia[dt]:
                p_close_b = float(p_base_s.iat[i_d])
                if op == "Compra":
                    sh += a
                    if es_con_f:
                        sh_con_f += a
                    else:
                        sh_sin_f += a
                    coste_b += a * p_b
                    coste_o += a * p_o
                    buys_arr[i_d] += a * p_b
                    intraday_arr[i_d] += a * (p_close_b - p_b)
                    fechas_compra.append(dt)
                elif op == "Venta" and sh > 0:
                    a_eff = min(a, sh)
                    pmp = coste_b / sh
                    pmp_o = coste_o / sh
                    pg_ventas_b += a_eff * (p_b - pmp)
                    sells_arr[i_d] += a_eff * p_b
                    p_prev_b = float(p_base_s.iat[i_d - 1]) if i_d > 0 else p_b
                    intraday_arr[i_d] += a_eff * (p_b - p_prev_b)
                    sh -= a_eff
                    if es_con_f:
                        q_v = min(a_eff, sh_con_f)
                        sh_con_f -= q_v
                        sh_sin_f = max(0.0, sh_sin_f - (a_eff - q_v))
                    else:
                        q_v = min(a_eff, sh_sin_f)
                        sh_sin_f -= q_v
                        sh_con_f = max(0.0, sh_con_f - (a_eff - q_v))
                    coste_b = max(0.0, coste_b - a_eff * pmp)
                    coste_o = max(0.0, coste_o - a_eff * pmp_o)
                    fechas_venta.append(dt)
        sh_arr[i_d] = sh
        sh_sin_arr[i_d] = sh_sin_f
        coste_arr[i_d] = coste_b
        pg_ventas_arr[i_d] = pg_ventas_b

    sh_s = pd.Series(sh_arr, index=rango)
    sh_prev = sh_s.shift(1).fillna(0.0)
    sh_sin_prev_f = pd.Series(sh_sin_arr, index=rango).shift(1).fillna(0.0)
    val_s = sh_s * p_base_s
    v_prev = val_s.shift(1).fillna(0.0).values
    delta_p = np.concatenate([[0.0], np.diff(p_base_s.values)])
    mkt_pnl = sh_prev.values * delta_p + intraday_arr
    base_cap = v_prev + buys_arr

    # Híbrido: usar cobros reales del bróker para esta empresa hasta la fecha cubierta por la hoja,
    # y cálculo automático (doble retención + fecha real de pago) para lo que falte
    hoy_ts = pd.Timestamp.today().normalize()
    p_info_t = mercado.get("pay_info", {}).get(ticker, {})
    offset_d = desfase_pago_dias(ticker, p_info_t)
    ex_anunc = p_info_t.get("ex_dt")
    pay_anunc = p_info_t.get("pay_dt")

    div_gross_s = pd.Series(0.0, index=rango)
    div_net_s = pd.Series(0.0, index=rango)
    div_ret_s = pd.Series(0.0, index=rango)

    min_fecha_broker_f = None
    max_fecha_broker_f = None
    usa_real_f = False
    if isinstance(df_divs_broker, pd.DataFrame) and not df_divs_broker.empty:
        dfb_all = df_divs_broker.copy()
        dfb_all["Fecha"] = pd.to_datetime(dfb_all["Fecha"], errors="coerce").dt.normalize()
        dfb_t = dfb_all[dfb_all["Ticker"] == ticker].dropna(subset=["Fecha"])
        if not dfb_t.empty:
            usa_real_f = True
            min_fecha_broker_f = dfb_t["Fecha"].min()
            max_fecha_broker_f = dfb_all["Fecha"].max()
            for _, r_db in dfb_t.iterrows():
                dt_b = r_db["Fecha"]
                if dt_b > hoy_ts:
                    continue
                imp_o = float(r_db["Importe"])
                div_b = str(r_db.get("Divisa", "")).strip().upper()
                if div_b == "GBX":
                    imp_o = imp_o / 100.0
                    div_b = "GBP"
                if not div_b:
                    div_b = "GBP" if curr_t == "GBp" else curr_t
                if div_b == "EUR":
                    s_c_b = eur_a_base
                elif div_b in fx_hist:
                    fx_c_b = fx_hist[div_b].reindex(rango).ffill().bfill().fillna(fx_hoy.get(div_b, 1.0))
                    s_c_b = (1.0 / fx_c_b.replace(0, np.nan).fillna(1.0)) * eur_a_base
                else:
                    s_c_b = pd.Series(1.0 / max(fx_hoy.get(div_b, 1.0), 1e-6), index=rango) * eur_a_base
                fx_b = float(s_c_b.at[dt_b]) if dt_b in s_c_b.index else (float(s_c_b.iloc[0]) if dt_b < s_c_b.index[0] else float(s_c_b.iloc[-1]))
                n_v = imp_o * fx_b
                g_v = n_v / max(net_factor, 0.1)
                dt_slot = dt_b if dt_b in div_net_s.index else (div_net_s.index[0] if dt_b < div_net_s.index[0] else div_net_s.index[-1])
                div_net_s.at[dt_slot] += n_v
                div_gross_s.at[dt_slot] += g_v
                div_ret_s.at[dt_slot] += max(0.0, g_v - n_v)

    real_div_net_f = div_net_s.copy()
    nf_doble_f = (1.0 - retencion_origen_por_pais(ticker, country_t)) * (1.0 - ret_dest)

    for ex_dt, div_u_o in d_orig_s[d_orig_s > 1e-8].items():
        sh_ex = float(sh_prev.at[ex_dt])
        if sh_ex <= 0.001:
            continue
        if ex_anunc is not None and pay_anunc is not None and abs((ex_dt - ex_anunc).days) <= 4:
            pay_dt = pay_anunc
        else:
            pay_dt = ex_dt + pd.Timedelta(days=int(offset_d))
        if pay_dt > hoy_ts:
            continue
        fx_p = float(conv_s.at[pay_dt]) if pay_dt in conv_s.index else float(conv_s.iloc[-1])
        en_rango_f = (
            usa_real_f
            and min_fecha_broker_f is not None
            and max_fecha_broker_f is not None
            and (min_fecha_broker_f - pd.Timedelta(days=15)) <= pay_dt <= max_fecha_broker_f
        )
        sh_auto_f = sh_ex
        if en_rango_f:
            if has_div_flag_f:
                sh_auto_f = float(sh_sin_prev_f.at[ex_dt])
            else:
                w_ini = max(rango[0], pay_dt - pd.Timedelta(days=30))
                w_fin = min(rango[-1], pay_dt + pd.Timedelta(days=30))
                real_net_win = float(real_div_net_f.loc[w_ini:w_fin].sum())
                expected_net_doble = sh_ex * float(div_u_o) * fx_p * max(nf_doble_f, 0.1)
                if real_net_win <= 0.01:
                    sh_auto_f = sh_ex
                elif expected_net_doble > 0.01 and real_net_win < expected_net_doble * 0.78:
                    sh_cub = sh_ex * (real_net_win / expected_net_doble)
                    sh_auto_f = max(0.0, sh_ex - sh_cub)
                else:
                    sh_auto_f = 0.0
        if sh_auto_f <= 0.001:
            continue
        dt_slot = pay_dt if pay_dt in div_gross_s.index else div_gross_s.index[-1]
        g_v = sh_auto_f * float(div_u_o) * fx_p
        div_gross_s.at[dt_slot] += g_v
        div_net_s.at[dt_slot] += g_v * net_factor
        div_ret_s.at[dt_slot] += g_v * ret_factor

    r_sin = np.zeros(n, dtype=float)
    r_con = np.zeros(n, dtype=float)
    for i_d in range(n):
        if base_cap[i_d] > 1e-3:
            r_sin[i_d] = float(np.clip(mkt_pnl[i_d] / base_cap[i_d], -0.6, 0.6))
            r_con[i_d] = float(np.clip((mkt_pnl[i_d] + float(div_net_s.iat[i_d])) / base_cap[i_d], -0.6, 0.6))

    df_serie = pd.DataFrame({
        "precio_base": p_base_s.values,
        "valor": val_s.values,
        "coste": coste_arr,
        "pg_ventas": pg_ventas_arr,
        "compras": buys_arr,
        "ventas": sells_arr,
        "div_net": div_net_s.values,
        "div_net_acum": div_net_s.cumsum().values,
        "r_sin_div": r_sin,
        "r_con_div": r_con,
    }, index=rango)

    # Tabla de cobros de dividendos de esta empresa
    mask_d = div_gross_s > 0
    cobros_df = pd.DataFrame({
        "Fecha": div_gross_s.index[mask_d],
        "Bruto": div_gross_s.values[mask_d],
        "Retenciones": div_ret_s.values[mask_d],
        "Neto": div_net_s.values[mask_d],
    }).sort_values("Fecha", ascending=False).reset_index(drop=True)

    return {
        "ok": True,
        "df_serie": df_serie,
        "ops_df": pd.DataFrame(ops_tabla).sort_values("Fecha", ascending=False).reset_index(drop=True),
        "cobros_df": cobros_df,
        "fechas_compra": sorted(set(fechas_compra)),
        "fechas_venta": sorted(set(fechas_venta)),
        "acciones": sh,
        "coste": coste_b,
        "coste_orig": coste_o,
        "pmc_orig": (coste_o / sh) if sh > 0 else 0.0,
        "divisa_orig": curr_norm_f,
        "precio_orig_actual": float(p_orig_s.iloc[-1]) if not p_orig_s.empty else 0.0,
        "pg_ventas": pg_ventas_b,
        "fx_hoy_a_base": float(conv_s.iloc[-1]),
    }
