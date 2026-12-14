"""Export separate training and label-free prediction CSVs with measured hashes."""
import argparse
import json
import subprocess
from pathlib import Path

from module_2_backend.database.connection import connect
from module_2_backend.services.feature_service import export_training_features, export_prediction_features
from module_2_backend.services.model_binding import sha256


def export_handover(serving_csv, manifest, provenance):
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        counts = conn.execute('SELECT split,count(*) rows FROM orders GROUP BY split ORDER BY split').fetchall()
        if conn.execute("SELECT count(*) n FROM orders WHERE split='sealed_test' AND (completion_timestamp IS NOT NULL OR actual_delivery_time_min IS NOT NULL)").fetchone()['n']:
            raise ValueError('sealed outcomes present')
        training = export_training_features(conn)
        sealed = export_prediction_features(connection=conn)
    outputs = {'training': ('data/member1_training_features.csv', training),
               'sealed_prediction_inputs': ('data/member1_sealed_features.csv', sealed)}
    report = {'historical_contract': '1.0', 'precision': 'full',
              'authority': 'proposed authoritative SQL source; Member 1 final agreement pending',
              'split_counts': counts, 'artifacts': {},
              'serving_csv_sha256': sha256(serving_csv), 'membership_sha256': sha256(manifest),
              'sql_sha256': {n: sha256(Path('module_2_backend/database')/n) for n in
                             ['features.sql','export_features.sql','prediction_features.sql']},
              'contract_sha256': sha256('contracts/feature_definitions.json'),
              'code_sha': subprocess.check_output(['git','rev-parse','HEAD'], text=True).strip(),
              'working_tree_changes': bool(subprocess.check_output(['git','status','--porcelain'])),
              'no_model_training_or_sealed_evaluation': True}
    for kind, (name, frame) in outputs.items():
        frame.to_csv(name, index=False)
        report['artifacts'][kind] = {'path': name, 'rows': len(frame), 'columns': list(frame.columns),
                                    'sha256': sha256(name), 'bytes': Path(name).stat().st_size}
    Path(provenance).write_text(json.dumps(report, indent=2), encoding='utf-8')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('serving_csv', type=Path)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('provenance', type=Path)
    args = parser.parse_args()
    print(json.dumps(export_handover(args.serving_csv, args.manifest, args.provenance), indent=2))
