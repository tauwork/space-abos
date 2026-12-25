from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "mysql+pymysql://abos:abos_dev_only@127.0.0.1:3306/space_abos?charset=utf8mb4"
    jwt_secret: str = "dev-only-change-me"
    jwt_expire_minutes: int = 720
    upload_dir: str = "uploads"
    dev_auth: bool = True
    wechat_appid: str = "wx4ee6a3b3a2e2606a"
    wechat_secret: str = ""
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""

    class Config:
        env_file = Path(__file__).resolve().parents[1] / ".env"
        extra = "ignore"


settings = Settings()
