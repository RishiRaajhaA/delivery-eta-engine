"""Audit-only wrapper around provided Member 1 source. Never fits a model."""
import ast
import hashlib
import heapq
import json
import platform
import time
from collections import defaultdict, deque
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path('data/audit/member1_snapshot')
OUT = Path('docs/audit/evidence')
raw = pd.read_csv('data/audit/member1_orders.csv')
sample = pd.read_csv(BASE/'data/sample_orders_1k.csv')
pd.testing.assert_frame_equal(raw.head(1000), sample, check_exact=True)
manifest = json.loads((BASE/'contracts/split_manifest.json').read_text(encoding='utf-8'))
assert len(raw) == manifest['total_rows'] == 500000
timestamps = pd.to_datetime(raw['order_timestamp'],format='ISO8601',utc=True)
assert timestamps.is_monotonic_increasing and raw['order_id'].is_unique
report = {'source_commit':'b52ec95908073331b9faacccd0fc46c5aa7453fa',
          'scope':'Regenerated using unchanged Member 1 generator and published seed; no model training/selection/evaluation',
          'runtime':{'python':platform.python_version(),'numpy':np.__version__,'pandas':pd.__version__},
          'sample_1000_all_raw_fields_exactly_match':True,'rows':len(raw),'splits':{}}
labels = pd.Series('',index=raw.index,dtype='object')
for member1_name, backend_name in [('train','train'),('val','validation'),('test_sealed','sealed_test')]:
    expected = manifest['splits'][member1_name]
    mask = raw['order_id'].between(expected['min_order_id'],expected['max_order_id'])
    part = raw.loc[mask]
    digest = hashlib.sha256(part['order_id'].to_numpy(dtype=np.int64).tobytes()).hexdigest()
    assert len(part) == expected['rows'] and digest == expected['order_ids_sha256']
    assert timestamps[mask].min() == pd.Timestamp(expected['min_order_timestamp'])
    assert timestamps[mask].max() == pd.Timestamp(expected['max_order_timestamp'])
    assert (labels[mask] == '').all()
    labels.loc[mask] = backend_name
    report['splits'][backend_name] = {'rows':len(part),'order_ids_sha256':digest,'timestamps_match_published_manifest':True}
assert (labels != '').all()

# Exercise the exact provided pure reference function without importing/training
# its sklearn pipeline. AST extraction leaves the Member 1 source unmodified.
source = (BASE/'module_1_ml/features/preprocess.py').read_text(encoding='utf-8')
tree = ast.parse(source)
node = next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='compute_historical_features_leakage_free')
namespace = dict(np=np,pd=pd,heapq=heapq,defaultdict=defaultdict,deque=deque)
exec(compile(ast.Module(body=[node],type_ignores=[]),'<unchanged-member1-reference>','exec'),namespace)
started = time.perf_counter()
reference = namespace[node.name](raw.loc[labels!='sealed_test'])
reference[['order_id','rider_avg_last_20','rider_completed_order_count','zone_avg_prep_last_hour']].to_csv('data/audit/member1_reference_features.csv',index=False)
report['reference_rows'] = len(reference)
report['reference_wall_seconds'] = time.perf_counter()-started
report['reference_scope'] = 'unchanged pure function AST under generator pins; not a full sklearn/CatBoost runtime or trained-model parity check'

# Remove sealed outcomes BEFORE backend ingestion. Do not export sealed labels.
serving = raw.copy()
serving.loc[labels=='sealed_test',['actual_delivery_time_min','completion_timestamp']] = None
serving.to_csv('data/audit/member1_serving.csv',index=False)
pd.DataFrame({'order_id':raw['order_id'],'split':labels}).to_csv('data/audit/member1_membership.csv',index=False)
report['sealed_outcomes_removed_for_backend'] = True
report['source_hashes'] = {name:hashlib.sha256(Path(name).read_bytes()).hexdigest() for name in ['data/audit/member1_orders.csv','data/audit/member1_serving.csv','data/audit/member1_membership.csv']}
metadata = json.loads((BASE/'artifacts/model_metadata.json').read_text(encoding='utf-8'))
report['member1_feature_source'] = metadata.get('feature_source')
report['member1_metadata_has_backend_binding_fields'] = all(k in metadata for k in ['input_features','historical_feature_contract'])
report['member1_reference_rounding_decimals'] = 3
OUT.joinpath('member1_data_provenance.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({'rows':len(raw),'sample_exact':True,'split_hashes_match':True,'reference_rows':len(reference),'sealed_outcomes_stripped':True}))
