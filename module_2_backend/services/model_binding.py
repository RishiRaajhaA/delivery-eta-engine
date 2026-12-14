"""Verify a Member 1 supplied package before importing its inference code."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path

from module_2_backend.api.schemas import Order
from module_2_backend.services.feature_service import HISTORY_COLUMNS, INPUT_COLUMNS


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def verify_binding(binding):
    root = Path(os.environ['MODEL_ARTIFACT_DIR']).resolve()
    hashes = binding['artifact_sha256']
    required = {'catboost_model.cbm', 'catboost_state.json', 'model_metadata.json'}
    if not isinstance(hashes, dict) or not required <= hashes.keys():
        raise ValueError('missing required artifact hashes')
    for name, digest in hashes.items():
        path = (root / name).resolve()
        if not path.is_relative_to(root) or not re.fullmatch('[0-9a-f]{64}', digest):
            raise ValueError('invalid artifact path or digest')
        if sha256(path) != digest:
            raise ValueError('artifact hash mismatch')
    original = json.loads((root / 'model_metadata.json').read_text(encoding='utf-8'))
    if original['model_version'] != binding['model_version']:
        raise ValueError('model version differs from original metadata')
    if (binding['historical_feature_contract'] != '1.0'
            or binding['historical_precision'] != 'full'
            or binding['historical_source'] != 'sql'
            or original.get('feature_source') == 'python_leakage_free_reference'):
        raise ValueError('SQL full-precision model provenance required')
    contract = Path(__file__).resolve().parents[2] / 'contracts/feature_definitions.json'
    if binding['feature_contract_sha256'] != sha256(contract):
        raise ValueError('historical feature contract hash differs')
    spec = binding['model_feature_order']
    state = json.loads((root / 'catboost_state.json').read_text(encoding='utf-8'))
    if not isinstance(spec, list) or spec != state['feature_order'] or not set(HISTORY_COLUMNS) <= set(spec):
        raise ValueError('fitted feature order differs')
    smoke = binding['initialization_input']
    if set(smoke) != set(INPUT_COLUMNS + HISTORY_COLUMNS):
        raise ValueError('initialization input must be label-free raw inputs plus history')
    Order.model_validate({k: smoke[k] for k in INPUT_COLUMNS})
    for key in HISTORY_COLUMNS:
        value = smoke[key]
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))):
            raise ValueError('invalid initialization history')
    return smoke


def prepare_binding(artifact_dir, feature_spec, attestation, output):
    """Bind supplied facts; never invent versions, hashes or precision agreement.

    Attestation is a Member 1 handover input, not independently authenticated.
    Artifact integrity and successful startup are separate from prediction parity.
    """
    root = Path(artifact_dir)
    original = json.loads((root / 'model_metadata.json').read_text(encoding='utf-8'))
    spec = json.loads(Path(feature_spec).read_text(encoding='utf-8'))
    supplied = json.loads(Path(attestation).read_text(encoding='utf-8'))
    binding = {**supplied, 'model_version': original['model_version'],
               'input_features': INPUT_COLUMNS + HISTORY_COLUMNS,
               'model_feature_order': spec['numeric_features'] + spec['categorical_features']}
    # Verification uses explicit package location, restoring process configuration.
    previous = os.environ.get('MODEL_ARTIFACT_DIR')
    try:
        os.environ['MODEL_ARTIFACT_DIR'] = str(root.resolve())
        verify_binding(binding)
    finally:
        if previous is None:
            os.environ.pop('MODEL_ARTIFACT_DIR', None)
        else:
            os.environ['MODEL_ARTIFACT_DIR'] = previous
    Path(output).write_text(json.dumps(binding, indent=2), encoding='utf-8')
    return binding


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('artifact_dir', 'feature_spec', 'attestation', 'output'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    prepare_binding(args.artifact_dir, args.feature_spec, args.attestation, args.output)
    print('Verified binding prepared; model initialization/parity remain separate gates.')
