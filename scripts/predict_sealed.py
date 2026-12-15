"""Produce the submission file from frozen artifacts and label-free SQL inputs only."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from module_1_ml.features.preprocess import add_order_features
from module_1_ml.models.catboost_model import CatBoostDeliveryModel
from module_2_backend.services.model_binding import sha256


def predict(artifact_dir=Path('artifacts'), features_path=Path('data/integration/sealed_features.parquet'),
            freeze_path=Path('artifacts/freeze.json'), output=Path('predictions.csv')):
    freeze = json.loads(freeze_path.read_text())
    for name, digest in freeze['artifact_sha256'].items():
        if sha256(artifact_dir / name) != digest:
            raise ValueError('Frozen artifact changed')
    inputs = pd.read_parquet(features_path)
    if {'actual_delivery_time_min', 'completion_timestamp', 'actual_min'} & set(inputs):
        raise ValueError('Submission inputs must be label-free')
    manifest = json.loads(Path('contracts/split_manifest.json').read_text())['splits']['test_sealed']
    ids = inputs.order_id.to_numpy(dtype='<i8')
    import hashlib
    if len(ids) != manifest['rows'] or hashlib.sha256(ids.tobytes()).hexdigest() != manifest['order_ids_sha256']:
        raise ValueError('Sealed input identity differs from committed manifest')
    model = CatBoostDeliveryModel.load(artifact_dir / 'catboost_model.cbm', artifact_dir / 'catboost_state.json')
    values = model.predict(add_order_features(inputs))
    if not np.isfinite(values).all() or (values <= 0).any():
        raise ValueError('Invalid submission predictions')
    pd.DataFrame({'order_id': ids, 'predicted_delivery_time_min': np.round(values, 3)}).to_csv(output, index=False)
    return {'rows': len(ids), 'sha256': sha256(output), 'sealed_labels_accessed': False,
            'model_version': freeze['model_version']}


if __name__ == '__main__':
    result = predict()
    Path('docs/integration/evidence/sealed_predictions.json').write_text(json.dumps(result, indent=2))
    print(json.dumps(result))
