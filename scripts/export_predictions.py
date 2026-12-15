"""Rebuild evaluation handover using committed frozen models, without training."""
import json
from pathlib import Path

import joblib
import pandas as pd

from module_1_ml.features.preprocess import add_order_features, ALL_MODEL_FEATURES
from module_1_ml.models.catboost_model import CatBoostDeliveryModel
from module_1_ml.models.train import _build_eval_csv
from module_2_backend.services.model_binding import sha256


def export():
    root = Path('artifacts')
    frozen = json.loads((root / 'freeze.json').read_text())
    for name, digest in frozen['artifact_sha256'].items():
        if sha256(root / name) != digest:
            raise ValueError('Frozen artifact changed')
    baseline = joblib.load(root / 'baseline.joblib')
    linear = joblib.load(root / 'linear_regression.joblib')
    model = CatBoostDeliveryModel.load(root / 'catboost_model.cbm', root / 'catboost_state.json')
    handover = Path('evaluation_handover')
    for split, sql_path, truth_path in [
        ('validation', 'training_features.parquet', 'val.parquet'),
        ('festival', 'festival_features.parquet', 'festival_shift.parquet')]:
        sql_features = pd.read_parquet(Path('data/integration') / sql_path)
        truth = pd.read_parquet(Path('data/processed') / truth_path)
        columns = ['order_id', 'actual_delivery_time_min']
        if 'actual_delivery_time_min' in sql_features:
            sql_features = sql_features.drop(columns=['actual_delivery_time_min'])
        frame = add_order_features(truth[columns].merge(sql_features, on='order_id', validate='one_to_one'))
        assert len(frame) == len(truth)
        frame[['order_id', *ALL_MODEL_FEATURES, 'actual_delivery_time_min']].to_parquet(handover / f'{split}_features.parquet', index=False)
        _build_eval_csv(frame, baseline.predict(frame), linear.predict(frame), model.predict(frame)).to_csv(handover / f'{split}_predictions.csv', index=False)
    for name in ['model_metadata.json', 'feature_definitions.json']:
        (handover / name).write_bytes((root / name).read_bytes())
    print('Exported actual frozen-model validation and festival handover; no sealed labels opened.')


if __name__ == '__main__':
    export()
