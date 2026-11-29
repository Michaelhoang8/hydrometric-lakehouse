import sys
from pathlib import Path
from lakehouse import engine
from lakehouse.source import verify


if sys.argv[1] == "probe":
    spark = engine.session(Path("runtime/probe-warehouse"))
    try:
        engine.initialize(spark)
        _, rows = verify()
        rows = rows[:2]
        print("PROBE", spark.version, sys.version, engine.head(spark))
        print(engine.ingest(spark, rows, "probe"))
        print(engine.ingest(spark, rows, "probe"))
        print(engine.planned_files(spark, rows[0]["STATION_NUMBER"], "2020-01-01", "2021-01-01"))
        spark.table(engine.TABLE).show(2)
    finally:
        spark.stop()
else:
    from lakehouse.build import execute

    execute(small=sys.argv[1] == "verify")
