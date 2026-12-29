# CommerceIQ — Power BI Desktop Manual Build Guide

> **Prerequisites Status:** Power BI Desktop is **not currently installed** on this machine (detected `2026-12-28`). PostgreSQL `18.6` (`postgresql-x64-18`) is running on `127.0.0.1:5432`. Free RAM is tight (`2.54 GB` free of `15.63 GB`) — close heavy browsers before opening Power BI Desktop.

---

## Step 1 — Install Power BI Desktop (Official Sources)
1. Download from Microsoft: <https://learn.microsoft.com/power-bi/fundamentals/desktop-get-the-desktop> (or install **Power BI Desktop** from the Microsoft Store for auto-updates).
2. PostgreSQL connector reference: <https://learn.microsoft.com/power-query/connectors/postgresql> (Npgsql is bundled with current Power BI Desktop builds; if prompted, install the matching Npgsql driver).
3. Power BI Project (`.pbip`) overview: <https://learn.microsoft.com/power-bi/developer/projects/projects-overview>.

## Step 2 — Deploy BI-Specific Views to PostgreSQL *(Local PowerShell)*
1. Optional read-only role (requires your approval as admin): inspect [`database/powerbi/01_create_readonly_role.sql`](../database/powerbi/01_create_readonly_role.sql) and run manually in `psql`, setting its password via `\password commerceiq_bi_ro`.
2. Deploy the 6 lean BI views in schema `analytics` (read-only over `dw.*`, zero modifications to warehouse tables):
   ```powershell
   & "C:\Program Files\PostgreSQL\18\bin\psql.exe" -h 127.0.0.1 -p 5432 -U postgres -d commerceiq -v ON_ERROR_STOP=1 -f "database\powerbi\02_create_bi_views.sql"
   ```
   *(Enter your PostgreSQL password interactively when prompted.)*

## Step 3 — Create Project & Disable Auto Date/Time
1. Open **Power BI Desktop** → create a blank report.
2. **File → Options and settings → Options → Current File → Data Load** → uncheck **Auto date/time**.
3. Save as **Power BI Project (`CommerceIQ.pbip`)** inside `./powerbi\` (enables Git-friendly text definitions). *If your version restricts `.pbip`, save as `CommerceIQ.pbix`.*

## Step 4 — Import Theme & Configure Parameters
1. **View → Themes → Browse for themes** → select [`powerbi/commerceiq_theme.json`](commerceiq_theme.json).
2. **Home → Transform data → Manage Parameters**: create `pServer` (`127.0.0.1:5432`) and `pDatabase` (`commerceiq`).
3. Create blank query `CommerceIQ_DB` (`PostgreSQL.Database(pServer, pDatabase)`), disable **Enable load**, authenticate using **Database** credentials (`commerceiq_bi_ro` or `postgres`) strictly inside Power BI's credential dialog — **never** in M code.
4. Add all queries from [`powerbi/POWER_QUERY.md`](POWER_QUERY.md), verify **0 errors**, then click **Close & Apply**.

## Step 5 — Wire Semantic Model & Date Categories
1. **Model view:** Create the **18 active** and **2 inactive** single-direction `*:1` relationships listed in [`powerbi/SEMANTIC_MODEL.md`](SEMANTIC_MODEL.md). Verify **0 bidirectional** and **0 fact-to-fact** relationships.
2. Mark `DimDate` as Date Table (`date_key`). Set sort-by columns (`month_name`, `month_short`, `day_name`, `order_status`, `customer_segment_snapshot`, `cohort_year_month`).
3. Set geographic Data Categories on `DimOrderGeo` (`state_name`, `country_name`, `state_lat`, `state_lng`).

## Step 6 — Create `_Measures` & Paste DAX Library
1. **Home → Enter data** → table named `_Measures` → hide `Column1`.
2. Add every measure from [`powerbi/DAX_MEASURES.md`](DAX_MEASURES.md) into its display folder (`01 Executive` .. `05 Product & Seller`) with exact BRL / `%` / integer formatting.

## Step 7 — Build the 6 Pages & Capture Screenshots
1. Build Pages 1–6 following [`powerbi/PAGE_LAYOUT_SPECIFICATIONS.md`](PAGE_LAYOUT_SPECIFICATIONS.md).
2. Configure **Edit Interactions**, **Sync Slicers**, Page Navigation buttons, and **Reset Filters** bookmark.
3. Verify every check in [`powerbi/VALIDATION_CHECKLIST.md`](VALIDATION_CHECKLIST.md) against [`reports/phase_8/SQL_DAX_RECONCILIATION.csv`](../reports/phase_8/SQL_DAX_RECONCILIATION.csv).
4. Export/capture 6 clean `1280×720` PNG screenshots into `powerbi/screenshots/` (`page1_executive.png` .. `page6_seller_ops.png`).

## Step 8 — Licensing Note Before Publishing
Olist dataset is licensed under **CC BY-NC-SA 4.0** (non-commercial, attribution, share-alike). Do **not** publish to a public Power BI web link or commercial site without confirming attribution and license compliance.
