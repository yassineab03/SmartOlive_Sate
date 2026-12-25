from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator

Finite = Annotated[float, Field(strict=True, allow_inf_nan=False)]


def month_number(value: str) -> int:
    return int(value[:4]) * 12 + int(value[5:]) - 1


def next_month(value: str) -> str:
    year, month = divmod(month_number(value) + 1, 12)
    return f'{year:04d}-{month + 1:02d}'


class Observation(BaseModel):
    model_config = ConfigDict(extra='forbid')
    month: str = Field(pattern=r'^20\d{2}-(0[1-9]|1[0-2])$')
    ndvi: Finite = Field(ge=-1, le=1)
    savi: Finite
    # Calibrated reflectance: reject negative reflectances, do not impose a
    # fictitious <=1 limit on this source's extracted radiometry.
    red: Finite = Field(ge=0)
    nir: Finite = Field(ge=0)
    accepted: StrictBool

    @model_validator(mode='after')
    def accepted_only(self):
        if not self.accepted:
            raise ValueError('Only accepted observations can form the six-month window')
        return self


class PredictRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    observations: list[Observation] = Field(min_length=6, max_length=6)

    @model_validator(mode='after')
    def chronological_completed_window(self):
        months = [month_number(o.month) for o in self.observations]
        if any(b != a + 1 for a, b in zip(months, months[1:])):
            raise ValueError('Six distinct consecutive months in chronological order are required')
        now = datetime.now(timezone.utc)
        if months[-1] >= now.year * 12 + now.month - 1:
            raise ValueError('Input months must be completed; current and future months are refused')
        return self


class Prediction(BaseModel):
    target_month: str
    predicted_ndvi: Finite
    model_version: str
    preprocessing_version: str
    horizon_months: Literal[1] = 1
    warnings: list[str]
