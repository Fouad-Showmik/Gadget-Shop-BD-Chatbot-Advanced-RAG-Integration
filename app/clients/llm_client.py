from openai import OpenAI

from app.core.config import settings


class LLMClient:

    def __init__(self):

        self.client = OpenAI(api_key=settings.openai_api_key)

    def stream_response(self, messages):

        stream = self.client.responses.create(
            model=settings.openai_model, input=messages, stream=True
        )

        for event in stream:

            if event.type == "response.output_text.delta":

                yield event.delta


llm_client = LLMClient()
