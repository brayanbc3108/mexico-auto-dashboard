# Who Is Really Driving Mexico's Electric Shift?

Streamlit dashboard on INEGI's Registro Administrativo de la Industria Automotriz de Vehículos Ligeros (RAIAVL), October 2026 release.

## Run it

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python clean.py      # raw INEGI CSVs -> data/clean/*.parquet
.venv/bin/streamlit run app.py
```

## Data

- `data/raw/venta/`: Ventas al público, 2005 to 2026 (inegi.org.mx/datosprimarios/iavl).
- `conjunto_de_datos_raiavl_mensual_hibrido_csv/`: Híbridos y eléctricos, 2016 to 2026.

`clean.py` builds monthly dates, merges renamed brands (JETOUR and Jetour Soueast), adds corporate group (Stellantis, Chery, Geely...) and brand headquarters, translates segments and states, keeps the revised/definitive status, and records when each brand enters or leaves the registry. It checks that no units are lost and no month is missing.
