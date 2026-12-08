from typing import List

from pydantic import BaseModel

class RejectedRow(BaseModel):
    row_number : int
    reject_reason : str

class BatchResponse(BaseModel):
    batch_id : str
    accepted_count : int
    rejected_count : int
    rejected_rows : List[RejectedRow]