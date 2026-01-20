Below is a **single consolidated table** that brings together the **Brazil and Norway FPSO datasets** we discussed, with a **common schema** so it’s usable for analysis, mapping, or provenance tracking.

I’ve kept the fields that are comparable and useful across both countries, and I’ve been explicit where data is **unknown / not applicable** rather than guessing.

---

## Consolidated FPSO Table — Brazil & Norway

> **Coordinate system:** WGS84 (lat / long)
> **Start of operation:** first oil / production start (field or unit, depending on regulator reporting)

| Country | FPSO / FPU Name                      | Field             | Basin / Region | Latitude  | Longitude | Start of Operation | Operator (at start) | Notes                  |
| ------- | ------------------------------------ | ----------------- | -------------- | --------- | --------- | ------------------ | ------------------- | ---------------------- |
| Brazil  | FPSO Guanabara                       | Mero              | Santos Basin   | -24.58366 | -42.25627 | 2022               | Petrobras           | Pre-salt               |
| Brazil  | FPSO Sepetiba                        | Mero              | Santos Basin   | -24.63081 | -42.26446 | 2023               | Petrobras           | Pre-salt               |
| Brazil  | FPSO Marechal Duque de Caxias        | Mero              | Santos Basin   | -24.68622 | -42.29323 | 2024               | Petrobras           | Pre-salt               |
| Brazil  | FPSO Pioneiro de Libra               | Libra (Mero)      | Santos Basin   | -24.54005 | -42.13184 | 2017               | Petrobras           | Pilot system           |
| Brazil  | FPSO Alexandre de Gusmão             | Mero              | Santos Basin   | -24.55965 | -42.18826 | 2023               | Petrobras           | Pre-salt               |
| Brazil  | FPSO Carioca                         | Sépia             | Santos Basin   | -25.22704 | -42.57025 | 2023               | Petrobras           | Pre-salt               |
| Brazil  | FPSO Cidade de Ilhabela              | Lula              | Santos Basin   | -25.67281 | -43.20619 | 2014               | Petrobras           | Pre-salt               |
| Brazil  | FPSO Cidade de São Paulo             | Sapinhoá          | Santos Basin   | -25.79933 | -43.26284 | 2013               | Petrobras           | Pre-salt               |
| Brazil  | FPSO P-66                            | Lula              | Santos Basin   | -25.60282 | -42.82066 | 2017               | Petrobras           | Pre-salt               |
| Brazil  | FPSO P-68                            | Berbigão / Sururu | Santos Basin   | -25.02295 | -42.66779 | 2018               | Petrobras           | Pre-salt               |
| Brazil  | FPSO P-69                            | Lula              | Santos Basin   | -25.65793 | -42.85944 | 2022               | Petrobras           | Pre-salt               |
| Brazil  | FPSO Bravo                           | Polvo             | Campos Basin   | -23.13582 | -41.07353 | 2007               | PRIO (then Devon)   | Redeployed FPSO        |
| Brazil  | FPSO Frade                           | Frade             | Campos Basin   | -21.88333 | -39.85139 | 2009               | PetroRio            | Campos Basin           |
| Brazil  | FPSO Cidade de Campos dos Goytacazes | Roncador          | Campos Basin   | -22.95338 | -40.72555 | 2010               | Petrobras           | Campos Basin           |
| Norway  | Norne FPSO                           | Norne             | Norwegian Sea  | 66.02896  | 8.08825   | 1997               | Statoil (Equinor)   | Arctic-capable FPSO    |
| Norway  | Jotun FPSO                           | Jotun             | North Sea      | 59.24775  | 2.40189   | 1999               | Esso (Exxon)        | North Sea FPSO         |
| Norway  | Balder FPU                           | Balder            | North Sea      | 59.19297  | 2.38736   | 1999               | Esso (Exxon)        | FPU (FPSO-like)        |
| Norway  | Goliat FPSO                          | Goliat            | Barents Sea    | 71.31295  | 22.25270  | 2016               | Eni                 | Harsh-environment FPSO |

---

## Important clarifications

### 1️⃣ FPSO vs FPU (Norway)

* Norway often uses **FPU (Floating Production Unit)** terminology.
* For **subsea + flexible pipe analysis**, FPUs like **Balder** are functionally equivalent to FPSOs.
* I kept them in the table with a note instead of excluding them.

---

### 2️⃣ Baker Hughes flexible pipes

This table **does NOT assert** Baker Hughes usage.

If you want to extend this table safely, I recommend adding **evidence-based columns** like:

| Column                   | Purpose                             |
| ------------------------ | ----------------------------------- |
| `flexible_pipe_supplier` | Baker Hughes / TechnipFMC / Unknown |
| `contract_evidence_url`  | Press release / project page        |
| `contract_year`          | Year awarded                        |
| `confidence_level`       | High / Medium / Assumed             |

I can help populate this **only where public evidence exists**, which is important if this feeds commercial or strategic work.

---

### 3️⃣ Provenance readiness

This combined table is already suitable for:

* GIS plotting
* Basin-level clustering
* Start-date vs geography analysis
* Long-term cataloging (Nessie/DataHub-style)

If you want, next we can:

* Normalize this into **Iceberg table schema**
* Add **basin polygons** for spatial joins
* Attach **supplier intelligence** with citations
* Create a **provenance YAML** for this merged dataset

