"""Audit-only integration probe; no changes to Member 1, no model fitting."""
import json
import time
import uuid
from pathlib import Path

import numpy as np
import pandas as pd
from psycopg import sql

from module_2_backend.database.connection import connect, SQL_DIR
from module_2_backend.database.load_data import load_data
from module_2_backend.services.feature_service import FEATURE_SQL, build_training_query, export_training_features

schema='audit_'+uuid.uuid4().hex
report={'source_commit':'b52ec95908073331b9faacccd0fc46c5aa7453fa',
        'scope':'Actual provided Member 1 generator/seed regenerated with its published NumPy/Pandas pins; backend-only validation/features, no training/evaluation',
        'live_before':[],'live_after':[]}
try:
    with connect() as conn:
        conn.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema)))
        conn.execute(sql.SQL('SET LOCAL search_path TO {}').format(sql.Identifier(schema)))
        conn.execute((SQL_DIR/'schema.sql').read_text(encoding='utf-8'))
        for path in sorted((SQL_DIR/'migrations').glob('*.sql')):
            conn.execute(path.read_text(encoding='utf-8'))
        started=time.perf_counter()
        report['ingestion']=load_data(Path('data/audit/member1_serving.csv'),Path('data/audit/member1_membership.csv'),connection=conn)
        report['ingestion_wall_seconds']=time.perf_counter()-started
        report['ingestion_repeat']=load_data(Path('data/audit/member1_serving.csv'),Path('data/audit/member1_membership.csv'),connection=conn)
        conn.commit()
        conn.execute(sql.SQL('SET search_path TO {}').format(sql.Identifier(schema)))
        conn.commit()
        conn.autocommit=True
        conn.execute('VACUUM (ANALYZE) orders')
        conn.autocommit=False
        report['maintenance']='Committed COPY then VACUUM ANALYZE before feature export; timeout remains 30 seconds'
        report['rows']=conn.execute('SELECT count(*) n FROM orders').fetchone()['n']
        report['splits']=conn.execute('SELECT split,count(*) rows FROM orders GROUP BY split ORDER BY split').fetchall()
        report['sealed_outcomes_in_database']=conn.execute("SELECT count(*) n FROM orders WHERE split='sealed_test' AND (actual_delivery_time_min IS NOT NULL OR completion_timestamp IS NOT NULL)").fetchone()['n']
        probe=conn.execute("SELECT order_id,rider_id,city_zone,order_timestamp FROM orders WHERE split='validation' ORDER BY order_timestamp DESC,order_id DESC LIMIT 1").fetchone()
        report['probe']=probe
        for phase in ['live_before','live_after']:
            if phase=='live_after':conn.execute((SQL_DIR/'indexes.sql').read_text(encoding='utf-8'))
            conn.execute('ANALYZE orders')
            conn.execute(FEATURE_SQL,probe).fetchone()
            for _ in range(3):report[phase].append(conn.execute('EXPLAIN (ANALYZE,BUFFERS,FORMAT JSON) '+FEATURE_SQL,probe).fetchone()['QUERY PLAN'])
        report['export_plan']=conn.execute('EXPLAIN (ANALYZE,BUFFERS,FORMAT JSON) '+build_training_query()).fetchone()['QUERY PLAN']
        started=time.perf_counter()
        frame=export_training_features(connection=conn)
        report['export_dataframe_wall_seconds']=time.perf_counter()-started
        report['export_rows']=len(frame)
        report['export_sealed_rows']=int((frame['split']=='sealed_test').sum())
        frame.to_csv('data/member1_training_features.csv',index=False)
        expected=pd.read_csv('data/audit/member1_reference_features.csv').set_index('order_id')
        actual=frame.set_index('order_id').loc[expected.index]
        comparison={}
        for key in ['rider_avg_last_20','rider_completed_order_count','zone_avg_prep_last_hour']:
            a=actual[key].to_numpy(dtype=float);b=expected[key].to_numpy(dtype=float)
            present=np.isfinite(a)&np.isfinite(b)
            diff=np.abs(a[present]-b[present])
            comparison[key]={'null_mismatches':int(np.count_nonzero(np.isnan(a)!=np.isnan(b))),
                             'nonmissing_pairs':int(present.sum()),'absolute_difference_gt_1e_9':int((diff>1e-9).sum()),
                             'max_absolute_difference':float(diff.max()) if len(diff) else 0}
        report['member1_reference_feature_comparison']=comparison
        conn.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(schema)))
except BaseException:
    with connect() as cleanup:
        cleanup.execute(sql.SQL('DROP SCHEMA IF EXISTS {} CASCADE').format(sql.Identifier(schema)))
    raise
Path('docs/audit/evidence/member1_backend_integration.json').write_text(json.dumps(report,indent=2,default=str),encoding='utf-8')
print(json.dumps({k:report[k] for k in ['rows','ingestion_wall_seconds','export_rows','export_dataframe_wall_seconds','sealed_outcomes_in_database','member1_reference_feature_comparison']},indent=2))
