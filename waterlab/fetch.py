"""Cut the lab results out of two public files and save the columns the checks need.

    pip install pyreadr
    python -m waterlab.fetch /folder/with/rda/files

The files ship with EPATADA, a package by the U.S. Environmental Protection Agency (CC0). They hold
records that states, tribes and agencies sent to the Water Quality Portal. Values are kept as text,
exactly as reported.
"""

import csv
import gzip
import io
import sys
from pathlib import Path

FILES = ("Data_R5_TADAPackageDemo", "Data_TribalNations")
COLUMNS = {
    "OrganizationIdentifier": "org", "ActivityIdentifier": "sample", "ActivityTypeCode": "kind", "MonitoringLocationIdentifier": "place",
    "ActivityStartDate": "taken", "ActivityDepthHeightMeasure.MeasureValue": "depth", "CharacteristicName": "substance",
    "ResultSampleFractionText": "fraction", "MethodSpeciationName": "form", "ResultMeasureValue": "value", "ResultMeasure.MeasureUnitCode": "unit",
    "ResultDetectionConditionText": "condition", "MeasureQualifierCode": "qualifier", "DetectionQuantitationLimitTypeName": "limit_kind",
    "DetectionQuantitationLimitMeasure.MeasureValue": "limit_value", "DetectionQuantitationLimitMeasure.MeasureUnitCode": "limit_unit",
    "ResultAnalyticalMethod.MethodIdentifier": "method", "LaboratoryName": "lab", "AnalysisStartDate": "tested",
}  # fmt: skip
UNITS = ("mg/l", "ug/l", "ng/l", "pg/l", "ntu", "ntru")


def main(folder: Path) -> None:
    import pyreadr

    rows = []
    for name in FILES:
        d = next(iter(pyreadr.read_r(str(folder / f"{name}.rda")).values())).astype(object)
        d = d[d.ActivityTypeCode.astype(str).str.startswith(("Sample", "Quality Control Sample")) & d.ActivityMediaName.eq("Water")]
        d = d[list(COLUMNS)].rename(columns=COLUMNS)
        d = d.where(d.notna(), "").astype(str)
        unit = d.unit.where(d.unit.ne(""), d.limit_unit).str.lower().str.split(" ").str[0]
        rows += d[unit.isin(UNITS)].values.tolist()
    rows.sort()
    text = io.StringIO()
    out = csv.writer(text, lineterminator="\n")
    out.writerow(COLUMNS.values())
    out.writerows(rows)
    path = Path(__file__).parent / "source/results.csv.gz"
    with path.open("wb") as f, gzip.GzipFile("", "wb", 9, f, 0) as z:
        z.write(text.getvalue().encode())
    print(len(rows), "results", path.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
