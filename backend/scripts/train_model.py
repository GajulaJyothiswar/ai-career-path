"""Train the career recommendation model and record a dataset version."""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.ml.train import METRICS_PATH, MODEL_PATH, train_and_evaluate  # noqa: E402
from app.models import DatasetVersion  # noqa: E402


def main() -> None:
    report = train_and_evaluate()

    app = create_app()
    with app.app_context():
        version = f"v{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
        record = DatasetVersion(
            version=version,
            description=report["dataset"]["description"],
            sample_count=report["dataset"]["rows"],
            metrics=report,
            model_path=str(MODEL_PATH.relative_to(BACKEND_DIR)),
            is_active=False,
        )
        db.session.add(record)
        db.session.flush()
        # Only one dataset version is active at a time.
        db.session.query(DatasetVersion).filter(DatasetVersion.id != record.id).update(
            {DatasetVersion.is_active: False}, synchronize_session=False
        )
        record.is_active = True
        db.session.commit()

    print(f"Selected model: {report['selected_model']}")
    print(f"Holdout accuracy: {report['base_holdout']['accuracy']}")
    print(f"Calibrated holdout Brier score: {report['calibrated_holdout']['brier_score']}")
    print(f"Model: {MODEL_PATH}")
    print(f"Metrics: {METRICS_PATH}")
    print("Dataset description:")
    print(json.dumps(report["dataset"], indent=2))


if __name__ == "__main__":
    main()
