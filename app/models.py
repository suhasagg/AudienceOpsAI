from pydantic import BaseModel, Field, model_validator, ConfigDict
from typing import Literal

class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)

class Weights(Strict):
    conversion: float = Field(0.45, ge=0, le=1)
    reach: float = Field(0.30, ge=0, le=1)
    efficiency: float = Field(0.15, ge=0, le=1)
    safety: float = Field(0.10, ge=0, le=1)
    @model_validator(mode='after')
    def nonzero(self):
        if sum(self.model_dump().values()) <= 0: raise ValueError('At least one positive weight required')
        return self

class Request(Strict):
    query: str = Field('Optimize conversion and reach with consent', min_length=3, max_length=500)
    budget: int = Field(1000, ge=100, le=4000)
    unit: int = Field(100, ge=100, le=1000)
    max_risk: float = Field(0.25, ge=0, le=1)
    max_fatigue: float = Field(0.45, ge=0, le=1)
    max_frequency: float = Field(3, ge=1, le=10)
    min_reach: int = Field(0, ge=0, le=1000000)
    weights: Weights = Field(default_factory=Weights)
    @model_validator(mode='after')
    def units(self):
        if self.budget % self.unit or self.budget // self.unit > 20: raise ValueError('Budget must divide into 1–20 whole units')
        return self

class Decision(Strict):
    approve: bool
    reason: str = Field(min_length=3, max_length=500)

class Segment(Strict):
    id: str = Field(pattern=r'^[a-zA-Z0-9_-]{1,64}$')
    name: str = Field(max_length=120)
    size: int = Field(gt=0)
    cpm: float = Field(gt=0)
    cvr: float = Field(ge=0, le=1)
    risk: float = Field(ge=0, le=1)
    fatigue: float = Field(ge=0, le=1)
    consent: bool
    max_units: int = Field(ge=0, le=20)
    tags: list[str]

class Overlap(Strict):
    a: str
    b: str
    fraction: float = Field(ge=0, le=1)

class Fact(Strict):
    segment: str
    topic: str
    source: str
    text: str

class Snapshot(Strict):
    tenant: str
    version: str
    segments: list[Segment] = Field(min_length=1,max_length=8)
    overlaps: list[Overlap] = Field(max_length=28)
    facts: list[Fact] = Field(max_length=200)
    @model_validator(mode='after')
    def integrity(self):
        ids = {s.id for s in self.segments}
        if len(ids) != len(self.segments): raise ValueError('Duplicate segment')
        pairs=set()
        for o in self.overlaps:
            pair=tuple(sorted((o.a,o.b)))
            if o.a==o.b or not set(pair)<=ids or pair in pairs: raise ValueError('Invalid overlap')
            pairs.add(pair)
        if any(f.segment not in ids for f in self.facts): raise ValueError('Orphan fact')
        return self
