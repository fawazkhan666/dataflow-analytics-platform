from pydantic import BaseModel


class LoginRequest(BaseModel):
    # Plain str: login must accept whatever address exists in the DB
    # (e.g. seeded demo users on reserved domains like .local).
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
