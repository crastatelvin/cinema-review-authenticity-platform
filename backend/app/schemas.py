from pydantic import BaseModel


class AnalyzeRequest(BaseModel):
    query: str


class AnalyzeResponse(BaseModel):
    job_id: int
    status: str


class ChatRequest(BaseModel):
    message: str
    job_id: int | None = None

