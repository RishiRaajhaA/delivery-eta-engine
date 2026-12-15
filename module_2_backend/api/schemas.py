from datetime import timezone
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator


class Order(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    order_id: int = Field(gt=0, le=2**63 - 1)
    rider_id: int = Field(gt=0, le=2**63 - 1)
    restaurant_id: int = Field(gt=0, le=2**63 - 1)
    order_timestamp: AwareDatetime
    distance_km: float | None = Field(default=None, ge=0)
    prep_time_min: float | None = Field(default=None, ge=0)
    weather: Literal['Sunny', 'Cloudy', 'Rainy', 'Stormy'] | None = None
    traffic_level: Literal['Low', 'Medium', 'High', 'Severe'] | None = None
    rider_rating: float | None = Field(default=None, ge=0, le=5)
    active_orders: int | None = Field(default=None, ge=0, le=2**31 - 1)
    vehicle_type: Literal['Bicycle', 'Scooter', 'Motorcycle'] | None = None
    city_zone: Literal['Urban', 'Suburban', 'SemiUrban']
    is_festival: bool

    @field_validator('order_id', 'rider_id', 'restaurant_id', 'active_orders',
                     'distance_km', 'prep_time_min', 'rider_rating', mode='before')
    @classmethod
    def reject_boolean_measurements(cls, value):
        if isinstance(value, bool):
            raise ValueError('numeric fields cannot be booleans')
        return value

    @field_validator('order_timestamp')
    @classmethod
    def utc(cls, value):
        return value.astimezone(timezone.utc)


class HistoricalOrder(Order):
    completion_timestamp: AwareDatetime | None = None
    actual_delivery_time_min: float | None = Field(default=None, gt=0)
    split: Literal['train', 'validation', 'sealed_test']

    @model_validator(mode='after')
    def outcomes(self):
        if self.completion_timestamp and self.completion_timestamp <= self.order_timestamp:
            raise ValueError('completion must follow order time')
        if self.actual_delivery_time_min is not None and self.completion_timestamp is None:
            raise ValueError('target requires completion timestamp')
        if self.split == 'sealed_test' and (self.actual_delivery_time_min is not None or self.completion_timestamp is not None):
            raise ValueError('sealed outcomes must never enter serving database')
        return self


class Prediction(BaseModel):
    predicted_delivery_time_min: float = Field(gt=0, allow_inf_nan=False)
    model_version: str
    status: Literal['ok', 'temporary_predictor']
