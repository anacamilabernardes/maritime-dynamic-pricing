from pyspark.sql import SparkSession
from model import DATA

spark = SparkSession.builder.master("local[2]").appName("DemandAudit").getOrCreate()
hist = spark.read.csv(str(DATA / "history.csv"), header=True, inferSchema=True)
hist.createOrReplaceTempView("history")
assert hist.count() == 8772
assert hist.filter("cancelled > requests OR cancelled < 0 OR requests < 0").count() == 0
assert hist.select("departure", "od", "lead").distinct().count() == hist.count()
agg = spark.sql("""SELECT origin, destination, SUM(requests) AS requests,
 SUM(cancelled) AS cancelled FROM history GROUP BY origin, destination
 ORDER BY origin, destination""")
agg.toPandas().to_csv(DATA / "lane_summary.csv", index=False)
spark.stop()
