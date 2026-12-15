"""Generate, seal, load and export actual project data without fitting or scoring sealed labels.

Run from the repository root: python -m scripts.prepare_integration
Configure a dedicated, empty PostgreSQL database using .env first.
"""
import json
from pathlib import Path

import pandas as pd

from module_1_ml.data.generate_data import generate_orders
from module_1_ml.data.generate_festival_data import generate_festival_orders
from module_1_ml.data.split_data import chronological_split, build_split_manifest
from module_1_ml.data.validate_data import assert_valid_orders
from module_2_backend.database.connection import initialize, connect, SQL_DIR
from module_2_backend.database.load_data import load_data
from module_2_backend.database.maintenance import vacuum_orders
from module_2_backend.services.feature_service import export_training_features, export_prediction_features
from module_2_backend.services.model_binding import sha256


def prepare():
    out = Path('data/integration')
    out.mkdir(parents=True, exist_ok=True)
    processed = Path('data/processed')
    processed.mkdir(parents=True, exist_ok=True)
    raw = generate_orders(n_orders=500000, seed=42)
    assert_valid_orders(raw)
    train, val, test = chronological_split(raw)
    manifest = build_split_manifest(train, val, test, 42)
    published = json.loads(Path('contracts/split_manifest.json').read_text())
    if manifest != published:
        raise ValueError('Regenerated split differs from committed pre-fit manifest')
    train.to_parquet(processed / 'train.parquet', index=False)
    val.to_parquet(processed / 'val.parquet', index=False)
    inputs = test.drop(columns=['actual_delivery_time_min', 'completion_timestamp'])
    inputs.to_parquet(processed / 'test_inputs.parquet', index=False)
    # Store sealed labels separately; never reopen or evaluate them in this workflow.
    sealed = processed / 'test_labels_sealed.parquet'
    if not sealed.exists():
        test[['order_id', 'actual_delivery_time_min', 'completion_timestamp']].to_parquet(sealed, index=False)
    del test
    raw.loc[raw.order_id.isin(inputs.order_id), ['actual_delivery_time_min', 'completion_timestamp']] = None
    raw.to_csv(out / 'orders.csv', index=False)
    membership = pd.DataFrame({'order_id': raw.order_id, 'split':
        ['train'] * len(train) + ['validation'] * len(val) + ['sealed_test'] * len(inputs)})
    membership.to_csv(out / 'membership.csv', index=False)
    initialize()
    load = load_data(out / 'orders.csv', out / 'membership.csv')
    with connect() as conn:
        conn.execute((SQL_DIR / 'indexes.sql').read_text())
    vacuum_orders()
    export_training_features().to_parquet(out / 'training_features.parquet', index=False)
    export_prediction_features().to_parquet(out / 'sealed_features.parquet', index=False)
    # Festival outcomes remain outside the serving database. Its known prep inputs
    # can contribute to later zone windows, while rider features use dev outcomes only.
    festival = generate_festival_orders()
    assert_valid_orders(festival)
    festival.to_parquet(processed / 'festival_shift.parquet', index=False)
    festival_inputs = festival.copy()
    festival_inputs[['actual_delivery_time_min', 'completion_timestamp']] = None
    festival_inputs.to_csv(out / 'festival.csv', index=False)
    pd.DataFrame({'order_id': festival.order_id, 'split': 'sealed_test'}).to_csv(out / 'festival_membership.csv', index=False)
    load_data(out / 'festival.csv', out / 'festival_membership.csv')
    vacuum_orders()
    export_prediction_features(festival.order_id.tolist()).to_parquet(out / 'festival_features.parquet', index=False)
    report = {'dataset': 'unchanged seeded Member 1 generator', 'history_rows': len(raw),
              'split': manifest, 'festival_rows': len(festival), 'ingestion': load,
              'sealed_labels_evaluated': False, 'files': {
                  name: sha256(out / name) for name in ['training_features.parquet', 'sealed_features.parquet', 'festival_features.parquet']}}
    Path('docs/integration/evidence/data_preparation.json').write_text(json.dumps(report, indent=2))
    print(json.dumps({'history_rows': len(raw), 'festival_rows': len(festival), 'sealed_labels_evaluated': False}))


if __name__ == '__main__':
    prepare()
