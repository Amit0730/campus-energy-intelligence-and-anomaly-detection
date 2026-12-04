"""DuckDB + Parquet Analytical Store for Fast Columnar Historical Queries."""

from pathlib import Path
from typing import Any, Dict, List, Optional
import duckdb
import pandas as pd

from backend.config import LEGACY_WEBAPP_DIR, get_settings


class AnalyticsStore:
    """Materializes historical CSVs to Parquet and runs fast DuckDB SQL aggregations."""

    def __init__(self):
        self.settings = get_settings()
        self.synthetic_parquet = self.settings.parquet_dir / "synthetic_telemetry.parquet"
        self.bdg2_parquet = self.settings.parquet_dir / "bdg2_fox_telemetry.parquet"
        self.bdg2_solar_parquet = self.settings.parquet_dir / "bdg2_bobcat_solar.parquet"
        self.predictions_parquet = self.settings.parquet_dir / "synthetic_test_predictions.parquet"

    def ensure_materialized(self) -> Dict[str, bool]:
        """Convert preserved CSV/GZ datasets into columnar Parquet if not yet cached."""
        status: Dict[str, bool] = {}
        raw_csv = LEGACY_WEBAPP_DIR / "data" / "raw_campus_energy_data.csv"
        if raw_csv.exists() and not self.synthetic_parquet.exists():
            df = pd.read_csv(raw_csv, parse_dates=["timestamp"])
            df.to_parquet(self.synthetic_parquet, index=False)
        status["synthetic_parquet"] = self.synthetic_parquet.exists()

        test_csv = LEGACY_WEBAPP_DIR / "data" / "test_predictions_with_anomalies.csv"
        if test_csv.exists() and not self.predictions_parquet.exists():
            tdf = pd.read_csv(test_csv, parse_dates=["timestamp"])
            tdf.to_parquet(self.predictions_parquet, index=False)
        status["predictions_parquet"] = self.predictions_parquet.exists()

        bdg2_csv = LEGACY_WEBAPP_DIR / "data" / "bdg2" / "bdg2_campus_hourly.csv.gz"
        if bdg2_csv.exists() and not self.bdg2_parquet.exists():
            bdf = pd.read_csv(bdg2_csv, parse_dates=["timestamp"])
            bdf.to_parquet(self.bdg2_parquet, index=False)
        status["bdg2_parquet"] = self.bdg2_parquet.exists()

        solar_csv = LEGACY_WEBAPP_DIR / "data" / "bdg2" / "bdg2_solar_sample.csv.gz"
        if solar_csv.exists() and not self.bdg2_solar_parquet.exists():
            sdf = pd.read_csv(solar_csv, parse_dates=["timestamp"])
            sdf.to_parquet(self.bdg2_solar_parquet, index=False)
        status["bdg2_solar_parquet"] = self.bdg2_solar_parquet.exists()
        return status

    def _connect(self) -> duckdb.DuckDBPyConnection:
        return duckdb.connect(str(self.settings.duckdb_path))

    def query_daily_summary(
        self,
        dataset: str = "synthetic",
        building_id: Optional[str] = None,
        days: int = 30,
    ) -> List[Dict[str, Any]]:
        self.ensure_materialized()
        target = self.bdg2_parquet if dataset == "bdg2" else self.synthetic_parquet
        if not target.exists():
            return []
        where_clauses = []
        params: List[Any] = []
        if building_id and building_id != "all":
            where_clauses.append("building_id = ?")
            params.append(building_id)
        where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

        solar_expr = "SUM(solar_generation_kwh)" if dataset != "bdg2" else "0.0"
        solar_count = (
            "COUNT(DISTINCT (building_id, timestamp)) FILTER (WHERE solar_generation_kwh IS NOT NULL)"
            if dataset != "bdg2" else "0"
        )
        net_expr = "SUM(net_grid_kwh)" if dataset != "bdg2" else "SUM(total_power_kwh)"
        cost_expr = "SUM(net_energy_cost_inr)" if dataset != "bdg2" else "0.0"
        co2_expr = "SUM(net_co2_kg)" if dataset != "bdg2" else "SUM(total_power_kwh) * 0.45"

        sql = f"""
            WITH filtered AS (
                SELECT * FROM read_parquet('{target.as_posix()}')
                {where_sql}
            ),
            bounds AS (
                SELECT DATE_TRUNC('day', MAX(timestamp)) - INTERVAL '{int(max(1, min(days, 730))) - 1} days' AS min_ts FROM filtered
            )
            SELECT
                DATE_TRUNC('day', timestamp)::DATE::VARCHAR AS day,
                COUNT(DISTINCT (building_id, timestamp))
                    FILTER (WHERE total_power_kwh IS NOT NULL) AS usage_readings,
                {solar_count} AS solar_readings,
                ROUND(SUM(total_power_kwh), 2) AS gross_kwh,
                ROUND({solar_expr}, 2) AS solar_kwh,
                ROUND({net_expr}, 2) AS net_grid_kwh,
                ROUND({cost_expr}, 2) AS net_cost_inr,
                ROUND({co2_expr}, 2) AS net_co2_kg,
                ROUND(AVG(temperature_c), 2) AS avg_temp_c
            FROM filtered, bounds
            WHERE timestamp >= bounds.min_ts
            GROUP BY 1
            ORDER BY 1 ASC
        """
        with self._connect() as conn:
            df = conn.execute(sql, params).fetchdf()
        return df.to_dict(orient="records")

    def query_building_kpis(self, dataset: str = "synthetic") -> List[Dict[str, Any]]:
        self.ensure_materialized()
        target = self.bdg2_parquet if dataset == "bdg2" else self.synthetic_parquet
        if not target.exists():
            return []
        extra = (
            "ROUND(SUM(solar_generation_kwh), 1) AS total_solar_kwh, ROUND(AVG(power_factor), 3) AS avg_pf, SUM(is_anomaly) AS labeled_anomalies,"
            if dataset != "bdg2"
            else "0.0 AS total_solar_kwh, 0.95 AS avg_pf, 0 AS labeled_anomalies,"
        )
        sql = f"""
            SELECT
                building_id,
                ANY_VALUE(building_type) AS building_type,
                ANY_VALUE(area_sqm) AS area_sqm,
                COUNT(*) AS records,
                ROUND(SUM(total_power_kwh), 1) AS total_kwh,
                ROUND(AVG(total_power_kwh), 2) AS avg_kwh,
                ROUND(MAX(total_power_kwh), 2) AS peak_kwh,
                {extra}
                ROUND((SUM(total_power_kwh) / (COUNT(*) / 8760.0)) / ANY_VALUE(area_sqm), 1) AS eui_kwh_m2_yr
            FROM read_parquet('{target.as_posix()}')
            GROUP BY building_id
            ORDER BY total_kwh DESC
        """
        with self._connect() as conn:
            df = conn.execute(sql).fetchdf()
        return df.to_dict(orient="records")

    def query_hourly_slice(
        self,
        dataset: str = "synthetic",
        building_id: Optional[str] = None,
        limit: int = 168,
    ) -> List[Dict[str, Any]]:
        self.ensure_materialized()
        target = self.bdg2_parquet if dataset == "bdg2" else self.synthetic_parquet
        if not target.exists():
            return []
        where_sql = "WHERE building_id = ?" if building_id and building_id != "all" else ""
        params = [building_id] if where_sql else []
        sql = f"""
            SELECT *
            FROM read_parquet('{target.as_posix()}')
            {where_sql}
            ORDER BY timestamp DESC
            LIMIT {int(max(1, min(limit, 5000)))}
        """
        with self._connect() as conn:
            df = conn.execute(sql, params).fetchdf()
        if "timestamp" in df.columns:
            df["timestamp"] = df["timestamp"].astype(str)
        return df.iloc[::-1].to_dict(orient="records")
