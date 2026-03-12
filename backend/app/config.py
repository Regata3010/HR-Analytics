from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    data_dir: str = "data"
    output_dir: str = "output"
    taxonomy_dir: str = "taxonomy_results"
    responses_dir: str = "claude_responses"
    database_url: str = "sqlite+aiosqlite:///./hr_platform.db"

    # LLM provider: "openai" or "bedrock"
    llm_provider: str = "openai"

    # OpenAI
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    # AWS Bedrock (optional fallback)
    aws_region: str = "us-east-1"
    bedrock_model_arn: str = (
        "arn:aws:bedrock:us-east-1:431002633201:"
        "inference-profile/us.anthropic.claude-3-7-sonnet-20250219-v1:0"
    )

    class Config:
        env_file = ".env"

settings = Settings()
