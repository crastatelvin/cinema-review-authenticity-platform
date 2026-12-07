from pydantic import BaseModel


class AnalyzeRequest(BaseModel):
    query: str


class AnalyzeResponse(BaseModel):
    job_id: int
    status: str


class ResolveRequest(BaseModel):
    input: str


class CreateRunRequest(BaseModel):
    query: str
    selected_tmdb_id: int | None = None


class ChatRequest(BaseModel):
    message: str
    job_id: int | None = None

