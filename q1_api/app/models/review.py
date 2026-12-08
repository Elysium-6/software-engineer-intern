from pydantic import BaseModel
from typing import Literal

class ReviewRequest(BaseModel):
    stage : Literal[1,2]
    decision : Literal["approve", "reject"]