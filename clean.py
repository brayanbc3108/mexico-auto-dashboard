"""Load and clean the INEGI RAIAVL tables used by the dashboard.

Inputs (downloaded from inegi.org.mx/datosprimarios/iavl, October 2026 release):
  data/raw/venta/                                  Ventas al publico, 2005-2026
  conjunto_de_datos_raiavl_mensual_hibrido_csv/    Hibridos y electricos, 2016-2026
Outputs in data/clean/: sales.parquet, ev.parquet, coverage.parquet

Run: .venv/bin/python clean.py
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).parent
SALES_DIR = ROOT / "data/raw/venta"
EV_DIR = ROOT / "conjunto_de_datos_raiavl_mensual_hibrido_csv"
OUT = ROOT / "data/clean"

# Brands that changed name or were split between reports are merged into one label
BRAND_FIX = {"JETOUR": "Jetour", "Jetour Soueast": "Jetour", "MG ROVER": "MG Rover"}

# Corporate group, so Stellantis and the other groups can be compared across years
GROUP = {
    "Chrysler": "Stellantis", "Fiat": "Stellantis", "Peugeot": "Stellantis",
    "Alfa Romeo": "Stellantis", "Chirey": "Chery", "Omoda": "Chery", "Jetour": "Chery",
    "Geely": "Geely", "Lynk&Co": "Geely", "Zeekr": "Geely", "Volvo": "Geely",
    "BMW": "BMW Group", "Mini": "BMW Group", "Toyota": "Toyota", "Lexus": "Toyota",
    "Nissan": "Nissan", "Infiniti": "Nissan", "Honda": "Honda", "Acura": "Honda",
    "Volkswagen": "VW Group", "Audi": "VW Group", "SEAT": "VW Group",
    "Porsche": "VW Group", "Bentley": "VW Group", "KIA": "Hyundai-Kia",
    "Hyundai": "Hyundai-Kia", "Ford Motor": "Ford", "Lincoln": "Ford",
}

# Where the brand is headquartered, which is what a market-entry team cares about
BRAND_ORIGIN = {
    "China": ["Changan", "Chirey", "Foton", "GAC", "Geely", "Great Wall Motor", "JAC",
              "Jetour", "Leapmotor", "Lynk&Co", "MG Motor", "MOTORNATION", "Omoda", "Zeekr"],
    "Japan": ["Acura", "Honda", "Infiniti", "Isuzu", "Lexus", "Mazda", "Mitsubishi",
              "Nissan", "Subaru", "Suzuki", "Toyota"],
    "United States": ["Chrysler", "Ford Motor", "General Motors", "Lincoln"],
    "Korea": ["Hyundai", "KIA"],
    "Europe": ["Alfa Romeo", "Audi", "BMW", "Bentley", "Fiat", "Jaguar", "Land Rover",
               "MG Rover", "Mercedes Benz", "Mini", "Peugeot", "Porsche", "Renault",
               "SEAT", "Smart", "Volkswagen", "Volvo"],
    "Other": ["Auteco"],
}
ORIGIN_OF = {b: o for o, brands in BRAND_ORIGIN.items() for b in brands}

SEGMENT_EN = {"SUV's": "SUV", "De Lujo": "Luxury", "Pick Ups": "Pickup",
              "Compactos": "Compact", "Subcompactos": "Subcompact",
              "Deportivos": "Sports", "Minivans": "Minivan"}
STATE_EN = {"Ciudad de México": "Mexico City", "México": "State of Mexico",
            "Veracruz de Ignacio de la Llave": "Veracruz",
            "Coahuila de Zaragoza": "Coahuila", "Michoacán de Ocampo": "Michoacán"}


def read_years(folder: Path, **kw) -> pd.DataFrame:
    files = sorted((folder / "conjunto_de_datos").glob("*.csv"))
    return pd.concat([pd.read_csv(f, dtype={"ID_MES": str}, **kw) for f in files],
                     ignore_index=True)


def month(df: pd.DataFrame) -> pd.Series:
    return pd.to_datetime(df["ANIO"].astype(str) + "-" + df["ID_MES"] + "-01")


def clean_sales() -> pd.DataFrame:
    df = read_years(SALES_DIR)
    countries = pd.read_csv(SALES_DIR / "catalogos/tc_pais_origen.csv")
    df = df.merge(countries, on="ID_PAIS_ORIGEN", how="left", validate="many_to_one")

    df["brand"] = df["MARCA"].str.strip().replace(BRAND_FIX)
    unmapped = set(df["brand"]) - set(ORIGIN_OF)
    assert not unmapped, f"Add these brands to BRAND_ORIGIN: {unmapped}"

    out = pd.DataFrame({
        "date": month(df),
        "brand": df["brand"],
        "group": df["brand"].map(GROUP).fillna(df["brand"]),
        "brand_origin": df["brand"].map(ORIGIN_OF),
        "model": df["MODELO"].str.strip().str.rstrip("-").str.strip(),
        "type": df["TIPO"].replace({"Automóviles": "Car", "Camiones ligeros": "Light truck"}),
        "segment": df["SEGMENTO"].map(SEGMENT_EN).fillna("Not specified"),
        "built_in": df["DESC_PAIS_ORIGEN"].replace(
            {"México": "Mexico", "Estados Unidos": "United States", "Japón": "Japan",
             "Brasil": "Brazil", "Alemania": "Germany", "España": "Spain",
             "Corea del Sur": "South Korea", "Tailandia": "Thailand",
             "Canadá": "Canada", "Reino Unido": "United Kingdom", "Francia": "France"}),
        "units": df["UNI_VEH"].astype(int),
        "status": df["ESTATUS"].str.replace("Cifras ", ""),
    })
    return out.groupby([c for c in out.columns if c != "units"], as_index=False)["units"].sum()


def clean_ev() -> pd.DataFrame:
    df = read_years(EV_DIR, dtype_backend="numpy_nullable").astype({"ID_ENTIDAD": str})
    df["ID_ENTIDAD"] = df["ID_ENTIDAD"].str.zfill(2)
    states = pd.read_csv(EV_DIR / "catalogos/tc_entidad_federativa.csv", dtype=str)
    df = df.merge(states, on="ID_ENTIDAD", how="left", validate="many_to_one")
    df["state"] = df["DESC_ENTIDAD"].replace(STATE_EN).fillna("Not specified")
    df["date"] = month(df)
    df["status"] = df["ESTATUS"].str.replace("Cifras ", "")
    long = df.melt(id_vars=["date", "state", "status"],
                   value_vars=["VEH_ELECTR", "VEH_HIBRIDAS_PLUGIN", "VEH_HIBRIDAS"],
                   var_name="tech", value_name="units")
    long["tech"] = long["tech"].map({"VEH_ELECTR": "BEV (battery electric)",
                                     "VEH_HIBRIDAS_PLUGIN": "PHEV (plug-in hybrid)",
                                     "VEH_HIBRIDAS": "HEV (hybrid)"})
    long["units"] = long["units"].astype(int)
    return long


def coverage(sales: pd.DataFrame) -> pd.DataFrame:
    """First and last month each brand appears in the registry, to flag panel changes."""
    last = sales["date"].max()
    cov = (sales[sales["units"] > 0].groupby(["brand", "brand_origin"])["date"]
           .agg(first_month="min", last_month="max", months="nunique").reset_index())
    cov["still_reporting"] = cov["last_month"] == last
    return cov.sort_values("first_month")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    sales, ev = clean_sales(), clean_ev()
    cov = coverage(sales)

    # Self-checks: totals survive the reshaping and no month is missing
    raw_total = read_years(SALES_DIR)["UNI_VEH"].sum()
    assert sales["units"].sum() == raw_total, "sales units lost in cleaning"
    months = pd.date_range(sales["date"].min(), sales["date"].max(), freq="MS")
    assert sales["date"].nunique() == len(months), "gap in monthly sales"
    assert ev["date"].nunique() == len(pd.date_range(ev["date"].min(), ev["date"].max(), freq="MS"))
    assert ev["state"].nunique() == 33, "expected 32 states + not specified"

    sales.to_parquet(OUT / "sales.parquet", index=False)
    ev.to_parquet(OUT / "ev.parquet", index=False)
    cov.to_parquet(OUT / "coverage.parquet", index=False)
    print(f"sales {len(sales):,} rows {sales.date.min():%Y-%m} to {sales.date.max():%Y-%m}")
    print(f"ev {len(ev):,} rows {ev.date.min():%Y-%m} to {ev.date.max():%Y-%m}")
    print(cov.to_string(index=False))
