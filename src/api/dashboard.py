from fastapi import APIRouter, Query
from fastapi.responses import HTMLResponse
import os
import json
import logging
from src.utils.usage_tracker import get_usage_stats
from src.core.config import Config

logger = logging.getLogger(__name__)

router = APIRouter(tags=["dashboard"])

# Determine template path relative to this file
TEMPLATE_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates", "dashboard.html")

@router.get("/dashboard", response_class=HTMLResponse)
async def get_dashboard():
    """Serves the dashboard HTML interface."""
    try:
        with open(TEMPLATE_PATH, "r", encoding="utf-8") as f:
            html_content = f.read()
        return HTMLResponse(content=html_content)
    except Exception as e:
        logger.error(f"Failed to load dashboard template: {e}")
        return HTMLResponse(content="<h1>Error loading dashboard</h1><p>Template not found.</p>", status_code=500)

@router.get("/api/usage_stats")
async def api_usage_stats(timeframe: str = Query("day", description="Timeframe: hour, day, week, month")):
    """Returns JSON statistics for token usage."""
    if timeframe not in ["hour", "day", "week", "month"]:
        timeframe = "day"
        
    stats = get_usage_stats(timeframe)
    config = Config()
    stats["mappings"] = config.model_map
    stats["default_model"] = config.default_model
    
    # Load pricing
    pricing_dict = {}
    pricing_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "openai_gpt_model_pricing.json")
    try:
        if os.path.exists(pricing_path):
            with open(pricing_path, "r", encoding="utf-8") as f:
                pricing_data = json.load(f)
                for model_info in pricing_data.get("models", []):
                    pricing_dict[model_info["id"]] = {
                        "in": model_info.get("input_usd_per_1m", 0),
                        "out": model_info.get("output_usd_per_1m", 0)
                    }
    except Exception as e:
        logger.error(f"Failed to load pricing JSON: {e}")

    if not pricing_dict:
        pricing_dict = {
            "gpt-4o": {"in": 2.5, "out": 10.0},
            "gpt-4o-mini": {"in": 0.15, "out": 0.6}
        }

    stats["pricing"] = pricing_dict
    stats["native_openai_models"] = sorted(pricing_dict.keys())

    return stats
