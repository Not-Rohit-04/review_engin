from pydantic import PostgresDsn,SecretStr
from pydantic_settings import BaseSettings,SettingsConfigDict

class Settings():
    database_url = SecretStr[PostgresDsn]
    
    model_config = SettingsConfigDict(
        env_file= ".env",
        extra= "ignore",
        
    )
    
settings = Settings()