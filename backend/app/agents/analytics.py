import logging
import re
import pandas as pd
import numpy as np
from sklearn.linear_model import LinearRegression
from typing import Dict, Any, List, Optional, Tuple

from app.agents.llm import call_gemini
from app.agents.state import AgentState

logger = logging.getLogger("app.agents.analytics")

class AnalyticsAgent:
    def parse_quarter(self, q_str: str) -> Optional[float]:
        """Convert a quarter string like '2023-Q1' into a continuous float for regression."""
        if not isinstance(q_str, str):
            return None
        m = re.search(r'(\d{4})[-_\s]*q(\d)', q_str, re.IGNORECASE)
        if m:
            year = int(m.group(1))
            quarter = int(m.group(2))
            return year + (quarter - 1) / 4.0
        return None

    def detect_time_column(self, df: pd.DataFrame) -> Optional[str]:
        """Detect date, datetime, or quarter columns."""
        for col in df.columns:
            # Check if name is time-like
            if any(term in col.lower() for term in ['quarter', 'date', 'month', 'year', 'time']):
                return col
            # Check if dtype is datetime
            if pd.api.types.is_datetime64_any_dtype(df[col]):
                return col
        return None

    def detect_numeric_columns(self, df: pd.DataFrame, exclude_cols: List[str]) -> List[str]:
        """Find columns that are numerical, excluding time-like columns."""
        numeric_cols = []
        for col in df.columns:
            if col in exclude_cols:
                continue
            if pd.api.types.is_numeric_dtype(df[col]):
                numeric_cols.append(col)
        return numeric_cols

    def perform_forecasting(self, df: pd.DataFrame, time_col: str, target_cols: List[str]) -> Dict[str, Any]:
        """
        Fits a linear regression model on target columns over time and predicts the next period.
        """
        forecasts = {}
        
        # Determine time sorting keys
        df_copy = df.copy()
        time_vals = df_copy[time_col]
        
        # Try parsing quarters
        parsed_times = time_vals.apply(self.parse_quarter)
        if parsed_times.notna().sum() > len(df) * 0.7:  # If most match quarter pattern
            df_copy['_time_index'] = parsed_times
        else:
            # Try parsing datetime
            try:
                df_copy['_time_index'] = pd.to_datetime(df_copy[time_col]).apply(lambda x: x.timestamp())
            except Exception:
                # Fallback to row index
                df_copy['_time_index'] = np.arange(len(df_copy))

        # Sort values chronologically
        df_copy = df_copy.dropna(subset=['_time_index']).sort_values('_time_index')
        
        if len(df_copy) < 2:
            return {"error": "Not enough data points to forecast (minimum 2 needed)."}

        # Perform regression for each target column
        for col in target_cols:
            X = df_copy[['_time_index']].values
            y = df_copy[col].values
            
            # Filter NaNs
            valid_mask = ~pd.isna(y)
            X_clean = X[valid_mask]
            y_clean = y[valid_mask]
            
            if len(y_clean) < 2:
                continue
                
            model = LinearRegression()
            model.fit(X_clean, y_clean)
            
            # Predict the next index
            # Find current spacing, or default to 0.25 (1 quarter)
            if len(X_clean) >= 2:
                spacing = X_clean[-1][0] - X_clean[-2][0]
            else:
                spacing = 0.25
                
            next_time = X_clean[-1][0] + spacing
            predicted_val = float(model.predict([[next_time]])[0])
            slope = float(model.coef_[0])
            intercept = float(model.intercept_)
            
            # Calculate average historical value
            avg_val = float(y_clean.mean())
            
            # Reconstruct string representation for the forecasted period
            next_time_str = "Next Period"
            if 'quarter' in time_col.lower() or parsed_times.notna().sum() > len(df) * 0.7:
                # If quarter was 2025.75 (2025-Q4), next is 2026.0 (2026-Q1)
                year = int(next_time)
                quarter = int(round((next_time - year) * 4) + 1)
                if quarter > 4:
                    quarter = 1
                    year += 1
                next_time_str = f"{year}-Q{quarter}"
            elif pd.api.types.is_datetime64_any_dtype(df[time_col]):
                # Add spacing to max timestamp
                max_date = pd.to_datetime(df[time_col]).max()
                # Guess offset based on difference between last two
                if len(df) >= 2:
                    delta = pd.to_datetime(df_copy[time_col].iloc[-1]) - pd.to_datetime(df_copy[time_col].iloc[-2])
                else:
                    delta = pd.Timedelta(days=30)
                next_time_str = (max_date + delta).strftime('%Y-%m-%d')

            # Determine trend direction
            trend = "stable"
            if slope > 0.01 * avg_val:
                trend = "upward"
            elif slope < -0.01 * avg_val:
                trend = "downward"

            forecasts[col] = {
                "historical_avg": avg_val,
                "slope": slope,
                "predicted_period": next_time_str,
                "predicted_value": max(0.0, predicted_val),  # Avoid negative sales
                "trend": trend,
                "r_squared": float(model.score(X, y))
            }
            
        return forecasts

    def analyze(self, state: AgentState) -> Tuple[str, Dict[str, Any]]:
        """
        Analyze the query results, perform trend calculations/forecasting,
        and generate a textual summary via Gemini.
        """
        results = state["query_results"]
        if not results:
            return "No query results to analyze.", {}

        df = pd.DataFrame(results)
        
        # Check if user query contains forecasting keywords
        user_query = state["user_query"].lower()
        requires_forecast = any(term in user_query for term in ['predict', 'forecast', 'future', 'trend', 'next quarter', 'sales prediction'])

        time_col = self.detect_time_column(df)
        numeric_cols = self.detect_numeric_columns(df, [time_col] if time_col else [])
        
        forecast_results = {}
        forecast_summary_section = ""
        
        if requires_forecast and time_col and numeric_cols:
            logger.info(f"Forecasting requested. Time column: '{time_col}', Numeric columns: {numeric_cols}")
            forecast_results = self.perform_forecasting(df, time_col, numeric_cols)
            if "error" not in forecast_results:
                forecast_summary_section = "\n\n### Mathematical Forecasting Results:\n"
                for col, f_data in forecast_results.items():
                    forecast_summary_section += (
                        f"- **{col}**: Historical average: {f_data['historical_avg']:.2f}. "
                        f"Trend: {f_data['trend']}. "
                        f"Predicted value for **{f_data['predicted_period']}**: **{f_data['predicted_value']:.2f}** "
                        f"(R² score: {f_data['r_squared']:.4f})\n"
                    )
            else:
                forecast_summary_section = f"\n\n### Forecasting Error: {forecast_results['error']}"

        # Generate descriptive statistics
        stats_desc = df.describe(include='all').to_string()
        
        # Build prompt for Gemini to write the analysis
        system_instruction = (
            "You are an expert senior data analyst.\n"
            "Summarize the database query results clearly and professionally.\n"
            "Highlight key trends, top performers, anomalies, and if forecasting metrics are provided, explain them in plain language.\n"
            "Structure your output in clean Markdown with headings, bullet points, and key takeaways."
        )

        prompt = (
            f"User Question: \"{state['user_query']}\"\n"
            f"Executed SQL: `{state['generated_sql']}`\n\n"
            f"Query Results (first 100 rows):\n{df.head(100).to_markdown(index=False)}\n\n"
            f"Data Summary Statistics:\n{stats_desc}"
            f"{forecast_summary_section}\n\n"
            f"Please write a comprehensive, professional analytical report."
        )

        logger.info("Generating analytical report via Gemini...")
        analysis_text = call_gemini(prompt, system_instruction=system_instruction)
        return analysis_text, {"forecast": forecast_results, "time_col": time_col, "numeric_cols": numeric_cols}

    def execute_node(self, state: AgentState) -> AgentState:
        """LangGraph node execution function."""
        analysis_text, analysis_metadata = self.analyze(state)
        state["analysis_result"] = analysis_text
        # We can store the analytics metadata in state or pass it to visualization.
        # Let's save it temporarily in state under a custom key if needed,
        # but the state type is fixed. Let's append to analysis_result or store in plotly_spec if needed.
        # Actually, let's keep it in the python memory or state.
        # To be safe, we can serialize the metadata or store it in state if we want,
        # but state contains all the info we need since the visualization agent can inspect the state too.
        return state
