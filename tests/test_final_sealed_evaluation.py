"""Alignment regressions use tiny fixtures; never open actual sealed labels."""
import numpy as np
import pandas as pd
import pytest

from scripts.final_sealed_evaluation import score_aligned


def test_shuffled_ground_truth_is_aligned_by_order_id():
    predictions = pd.DataFrame({'order_id': [1, 2], 'predicted_delivery_time_min': [11., 18.]})
    labels = pd.DataFrame({'order_id': [2, 1], 'actual_delivery_time_min': [20., 10.]})
    result = score_aligned(predictions, labels, 15.)
    assert result['sample_count'] == 2
    assert result['baseline_mae_min'] == 5.
    assert result['catboost_mae_min'] == 1.5
    assert result['improvement_over_baseline_pct'] == 70.


@pytest.mark.parametrize('ids', [[1, 1], [1, 3]])
def test_duplicate_or_mismatched_label_ids_fail(ids):
    predictions = pd.DataFrame({'order_id': [1, 2], 'predicted_delivery_time_min': [11., 18.]})
    labels = pd.DataFrame({'order_id': ids, 'actual_delivery_time_min': [10., 20.]})
    with pytest.raises(ValueError, match='IDs'):
        score_aligned(predictions, labels, 15.)


def test_nonfinite_ground_truth_is_rejected():
    predictions = pd.DataFrame({'order_id': [1, 2], 'predicted_delivery_time_min': [11., 18.]})
    labels = pd.DataFrame({'order_id': [1, 2], 'actual_delivery_time_min': [np.nan, 20.]})
    with pytest.raises(ValueError, match='Ground truth'):
        score_aligned(predictions, labels, 15.)


def test_reproduce_verifies_committed_score_without_overwriting_receipts(monkeypatch, tmp_path):
    import hashlib
    import json
    import joblib
    from module_1_ml.models.baseline import MedianBaselineModel
    from scripts import final_sealed_evaluation as fse

    monkeypatch.chdir(tmp_path)
    (tmp_path / 'artifacts').mkdir()
    (tmp_path / 'contracts').mkdir()
    (tmp_path / 'data' / 'processed').mkdir(parents=True)
    evidence = tmp_path / 'docs' / 'integration' / 'evidence'
    evidence.mkdir(parents=True)

    preds = pd.DataFrame({'order_id': range(1, 75001), 'predicted_delivery_time_min': [11.0] * 75000})
    preds.to_csv(tmp_path / 'predictions.csv', index=False)
    labels = pd.DataFrame({'order_id': range(1, 75001), 'actual_delivery_time_min': [10.0] * 75000})
    labels.to_parquet(tmp_path / 'data' / 'processed' / 'test_labels_sealed.parquet', index=False)

    base = MedianBaselineModel().fit([15.0])
    joblib.dump(base, tmp_path / 'artifacts' / 'baseline.joblib')

    def _sha(p):
        return hashlib.sha256(p.read_bytes()).hexdigest()

    ids_sha = hashlib.sha256(preds['order_id'].to_numpy(dtype='<i8').tobytes()).hexdigest()
    (tmp_path / 'contracts' / 'split_manifest.json').write_text(
        json.dumps({'splits': {'test_sealed': {'order_ids_sha256': ids_sha}}}), encoding='utf-8'
    )
    (tmp_path / 'artifacts' / 'freeze.json').write_text(
        json.dumps({'artifact_sha256': {'baseline.joblib': _sha(tmp_path / 'artifacts' / 'baseline.joblib')}}),
        encoding='utf-8',
    )

    freeze_data = {
        'baseline_training_median_min': 15.0,
        'sha256': {
            'predictions.csv': _sha(tmp_path / 'predictions.csv'),
            'contracts/split_manifest.json': _sha(tmp_path / 'contracts' / 'split_manifest.json'),
            str(fse.LABELS): _sha(tmp_path / 'data' / 'processed' / 'test_labels_sealed.parquet'),
        },
    }
    freeze_path = evidence / 'sealed_evaluation_freeze.json'
    result_path = evidence / 'sealed_evaluation.json'
    freeze_path.write_text(json.dumps(freeze_data), encoding='utf-8')
    result_data = {
        'sample_count': 75000,
        'baseline_mae_min': 5.0,
        'catboost_mae_min': 1.0,
        'improvement_over_baseline_pct': 80.0,
        'model_version': 'v1.0.0-test',
        'prediction_sha256': _sha(tmp_path / 'predictions.csv'),
    }
    result_path.write_text(json.dumps(result_data), encoding='utf-8')
    freeze_bytes_before = freeze_path.read_bytes()
    result_bytes_before = result_path.read_bytes()

    monkeypatch.setattr(fse, 'FREEZE', freeze_path)
    monkeypatch.setattr(fse, 'RESULT', result_path)
    monkeypatch.setattr(fse, 'LABELS', tmp_path / 'data' / 'processed' / 'test_labels_sealed.parquet')

    out_file = tmp_path / 'reproduced.json'
    summary = fse.reproduce(labels_path=fse.LABELS, output_path=out_file)
    assert summary['matches_committed_receipt'] is True
    assert summary['receipts_modified'] is False
    assert summary['catboost_mae_min'] == 1.0
    assert freeze_path.read_bytes() == freeze_bytes_before
    assert result_path.read_bytes() == result_bytes_before

    with pytest.raises(ValueError, match='Refusing to overwrite'):
        fse.reproduce(labels_path=fse.LABELS, output_path=result_path)
