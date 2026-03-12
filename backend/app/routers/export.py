"""Power BI / CSV Export — bundles cleaned CSVs + README into a ZIP."""
import io, zipfile, textwrap
from pathlib import Path
from typing import Optional

import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse, JSONResponse

router = APIRouter(prefix="/api/export", tags=["export"])

PROJECT_ROOT = Path(__file__).resolve().parents[3]

SEARCH_DIRS = [
    PROJECT_ROOT / "output",
    PROJECT_ROOT / "tests" / "data",
]


def _find_files(pattern: str) -> list[Path]:
    found = []
    for d in SEARCH_DIRS:
        found.extend(d.glob(pattern))
    return sorted(found)


@router.get("/files")
def list_export_files():
    annotated = [
        {"filename": p.name, "path": str(p), "size_kb": round(p.stat().st_size / 1024, 1)}
        for p in _find_files("*annotated*.csv")
    ]
    outcomes = [
        {"filename": p.name, "path": str(p), "size_kb": round(p.stat().st_size / 1024, 1)}
        for p in _find_files("*outcome*.csv")
    ]
    hr = [
        {"filename": p.name, "path": str(p), "size_kb": round(p.stat().st_size / 1024, 1)}
        for p in _find_files("*hr_employee*.csv")
    ]
    return {"annotated": annotated, "outcomes": outcomes, "hr": hr}


README_TEMPLATE = textwrap.dedent("""
    HR Recognition Intelligence Platform — Power BI Export Package
    ===============================================================

    FILES INCLUDED
    --------------
    {files_listed}

    HOW TO LOAD IN POWER BI
    -----------------------
    1. Open Power BI Desktop (download free at powerbi.microsoft.com).
    2. Home → Get Data → Text/CSV → select each CSV in this folder.
    3. In Power Query Editor:
       - awards_annotated.csv: set award_date as Date type.
       - hr_employees.csv: set hire_date as Date type; age, tenure_years as Decimal.
       - outcomes.csv: set all numeric columns as Decimal.
    4. Close & Apply.

    RECOMMENDED RELATIONSHIPS
    -------------------------
    awards_annotated[rec_id]  ↔  hr_employees[emp_id]   (Many-to-One)
    awards_annotated[rec_name] ↔ outcomes[employee_name] (Many-to-One, if applicable)

    SUGGESTED MEASURES (paste into DAX editor)
    -------------------------------------------
    Total Awards    = COUNTROWS(awards_annotated)
    Avg Specificity = AVERAGE(awards_annotated[specificity_score])
    Recognition Gap (days) =
        VAR lastAward = CALCULATE(MAX(awards_annotated[award_date]),
                                  ALLEXCEPT(awards_annotated, awards_annotated[rec_id]))
        RETURN DATEDIFF(lastAward, TODAY(), DAY)

    SUGGESTED VISUALS
    -----------------
    • Bar chart: awards by category_name (column chart)
    • Line chart: award_date (month) vs Total Awards
    • Matrix: department_name × category_name (count)
    • Treemap: subcategory_name by count
    • Card KPIs: Total Awards, Unique Recipients, Unique Nominators
    • Slicer: award_date range, business_unit_name, department_name
    • Donut chart: gender distribution (join with hr_employees)

    NOTES
    -----
    • Data is synthetic / demo — safe for sharing.
    • For live refresh: replace CSVs with a direct database connection (SQL Server, Snowflake, etc.)
    • All dates use ISO 8601 format (YYYY-MM-DD).
""").strip()


@router.get("/powerbi")
def powerbi_export(
    annotated_file: Optional[str] = Query(None),
    outcomes_file:  Optional[str] = Query(None),
    hr_file:        Optional[str] = Query(None),
):
    """Return a ZIP with cleaned CSVs + README for Power BI."""
    buf = io.BytesIO()
    included_files: list[str] = []

    # Helper: clean and add a CSV to the zip
    def add_csv(path_str: Optional[str], zip_name: str):
        if not path_str:
            return
        p = Path(path_str)
        if not p.exists():
            raise HTTPException(404, f"File not found: {p.name}")
        df = pd.read_csv(p)
        included_files.append(zip_name)
        return zip_name, df.to_csv(index=False).encode()

    tasks = [
        add_csv(annotated_file, "awards_annotated.csv"),
        add_csv(outcomes_file,  "outcomes.csv"),
        add_csv(hr_file,        "hr_employees.csv"),
    ]

    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for task in tasks:
            if task:
                zf.writestr(task[0], task[1])
        # README
        files_listed = "\n".join(f"  - {f}" for f in included_files) if included_files else "  (none selected)"
        zf.writestr("README.txt", README_TEMPLATE.format(files_listed=files_listed))

    if not included_files:
        raise HTTPException(400, "Select at least one file to export.")

    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=hr_recognition_powerbi.zip"},
    )
