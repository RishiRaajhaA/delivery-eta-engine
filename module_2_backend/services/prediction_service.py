import importlib
import json
import math
import os
from numbers import Real
from pathlib import Path

from module_2_backend.services.model_binding import verify_binding


class ModelUnavailable(RuntimeError):
    pass


class PredictionService:
    def __init__(self):
        self.version = 'unavailable'
        self.temporary = False
        self.predictor = None
        self.required_features = []
        self.initialized = False
        mode = os.getenv('MODEL_MODE', 'unavailable')
        if mode == 'temporary':
            self.version = 'temporary-plumbing-v1'
            self.temporary = True
            self.predictor = self._temporary_prediction
            self.initialized = True
        elif mode == 'member1':
            try:
                metadata = json.loads(Path(os.environ['MODEL_METADATA']).read_text(encoding='utf-8'))
                if metadata['historical_feature_contract'] != '1.0':
                    raise ValueError('historical feature contract mismatch')
                self.version = metadata['model_version']
                self.required_features = metadata['input_features']
                if (not isinstance(self.version, str) or not self.version.strip()
                    or not isinstance(self.required_features, list)
                    or not all(isinstance(x, str) and x.strip() for x in self.required_features)
                    or len(set(self.required_features)) != len(self.required_features)):
                    raise ValueError('invalid metadata')
                smoke = verify_binding(metadata)
                module = importlib.import_module(os.getenv('MODEL_MODULE', 'module_1_ml.inference.predict'))
                self.predictor = module.predict_delivery_time
                if not callable(self.predictor):
                    raise ValueError('predict_delivery_time must be callable')
                # Force lazy artifact/preprocessor loading and a valid prediction.
                self.predict_delivery_time(smoke)
                self.initialized = True
            except Exception as exc:
                self.version = 'unavailable'
                raise ModelUnavailable('model initialization failed') from exc
        elif mode != 'unavailable':
            raise ModelUnavailable('unknown MODEL_MODE')

    @staticmethod
    def _temporary_prediction(features):
        # Operational formula solely for exercising the service; no fitted model.
        if features['distance_km'] is None or features['prep_time_min'] is None:
            raise ValueError('temporary predictor requires distance_km and prep_time_min')
        return float(features['prep_time_min'] + 3 * features['distance_km'] + 1)

    def predict_delivery_time(self, features: dict) -> float:
        if self.predictor is None:
            raise ModelUnavailable('trained model is not configured')
        missing = set(self.required_features) - features.keys()
        if missing:
            raise ValueError('missing required model features')
        output = self.predictor(features)
        if isinstance(output, bool) or not isinstance(output, Real):
            raise RuntimeError('model returned a nonnumeric duration')
        result = float(output)
        if not math.isfinite(result) or result <= 0:
            raise RuntimeError('model returned an invalid duration')
        return result
