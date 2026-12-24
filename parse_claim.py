import os
from typing import Literal, Optional

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

load_dotenv()
MODEL = "gemini-3.5-flash"
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])


class ClaimQuery(BaseModel):
    age: Optional[int] = Field(description="Patient age in years")
    gender: Optional[Literal["male", "female", "other"]] = Field(description="Patient gender")
    procedure: Optional[str] = Field(description="Medical procedure or treatment")
    location: Optional[str] = Field(description="City where treatment happens")
    policy_duration_months: Optional[int] = Field(description="How long the policy has been active, in months")


SYSTEM_PROMPT = """You extract structured facts from health-insurance claim queries.
Use only facts stated in the query. If a detail is missing, return null. Never guess."""

query = "Is cataract surgery covered?"

response = client.models.generate_content(
    model=MODEL,
    contents=query,
    config=types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        temperature=0,
        response_mime_type="application/json",
        response_schema=ClaimQuery,
    ),
)

claim: ClaimQuery = response.parsed   # a real Python object, not a string
print(claim)
print(type(claim.age), claim.age)