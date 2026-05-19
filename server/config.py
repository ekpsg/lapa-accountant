import json
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    # Server
    mcp_server_secret: str = Field(default="dev-secret", alias="MCP_SERVER_SECRET")
    port: int = Field(default=8000, alias="PORT")

    # Wave
    wave_api_token: str = Field(default="", alias="WAVE_API_TOKEN")
    wave_business_ids: str = Field(default="", alias="WAVE_BUSINESS_IDS")

    # Google
    google_service_account_json: str = Field(default="", alias="GOOGLE_SERVICE_ACCOUNT_JSON")
    sheets_cap_table_ids: str = Field(default="", alias="SHEETS_CAP_TABLE_IDS")
    sheets_fee_tracking_id: str = Field(default="", alias="SHEETS_FEE_TRACKING_ID")
    drive_entity_folder_ids: str = Field(default="", alias="DRIVE_ENTITY_FOLDER_IDS")
    drive_mgmt_folder_id: str = Field(default="", alias="DRIVE_MGMT_FOLDER_ID")

    model_config = {"env_file": ".env", "populate_by_name": True}

    def wave_business_id_list(self) -> list[str]:
        return [b.strip() for b in self.wave_business_ids.split(",") if b.strip()]

    def sheets_cap_table_id_list(self) -> list[str]:
        return [s.strip() for s in self.sheets_cap_table_ids.split(",") if s.strip()]

    def drive_entity_folder_id_list(self) -> list[str]:
        return [f.strip() for f in self.drive_entity_folder_ids.split(",") if f.strip()]

    def google_service_account_info(self) -> dict:
        if not self.google_service_account_json:
            return {}
        return json.loads(self.google_service_account_json)


settings = Settings()
