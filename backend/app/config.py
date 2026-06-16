import os
from dotenv import load_dotenv

# Load .env file
load_dotenv(dotenv_path=os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))

class Settings:
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    DATABASE_URL: str = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/multiagent")
    SQLITE_URL: str = os.getenv("SQLITE_URL", "sqlite:///./platform.db")
    JWT_SECRET: str = os.getenv("JWT_SECRET", "44efd9e79430c44a2df85e13d11b8180c43029f6deeb35bdcfc978b273a0de1c")
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
    
settings = Settings()
