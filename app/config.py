"""All settings come from environment variables / .env (see .env.example)."""
from functools import lru_cache

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", populate_by_name=True)

    mongo_url: str = Field("mongomock://localhost", validation_alias=AliasChoices("MONGO_URL", "MONGO_URI"))
    mongo_db: str = "trustledger"
    jwt_secret: str = "dev-only-secret-change-me"
    jwt_minutes: int = 12 * 60
    production_mode: bool = False
    secure_cookies: bool = False
    enforce_origin: bool = False
    login_attempt_limit: int = Field(10, ge=1, le=100)
    signing_encryption_secret: str = ""

    def validate_deployment(self) -> None:
        if self.production_mode:
            if self.mongo_url.startswith("mongomock://"):
                raise RuntimeError("Production requires a persistent MongoDB connection")
            if len(self.jwt_secret) < 32 or self.jwt_secret == "dev-only-secret-change-me":
                raise RuntimeError("Production requires a strong JWT_SECRET")
            if not self.base_url.startswith("https://"):
                raise RuntimeError("Production requires an HTTPS BASE_URL")
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    # auto = Razorpay if both keys are set, otherwise the built-in demo gateway
    payment_mode: str = "auto"  # auto | razorpay | demo
    smtp_user: str = ""
    smtp_app_password: str = ""
    # empty = core only. twofa is left out by default so the demo login stays quick.
    features: str = "redflags,qr,dashboard,notify,myimpact,concerns,trust,signatures,thanks,voice,catalog,fairprice,aiprice,livewall,tracker,whatsapp,tax80g,savings,smartfund,fraudgraph,ngoindex,risk,aiauditor,emergency,offlinefield"
    spot_check_rate: float = 0.1      # share of closed cases picked for a random call/visit check
    auto_approve_max: int = 0         # e.g. 5000: low-risk needs under this are approved by the system (0 = off)
    auto_seed: bool = True
    demo_data: bool = True    # load 9 sample needs (incl. 2 planted frauds) if the DB has no needs yet
    demo_tools: bool = True
    # Where the demo is presented (default: RNSIT, Bengaluru). The "live delivery" demo need is placed
    # here so a photo/browser location taken at the venue is not flagged as far away.
    demo_site_lat: float = 12.9020
    demo_site_lng: float = 77.5186   # admin "Tamper demo" page that edits the DB directly; turn OFF for real use
    # The NGO's own details (used on 80G receipts, Form 10BD export and the rupee tracker map).
    # Defaults are SAMPLE values for the demo; see docs/04_MOCKS_AND_CONFIG.md.
    ngo_name: str = "TrustLedger Demo Foundation (sample)"
    ngo_address: str = "RNSIT Campus, Channasandra, Bengaluru 560098 (sample)"
    ngo_pan: str = "AAATT0000T"
    ngo_80g_reg_no: str = "AAATT0000TF20261 (sample)"
    ngo_80g_valid: str = "AY 2026-27 to AY 2030-31 (sample)"
    ngo_80g_date: str = "2026-04-01"
    tax_section_code: str = "Section 80G"   # code used in the yearly donation statement export
    ngo_lat: float = 12.9020
    ngo_lng: float = 77.5186
    # Rupee tracker roads: free OSRM routing (no key). "off" = straight dashed lines only.
    routing: str = "osrm"
    osrm_url: str = "https://router.project-osrm.org"
    # Live Wall (projector page): amount judges give from their phones, and an optional fixed need code
    wall_amount: int = 100
    # General Fund gifts waiting longer than this many days show red in the admin Today inbox
    fund_idle_days: int = 3
    wall_case: str = ""
    upload_dir: str = "uploads"
    # where uploaded photos/bills are kept: auto = in MongoDB when a real database is used, else the folder
    file_store: str = "auto"   # auto | db | disk
    base_url: str = "http://localhost:8000"
    # Optional "Ask Gemini for a second opinion" on prices (aiprice add-on). Free Google AI Studio key.
    # No key = the button is not shown and nothing else changes.
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash-lite"   # free tier incl. Google Search grounding (500/day)
    gemini_search: bool = True                    # ground the answer in Google Search results

    @property
    def feature_list(self) -> list[str]:
        return [f.strip() for f in self.features.split(",") if f.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
