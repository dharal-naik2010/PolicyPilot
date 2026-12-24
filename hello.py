import os
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()                                   # reads .env into environment variables
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])   # like creating a URLSession

response = client.models.generate_content(
    model="gemini-3.5-flash",
    contents="In one sentence, what does a 'waiting period' mean in health insurance?",
    config=types.GenerateContentConfig(temperature=0.2),
)
print(response.text)            # the model's answer
print(response.usage_metadata)  # token accounting: we'll dissect this next