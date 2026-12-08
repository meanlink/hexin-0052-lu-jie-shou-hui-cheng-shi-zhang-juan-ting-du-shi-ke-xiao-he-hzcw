from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

Code = Annotated[str, StringConstraints(pattern=r"^[A-Z0-9-]{2,20}$")]
Millis = Annotated[int, Field(ge=1000, le=90000)]


class Sample(BaseModel):
    sample_code: Code
    rehearsal_code: Code
    position_mm: Annotated[int, Field(ge=0, le=5000)]
    caption_count: Annotated[int, Field(ge=0, le=8)]
    dwell_ms: Millis


class Budget(BaseModel):
    max_run_ms: Annotated[int, Field(ge=10000, le=300000)]
    # 场次留痕：场次名称/计划时刻与幂等键（同一逻辑场次重复申请只返回原卡）。
    session_label: Annotated[str, Field(max_length=80)] | None = None
    scheduled_at: datetime | None = None
    idempotency_key: Annotated[str, Field(min_length=2, max_length=48,
                                          pattern=r"^[A-Za-z0-9][A-Za-z0-9-_]{1,47}$")] | None = None


class MarkCheck(BaseModel):
    mark: Code
    actual_ms: Millis
