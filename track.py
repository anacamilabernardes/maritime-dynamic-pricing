import mlflow, json
from model import DATA
import os

os.environ["MLFLOW_ALLOW_FILE_STORE"] = "true"
mlflow.set_tracking_uri((DATA.parent / "mlruns").as_uri())
mlflow.set_experiment("Cabotage D-20")
with mlflow.start_run():
    mlflow.log_params({"seed": 42, "decision_days": 20, "train_before": "2025-06-11"})
    for f in ["research.json", "metrics.json"]:
        mlflow.log_metrics(json.loads((DATA / f).read_text()))
    for f in ["plan.csv", "scenarios.csv"]:
        mlflow.log_artifact(str(DATA / f))
    print(mlflow.active_run().info.run_id)
