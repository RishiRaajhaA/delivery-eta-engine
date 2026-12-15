"""Authorized, one-shot scoring of existing frozen predictions; never fits a model.

Run --freeze first, commit its receipt, then --evaluate. Labels stay local/ignored.
Judges can run --reproduce on a fresh clone to verify the committed score without
overwriting original evaluation receipts.
Neither mode changes model artifacts, feature inputs or predictions.csv.
"""
import argparse
import hashlib
import json
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import joblib
import numpy as np
import pandas as pd

from module_1_ml.features.preprocess import add_order_features
from module_1_ml.models.catboost_model import CatBoostDeliveryModel
from module_2_backend.services.model_binding import sha256

EVIDENCE = Path('docs/integration/evidence')
FREEZE = EVIDENCE / 'sealed_evaluation_freeze.json'
RESULT = EVIDENCE / 'sealed_evaluation.json'
LABELS = Path('data/processed/test_labels_sealed.parquet')
ACCEPTED = '7ec70eb7145436b96376a1fb6b7dfef3b92d279f'
COLUMNS = ['order_id', 'predicted_delivery_time_min']


def timestamp():
    return datetime.now(ZoneInfo('Asia/Kolkata')).isoformat()


def validate_predictions(predictions, inputs, manifest):
    if list(predictions) != COLUMNS or list(inputs.order_id) != list(predictions.order_id):
        raise ValueError('Prediction columns/order IDs differ from frozen input contract')
    ids = predictions.order_id
    if len(ids) != 75000 or ids.isna().any() or ids.duplicated().any():
        raise ValueError('Expected 75000 unique non-null IDs')
    if not pd.api.types.is_integer_dtype(ids) or (ids <= 0).any():
        raise ValueError('Order IDs must be positive integers')
    if hashlib.sha256(ids.to_numpy(dtype='<i8').tobytes()).hexdigest() != manifest['order_ids_sha256']:
        raise ValueError('Sealed order identity differs from committed manifest')
    values = predictions.predicted_delivery_time_min.to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values <= 0).any():
        raise ValueError('Predictions must be finite positive minutes')


def score_aligned(predictions, labels, baseline):
    if labels.order_id.isna().any() or labels.order_id.duplicated().any() or set(labels.order_id) != set(predictions.order_id):
        raise ValueError('Ground-truth IDs must match predictions exactly and uniquely')
    aligned = labels.set_index('order_id').loc[predictions.order_id]
    actual = aligned.actual_delivery_time_min.to_numpy(dtype=float)
    if not np.isfinite(actual).all() or (actual <= 0).any():
        raise ValueError('Ground truth must be finite positive minutes')
    predicted = predictions.predicted_delivery_time_min.to_numpy(dtype=float)
    if not np.isfinite(predicted).all() or (predicted <= 0).any() or not np.isfinite(baseline):
        raise ValueError('Invalid frozen predictions or baseline')
    baseline_mae = float(np.mean(np.abs(actual - baseline)))
    model_mae = float(np.mean(np.abs(actual - predicted)))
    if baseline_mae <= 0:
        raise ValueError('Baseline MAE must be positive for percentage improvement')
    return {'sample_count': len(actual), 'baseline_mae_min': baseline_mae,
            'catboost_mae_min': model_mae,
            'improvement_over_baseline_pct': 100 * (baseline_mae - model_mae) / baseline_mae,
            'alignment': 'exact unique ID sets; labels reordered to existing prediction order'}


def freeze():
    if FREEZE.exists() or RESULT.exists():
        raise RuntimeError('Final freeze already exists; do not overwrite or repeat')
    original = json.loads(Path('artifacts/freeze.json').read_text())
    for name, digest in original['artifact_sha256'].items():
        if sha256(Path('artifacts') / name) != digest:
            raise ValueError('Accepted frozen artifact changed')
    accepted_bytes = subprocess.check_output(['git', 'show', ACCEPTED + ':predictions.csv'])
    if accepted_bytes != Path('predictions.csv').read_bytes():
        raise ValueError('Predictions differ from accepted pre-label commit')
    predictions = pd.read_csv('predictions.csv')
    inputs = pd.read_parquet('data/processed/test_inputs.parquet')
    manifest = json.loads(Path('contracts/split_manifest.json').read_text())['splits']['test_sealed']
    validate_predictions(predictions, inputs, manifest)
    sql_inputs = pd.read_parquet('data/integration/sealed_features.parquet')
    if {'actual_min', 'actual_delivery_time_min', 'completion_timestamp'} & set(sql_inputs):
        raise ValueError('Prediction inputs contain outcomes')
    if list(sql_inputs.order_id) != list(predictions.order_id):
        raise ValueError('SQL prediction inputs are not aligned')
    model = CatBoostDeliveryModel.load(Path('artifacts/catboost_model.cbm'), Path('artifacts/catboost_state.json'))
    if not np.array_equal(np.round(model.predict(add_order_features(sql_inputs)), 3), predictions.predicted_delivery_time_min.to_numpy()):
        raise ValueError('Existing predictions differ from frozen model replay')
    training = pd.read_parquet('data/processed/train.parquet', columns=['order_id', 'actual_delivery_time_min'])
    if len(training) != 350000 or set(training.order_id) & set(inputs.order_id):
        raise ValueError('Invalid training split')
    median = float(training.actual_delivery_time_min.median())
    baseline = joblib.load('artifacts/baseline.joblib')
    if baseline.median_delivery_min_ != median:
        raise ValueError('Frozen baseline differs from training-only median')
    paths = ['predictions.csv', 'artifacts/freeze.json', 'artifacts/serving_binding.json',
             'contracts/feature_spec.json', 'contracts/feature_definitions.json', 'contracts/split_manifest.json',
             'data/processed/train.parquet', 'data/processed/val.parquet', 'data/processed/test_inputs.parquet',
             'data/integration/sealed_features.parquet', str(LABELS), 'scripts/final_sealed_evaluation.py',
             'module_1_ml/models/train.py', 'module_1_ml/models/baseline.py', 'module_1_ml/features/preprocess.py',
             'module_1_ml/inference/predict.py', 'requirements.txt']
    paths += ['artifacts/' + name for name in original['artifact_sha256']]
    report = {'frozen_at_ist': timestamp(), 'accepted_commit': ACCEPTED,
              'model_version': original['model_version'], 'artifact_sha256': original['artifact_sha256'],
              'sha256': {name: sha256(name) for name in paths},
              'evaluation_configuration': {'metric': 'MAE', 'units': 'minutes',
                  'predictions': 'existing committed predictions rounded to 0.001 minutes',
                  'alignment': 'exact ID join', 'baseline': 'fixed training-only median',
                  'no_retraining_tuning_feature_selection': True, 'sample_count': 75000},
              'baseline_training_rows': len(training), 'baseline_training_median_min': median,
              'baseline_provenance': 'Original train.py fits baseline.fit(y_train); saved baseline matches median of exactly350000 training rows',
              'predictions_generated_before_label_access': True,
              'predictions_verified_against_accepted_commit_and_model_replay': True,
              'labels_values_opened': False, 'labels_file_hashed_without_deserializing_values': True,
              'rules': 'Specific Track B pp1/2/4 requires MAE on own generated sealed test beside baseline; p3 forbids tuning on it. Specific Track B takes precedence over general guide judge-held-label scenario.',
              'authorization': 'User explicitly authorized one frozen evaluation in this closure request; no label publication'}
    FREEZE.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print('Pre-access freeze recorded; 75000 accepted predictions replayed; label values remain unopened.')


def evaluate():
    if RESULT.exists():
        raise RuntimeError(
            'Final sealed evaluation already completed; run --reproduce to verify the score '
            'without overwriting original receipts.'
        )
    receipt = json.loads(FREEZE.read_text())
    # Require the pre-access freeze to be committed before any label deserialization.
    committed = subprocess.check_output(['git', 'show', 'HEAD:' + FREEZE.as_posix()])
    if committed != FREEZE.read_bytes():
        raise ValueError('Pre-access freeze is not committed')
    for name, digest in receipt['sha256'].items():
        if sha256(name) != digest:
            raise ValueError(f'Frozen input changed: {name}')
    marker = Path('data/integration/sealed_evaluation_access.json')
    if marker.exists():
        raise RuntimeError('Label access was already initiated; inspect receipts instead of repeating')
    started = timestamp()
    marker.write_text(json.dumps({'label_access_started_ist': started, 'freeze_sha256': sha256(FREEZE)}))
    predictions = pd.read_csv('predictions.csv')
    # The only actual sealed-label deserialization in this final evaluation.
    labels = pd.read_parquet(LABELS, columns=['order_id', 'actual_delivery_time_min'])
    result = score_aligned(predictions, labels, receipt['baseline_training_median_min'])
    result.update(model_version=receipt['model_version'], artifact_sha256=receipt['artifact_sha256'],
                  prediction_sha256=sha256('predictions.csv'), freeze_sha256=sha256(FREEZE),
                  evaluation_started_ist=started, evaluation_completed_ist=timestamp(),
                  evaluation_commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
                  label_values_published=False, retrained_or_tuned=False,
                  score_scope='Single authorized final held-out evaluation of committed rounded predictions')
    for name, digest in receipt['sha256'].items():
        if sha256(name) != digest:
            raise ValueError(f'Frozen input changed during scoring: {name}')
    RESULT.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps({key: result[key] for key in ['sample_count', 'baseline_mae_min', 'catboost_mae_min', 'improvement_over_baseline_pct', 'model_version']}, indent=2))


def reproduce(labels_path: Path = LABELS, output_path: Path | None = None) -> dict:
    """Re-score committed predictions.csv against local sealed labels without modifying receipts."""
    if not FREEZE.exists() or not RESULT.exists():
        raise RuntimeError('Original freeze and evaluation receipts must exist before reproducing.')

    receipt = json.loads(FREEZE.read_text(encoding='utf-8'))
    committed_result = json.loads(RESULT.read_text(encoding='utf-8'))

    freeze_artifact = json.loads(Path('artifacts/freeze.json').read_text(encoding='utf-8'))
    for name, digest in freeze_artifact['artifact_sha256'].items():
        if sha256(Path('artifacts') / name) != digest:
            raise ValueError(f'Frozen artifact differs from freeze.json: {name}')

    for name in ('predictions.csv', 'contracts/split_manifest.json'):
        expected_digest = receipt['sha256'].get(name)
        if expected_digest and sha256(name) != expected_digest:
            raise ValueError(f'Frozen file changed: {name}')

    if sha256('predictions.csv') != committed_result['prediction_sha256']:
        raise ValueError('predictions.csv differs from committed evaluation receipt')

    baseline = joblib.load('artifacts/baseline.joblib')
    baseline_median = float(receipt['baseline_training_median_min'])
    if baseline.median_delivery_min_ != baseline_median:
        raise ValueError('Frozen baseline median differs from freeze receipt')

    predictions = pd.read_csv('predictions.csv')
    manifest = json.loads(Path('contracts/split_manifest.json').read_text(encoding='utf-8'))['splits']['test_sealed']
    inputs_path = Path('data/processed/test_inputs.parquet')
    inputs = pd.read_parquet(inputs_path) if inputs_path.exists() else predictions[['order_id']]
    validate_predictions(predictions, inputs, manifest)

    labels_file = Path(labels_path)
    if not labels_file.exists():
        raise FileNotFoundError(
            f'Sealed labels file not found at {labels_file}. '
            'Generate/split data first using the same seed and split script.'
        )
    expected_labels_digest = (
        receipt['sha256'].get('data/processed/test_labels_sealed.parquet')
        or receipt['sha256'].get('data\\processed\\test_labels_sealed.parquet')
    )
    labels_digest_matches = (
        bool(expected_labels_digest)
        and labels_file.resolve() == LABELS.resolve()
        and sha256(labels_file) == expected_labels_digest
    )

    labels = pd.read_parquet(labels_file, columns=['order_id', 'actual_delivery_time_min'])
    reproduced = score_aligned(predictions, labels, baseline_median)

    matches = all(
        np.isclose(reproduced[k], committed_result[k], atol=1e-9, rtol=0.0)
        for k in ('baseline_mae_min', 'catboost_mae_min', 'improvement_over_baseline_pct')
    ) and reproduced['sample_count'] == committed_result['sample_count']
    if not matches:
        raise ValueError('Reproduced score does not match committed sealed_evaluation.json receipt')

    summary = {
        **reproduced,
        'model_version': committed_result['model_version'],
        'prediction_sha256': committed_result['prediction_sha256'],
        'freeze_sha256': sha256(FREEZE),
        'labels_sha256_matches_freeze': labels_digest_matches,
        'matches_committed_receipt': True,
        'receipts_modified': False,
    }
    if output_path is not None:
        out = Path(output_path)
        if out.resolve() in (FREEZE.resolve(), RESULT.resolve()):
            raise ValueError('Refusing to overwrite original freeze or evaluation receipts.')
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--freeze', action='store_true')
    group.add_argument('--evaluate', action='store_true')
    group.add_argument('--reproduce', action='store_true', help='Re-score committed predictions without modifying receipts.')
    parser.add_argument('--labels', type=Path, default=LABELS, help='Sealed labels parquet path for --reproduce.')
    parser.add_argument('--output', type=Path, default=None, help='Optional output JSON path for --reproduce.')
    arguments = parser.parse_args()
    if arguments.freeze:
        freeze()
    elif arguments.evaluate:
        evaluate()
    else:
        reproduce(labels_path=arguments.labels, output_path=arguments.output)
