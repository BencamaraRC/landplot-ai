from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    mapbox_access_token: str = ""

    # UK centre coordinates (roughly Birmingham)
    uk_centre_lat: float = 52.4862
    uk_centre_lng: float = -1.8904
    default_zoom: int = 6

    # Scoring weights (group max points)
    score_max_traffic: int = 25
    score_max_visibility: int = 15
    score_max_parcel: int = 20
    score_max_grid: int = 15
    score_max_commercial: int = 10
    score_max_planning: int = 15

    # Database
    database_path: str = "data/roadside.db"

    # Pipeline — DfT
    dft_min_daily_vehicles: int = 6000
    dft_aadf_year: int = 2023
    dft_rate_limit_per_min: int = 60

    # Pipeline — scraping
    scraping_enabled: bool = True
    rightmove_enabled: bool = True
    plotfinder_enabled: bool = True
    scrape_max_searches: int = 50
    scrape_delay_seconds: float = 3.0

    # Pipeline — enrichment
    planning_api_rate_per_sec: float = 2.0
    enrichment_batch_size: int = 500

    # Data source toggle
    use_real_data: bool = True

    model_config = {"env_file": ".env"}


settings = Settings()
