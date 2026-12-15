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
