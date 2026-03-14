"""UK road classification reference data."""

ROAD_CLASSIFICATIONS = {
    "A": {
        "description": "Major trunk roads",
        "typical_daily_vehicles": (8000, 40000),
        "speed_limit_range": (30, 70),
    },
    "B": {
        "description": "Secondary roads",
        "typical_daily_vehicles": (3000, 12000),
        "speed_limit_range": (30, 60),
    },
    "motorway_junction": {
        "description": "Land near motorway junctions (accessed via A/B road)",
        "typical_daily_vehicles": (15000, 80000),
        "speed_limit_range": (30, 50),
    },
}

UK_REGIONS = [
    "South East",
    "South West",
    "East of England",
    "East Midlands",
    "West Midlands",
    "North West",
    "North East",
    "Yorkshire and the Humber",
    "London",
    "Wales",
    "Scotland",
]
