# CommerceIQ — Power BI Desktop TMDL Bulk Import Guide

Use this guide to import all **50 audited DAX measures** in one click via **TMDL View** — zero manual copy-paste per measure, and zero modification to your existing tables, columns, partitions, or 20 relationships.

---

## Prerequisites
- Your Power BI model has all **13 imported tables** (including `_Measures`), **18 active + 2 inactive** single-direction relationships, and `DimDate` marked as Date Table on `date_key`.
- Enable **TMDL View** if not visible: **File → Options and settings → Options → Preview features → TMDL view** → check → restart Power BI Desktop.

## Step 1 — Save a Backup First
- Press `Ctrl+S` (or **File → Save a copy**) before applying any TMDL script.

## Step 2 — Open TMDL View & Paste the Script
1. Click the **TMDL view** icon on the left rail in Power BI Desktop (below Model view).
2. Open [`powerbi/CommerceIQ_Measures.tmdl`](CommerceIQ_Measures.tmdl) in Notepad / VS Code.
3. Select all (`Ctrl+A`), copy (`Ctrl+C`), and paste into a new TMDL script tab inside Power BI Desktop.
   - Confirm the top lines read:
     ```tmdl
     createOrReplace

     	ref table _Measures
     ```
   - Confirm **no red squiggly errors** appear in the TMDL editor. *(Indentation uses consistent tabs `\t` — preserve tabs if your editor converts them to spaces.)*

## Step 3 — Apply to Semantic Model
1. Click **Apply** on the TMDL View ribbon.
2. Expected confirmation: **50 measures created** under `_Measures` in 5 display folders:
   - `01 Executive` (`15` measures)
   - `02 Growth` (`7` measures)
   - `03 Customer` (`7` measures)
   - `04 Operations` (`12` measures)
   - `05 Product & Seller` (`9` measures)
3. Optional cleanup: hide `_Measures[Column1]` in the Data pane so `_Measures` displays the clean calculator icon at the top of the Data pane.

## Step 4 — Run Live DAX Validation Queries
1. Click the **DAX query view** icon on the left rail.
2. Paste blocks from [`powerbi/DAX_VALIDATION_QUERIES.dax`](DAX_VALIDATION_QUERIES.dax) and click **Run** (each `EVALUATE` block can be run individually with **Run** above the block).
3. Compare every live result against the expected benchmark inside the column header and [`reports/phase_8/SQL_DAX_RECONCILIATION.csv`](../reports/phase_8/SQL_DAX_RECONCILIATION.csv).
4. Verify **Query 9 (Status Cross-Filter Immunity):** even when `order_status = "delivered"` is filtered, `Order Completion Rate` MUST remain **`0.9702`**, NOT `1.0000`.
5. Save the `.pbip` / `.pbix` file (`Ctrl+S`).

## Troubleshooting
| Error | Likely Cause & Fix |
|---|---|
| `Table '_Measures' not found` | Verify your blank measure table is named exactly `_Measures` (no trailing space). |
| `Indentation error` | Your editor converted tabs `\t` to spaces. Open `CommerceIQ_Measures.tmdl` directly in VS Code / Notepad so tabs stay intact. |
| `Cannot find column ...` | Confirm column names match [`powerbi/POWER_QUERY.md`](POWER_QUERY.md) (e.g., `DimDate[date_key]`, `DimOrderGeo[order_state]`, `DimCustomer[segment_sort_order_snapshot]`). |
| `Rolling 3M GMV` returns blank on `2017-01` | Expected! Only the `19` complete months (`2017-02`–`2018-08`) return values. |
