from pathlib import Path

from pydantic import BaseModel
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    YamlConfigSettingsSource,
)


class ServerSettings(BaseModel):
    host: str
    port: int
    reload: bool


class GraphDbSettings(BaseModel):
    base_url: str
    repository: str
    timeout: int


class SchemaPaths(BaseModel):
    ontology: Path
    consistency_shapes: Path
    completeness_shapes: Path
    identity_rules: Path
    queries: Path
    uploads: Path


class ModelSettings(BaseModel):
    extractor: str
    judge: str
    pdf_slice_pages: int
    pdf_reads_kept_in_context: int


class PhoenixSettings(BaseModel):
    enabled: bool
    endpoint: str
    project_name: str


class Settings(BaseSettings):
    """Values live in config.yaml; .env and the environment override it."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        yaml_file="config.yaml",
        extra="ignore",
    )

    server: ServerSettings
    graphdb: GraphDbSettings
    paths: SchemaPaths
    models: ModelSettings
    phoenix: PhoenixSettings

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # Environment before YAML, so compose can point the app at other containers.
        return (init_settings, env_settings, dotenv_settings,
                YamlConfigSettingsSource(settings_cls))
