"""Verify published split membership, then strip sealed outcomes before COPY."""
import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd


def prepare(source, manifest_path, output_dir, all_sealed=False):
    frame = pd.read_csv(source)
    if frame['order_id'].duplicated().any():
        raise ValueError('duplicate order IDs')
    times = pd.to_datetime(frame['order_timestamp'], format='ISO8601', utc=True)
    if not times.is_monotonic_increasing:
        raise ValueError('source is not chronological')
    labels = pd.Series('', index=frame.index)
    if all_sealed:
        labels[:] = 'sealed_test'
    else:
        manifest = json.loads(Path(manifest_path).read_text(encoding='utf-8'))
        if len(frame) != manifest['total_rows']:
            raise ValueError('published total row count differs')
        for name, canonical in [('train', 'train'), ('val', 'validation'), ('test_sealed', 'sealed_test')]:
            part = manifest['splits'][name]
            mask = frame.order_id.between(part['min_order_id'], part['max_order_id'])
            digest = hashlib.sha256(frame.loc[mask, 'order_id'].to_numpy(dtype='<i8').tobytes()).hexdigest()
            if (mask.sum() != part['rows'] or digest != part['order_ids_sha256']
                    or times[mask].min() != pd.Timestamp(part['min_order_timestamp'])
                    or times[mask].max() != pd.Timestamp(part['max_order_timestamp'])
                    or (labels[mask] != '').any()):
                raise ValueError('published split hashes/counts/bounds differ')
            labels.loc[mask] = canonical
    if (labels == '').any():
        raise ValueError('manifest does not cover source')
    frame.loc[labels == 'sealed_test', ['completion_timestamp', 'actual_delivery_time_min']] = None
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    frame.to_csv(out / 'orders_backend.csv', index=False)
    pd.DataFrame({'order_id': frame.order_id, 'split': labels}).to_csv(out / 'membership.csv', index=False)
    if all_sealed:
        frame[['order_id']].to_csv(out / 'request_ids.csv', index=False)
    return {'rows': len(frame), 'splits': labels.value_counts().to_dict(), 'sealed_outcomes_removed': True}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('output_dir', type=Path)
    parser.add_argument('--all-sealed', action='store_true', help='Festival input-only projection')
    args = parser.parse_args()
    print(json.dumps(prepare(args.source, args.manifest, args.output_dir, args.all_sealed)))
