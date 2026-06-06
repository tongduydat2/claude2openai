import sqlite3
import threading
import os
import logging
from typing import Dict, List, Any
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

DB_PATH = os.path.join(os.getcwd(), "data", "usage.db")
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

# Use a global lock to serialize writes to SQLite
_db_lock = threading.Lock()

def get_connection():
    # check_same_thread=False allows sharing connection across threads safely IF we use locks for writes
    return sqlite3.connect(DB_PATH, check_same_thread=False)

def init_db():
    try:
        with _db_lock:
            with get_connection() as conn:
                conn.execute('''
                    CREATE TABLE IF NOT EXISTS token_usage (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                        model TEXT,
                        input_tokens INTEGER,
                        output_tokens INTEGER
                    )
                ''')
                # Index for faster time-based queries
                conn.execute('CREATE INDEX IF NOT EXISTS idx_timestamp ON token_usage(timestamp)')
                conn.commit()
    except Exception as e:
        logger.error(f"Failed to initialize usage database: {e}")

# Initialize immediately
init_db()

def log_usage(model: str, input_tokens: int, output_tokens: int):
    """Log token usage to the database."""
    if not model or (input_tokens == 0 and output_tokens == 0):
        return

    try:
        with _db_lock:
            with get_connection() as conn:
                conn.execute(
                    "INSERT INTO token_usage (model, input_tokens, output_tokens) VALUES (?, ?, ?)",
                    (model, input_tokens, output_tokens)
                )
                conn.commit()
    except Exception as e:
        logger.error(f"Failed to log token usage: {e}")

def get_usage_stats(timeframe: str = "day") -> Dict[str, Any]:
    """
    Get aggregated token usage statistics.
    timeframe: 'hour', 'day', 'week', 'month'
    """
    try:
        # Determine the datetime modifier based on timeframe
        # We'll fetch data for the recent periods
        time_modifier = "-24 hours"
        group_format = "%Y-%m-%d %H:00"
        
        if timeframe == "hour":
            time_modifier = "-24 hours"
            group_format = "%Y-%m-%d %H:00"
        elif timeframe == "day":
            time_modifier = "-30 days"
            group_format = "%Y-%m-%d"
        elif timeframe == "week":
            # SQLite doesn't have a direct 'start of week' format that matches ISO perfectly,
            # but we can group by year-week
            time_modifier = "-12 weeks"
            group_format = "%Y-%W"
        elif timeframe == "month":
            time_modifier = "-12 months"
            group_format = "%Y-%m"

        query = f'''
            SELECT 
                strftime(?, timestamp, 'localtime') as period,
                model,
                SUM(input_tokens + output_tokens) as total_tokens,
                SUM(input_tokens) as in_tokens,
                SUM(output_tokens) as out_tokens,
                COUNT(id) as request_count
            FROM token_usage
            WHERE timestamp >= datetime('now', ?)
            GROUP BY period, model
            ORDER BY period ASC
        '''
        
        with get_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(query, (group_format, time_modifier))
            rows = cursor.fetchall()
            
        # Format the data for Chart.js
        periods = []
        datasets_map = {}
        
        for row in rows:
            period = row['period']
            model = row['model']
            total = row['total_tokens']
            in_t = row['in_tokens'] or 0
            out_t = row['out_tokens'] or 0
            reqs = row['request_count'] or 0
            
            if period not in periods:
                periods.append(period)
                
            if model not in datasets_map:
                datasets_map[model] = {}
                
            datasets_map[model][period] = {
                "total": total,
                "in_tokens": in_t,
                "out_tokens": out_t,
                "requests": reqs
            }
            
        # Build the final datasets array
        datasets = []
        for model, period_data in datasets_map.items():
            data_total = []
            data_in = []
            data_out = []
            data_reqs = []
            
            for p in periods:
                pd = period_data.get(p, {"total": 0, "in_tokens": 0, "out_tokens": 0, "requests": 0})
                data_total.append(pd["total"])
                data_in.append(pd["in_tokens"])
                data_out.append(pd["out_tokens"])
                data_reqs.append(pd["requests"])
            
            datasets.append({
                "label": model,
                "data": data_total,
                "in_tokens": data_in,
                "out_tokens": data_out,
                "requests": data_reqs,
                "borderWidth": 2,
                "tension": 0.3,
                "fill": True
            })
            
        return {
            "labels": periods,
            "datasets": datasets
        }
            
    except Exception as e:
        logger.error(f"Failed to fetch usage stats: {e}")
        return {"labels": [], "datasets": []}
