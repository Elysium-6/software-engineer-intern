from pydantic import BaseModel, Field
from datetime import date

class ValidRow(BaseModel):
    case_ref : str
    applicant_name : str = Field(..., min_length=1)
    id_number : str
    dob : date
    issue_date : date
    image_ref : str