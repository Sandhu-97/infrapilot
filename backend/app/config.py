from pydantic_settings import BaseSettings, SettingsConfigDict

ALLOWED_INSTANCE_TYPES = ("t3.micro", "t3.small")
INSTANCE_COUNT_MIN = 1
INSTANCE_COUNT_MAX = 5
VOLUME_GB_MIN = 8
VOLUME_GB_MAX = 16


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    aws_region: str
    vpc_id: str
    subnet_id: str
    state_dir: str = "/data/tfstate"
    key_pair_name: str
    ssh_private_key: str
    ssh_user: str = "ubuntu"
    ansible_playbook_dir: str = "/app/ansible"
    database_url: str = "sqlite+pysqlite:////data/infrapilot.db"
    web_origin: str = "http://localhost:3000"
    terraform_dir: str = "/app/terraform"
