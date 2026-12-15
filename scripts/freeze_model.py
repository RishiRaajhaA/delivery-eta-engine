"""Record exact trained artifacts and the evaluation configuration before scoring."""
import json
import subprocess
from pathlib import Path

from module_2_backend.services.model_binding import sha256
from module_2_backend.services.feature_service import INPUT_COLUMNS, HISTORY_COLUMNS


def freeze():
    root = Path('artifacts')
    metadata = json.loads((root / 'model_metadata.json').read_text())
    if metadata.get('feature_source', '').replace('\\', '/') != 'data/integration/training_features.parquet':
        raise ValueError('Expected the verified SQL training export')
    files = ['catboost_model.cbm', 'catboost_state.json', 'baseline.joblib',
             'linear_regression.joblib', 'model_metadata.json', 'feature_definitions.json']
    hashes = {name: sha256(root / name) for name in files}
    state = json.loads((root / 'catboost_state.json').read_text())
    smoke = {'order_id': 1, 'rider_id': 1, 'restaurant_id': 1,
             'order_timestamp': '2025-01-01T00:00:00Z', 'distance_km': 5.0,
             'prep_time_min': 10.0, 'weather': 'Sunny', 'traffic_level': 'Low',
             'rider_rating': 4.5, 'active_orders': 1, 'vehicle_type': 'Scooter',
             'city_zone': 'Urban', 'is_festival': False, 'rider_avg_last_20': None,
             'rider_completed_order_count': 0, 'zone_avg_prep_last_hour': None}
    binding = {'model_version': metadata['model_version'], 'artifact_sha256': hashes,
               'historical_feature_contract': '1.0', 'historical_precision': 'full',
               'historical_source': 'sql', 'feature_contract_sha256': sha256('contracts/feature_definitions.json'),
               'input_features': INPUT_COLUMNS + HISTORY_COLUMNS,
               'model_feature_order': state['feature_order'], 'initialization_input': smoke}
    (root / 'serving_binding.json').write_text(json.dumps(binding, indent=2))
    record = {'model_version': metadata['model_version'], 'artifact_sha256': hashes,
              'split_manifest_sha256': sha256('contracts/split_manifest.json'),
              'training_features_sha256': sha256('data/integration/training_features.parquet'),
              'evaluation': {'shap_sample': 1000, 'permutation_repeats': 3, 'seed': 42},
              'code_sha': subprocess.check_output(['git','rev-parse','HEAD'], text=True).strip(),
              'sealed_labels_accessed': False}
    (root / 'freeze.json').write_text(json.dumps(record, indent=2))
    Path('docs/integration/evidence/model_freeze.json').write_text(json.dumps(record, indent=2))
    print('Frozen artifact hashes and serving binding written.')


if __name__ == '__main__':
    freeze()
