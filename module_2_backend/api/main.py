import logging
import os
import subprocess
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from module_2_backend.api.schemas import Order, Prediction
from module_2_backend.database.connection import connect
from module_2_backend.services.feature_service import get_live_features
from module_2_backend.services.prediction_service import ModelUnavailable, PredictionService

logger = logging.getLogger('module2')
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'))
    logger.addHandler(handler)
logger.setLevel(logging.INFO)
logger.propagate = False


def git_sha():
    if os.getenv('GIT_COMMIT_SHA'):
        return os.environ['GIT_COMMIT_SHA']
    try:
        return subprocess.check_output(['git', 'rev-parse', 'HEAD'], stderr=subprocess.DEVNULL,
                                       text=True, cwd=Path(__file__).resolve().parents[2]).strip()
    except (OSError, subprocess.CalledProcessError):
        return 'unknown'


def create_app(predictor=None, feature_lookup=None, db_check=None):
    app = FastAPI(title='Delivery ETA — Module 2', version='1.0.0')
    try:
        app.state.model = predictor or PredictionService()
    except ModelUnavailable as exc:
        logger.error('model_initialization_failed error_type=%s', type(exc).__name__)
        app.state.model = None
    lookup = feature_lookup or get_live_features

    def database_ready():
        with connect() as conn:
            columns = ','.join(list(Order.model_fields) + ['completion_timestamp', 'actual_delivery_time_min', 'split'])
            conn.execute(f'SELECT {columns} FROM orders LIMIT 0')
            conn.execute('SELECT source_sha256 FROM ingestion_audit LIMIT 1')
        return True

    check = db_check or database_ready

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request, exc):
        # Do not echo raw payloads: NaN/Infinity cannot be encoded as JSON and
        # input values can contain sensitive data.
        errors = [{key: error[key] for key in ('loc', 'msg', 'type')} for error in exc.errors()]
        return JSONResponse(status_code=422, content={'detail': errors})

    @app.middleware('http')
    async def request_log(request: Request, call_next):
        request_id = str(uuid.uuid4())
        start = time.perf_counter()
        response = await call_next(request)
        response.headers['X-Request-ID'] = request_id
        logger.info('request_id=%s method=%s path=%s status=%s elapsed_ms=%.3f',
                    request_id, request.method, request.url.path, response.status_code,
                    (time.perf_counter() - start) * 1000)
        return response

    @app.get('/version')
    def version():
        model = app.state.model
        return {'model_version': model.version if model else 'unavailable', 'git_commit_sha': git_sha(),
                'historical_feature_contract': '1.0'}

    @app.get('/health')
    def health():
        try:
            database = bool(check())
        except Exception as exc:
            logger.error('database_health_failed error_type=%s', type(exc).__name__)
            database = False
        model = app.state.model
        ready = (database and model is not None and model.predictor is not None
                 and bool(getattr(model, 'initialized', False)))
        return JSONResponse(status_code=200 if ready else 503, content={
            'status': 'ready' if ready else 'not_ready', 'database': 'up' if database else 'down',
            'model_version': model.version if model else 'unavailable',
            'temporary_predictor': bool(model and model.temporary)})

    @app.post('/predict', response_model=Prediction)
    def predict(order: Order):
        model = app.state.model
        if model is None or model.predictor is None or not getattr(model, 'initialized', False):
            raise HTTPException(503, 'model unavailable')
        inputs = order.model_dump()
        try:
            features = {**inputs, **lookup(inputs)}
        except Exception as exc:
            logger.error('feature_lookup_failed error_type=%s', type(exc).__name__)
            raise HTTPException(503, 'historical feature database unavailable') from None
        try:
            prediction = model.predict_delivery_time(features)
        except ModelUnavailable:
            raise HTTPException(503, 'model unavailable') from None
        except ValueError:
            raise HTTPException(422, 'input is incompatible with model preprocessing') from None
        except Exception as exc:
            logger.error('model_prediction_failed error_type=%s', type(exc).__name__)
            raise HTTPException(503, 'model prediction failed') from None
        return Prediction(predicted_delivery_time_min=prediction, model_version=model.version,
                          status='temporary_predictor' if model.temporary else 'ok')

    return app


app = create_app()
