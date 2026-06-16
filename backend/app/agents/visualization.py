import logging
import json
import pandas as pd
from typing import Dict, Any, List

from app.agents.llm import call_gemini
from app.agents.state import AgentState

logger = logging.getLogger("app.agents.visualization")

class VisualizationAgent:
    def generate_plotly_spec(self, state: AgentState) -> str:
        """
        Generate a Plotly JSON specification based on query results and analysis.
        Uses JSON mode in Gemini to guarantee a parsable schema.
        """
        results = state["query_results"]
        if not results:
            # Fallback empty chart spec
            return json.dumps({"data": [], "layout": {"title": "No data available"}})
            
        df = pd.DataFrame(results)
        
        # Build context from analysis
        analysis_summary = state.get("analysis_result", "")
        user_query = state["user_query"]
        
        system_instruction = (
            "You are an expert data visualization specialist.\n"
            "Create an interactive Plotly chart specification in JSON format.\n"
            "The JSON must have exactly two root keys: 'data' (a list of Plotly traces) and 'layout' (a Plotly layout configuration).\n"
            "Use premium colors, styling, and clear labels. If the analysis contains a prediction or forecast, represent it in the chart with a dashed line, separate trace, or marked point, indicating it is a forecast.\n"
            "Ensure the layout is responsive and styled nicely for a dark-mode dashboard (e.g., dark background '#1e293b', clean gridlines, contrasting colors like vibrant cyan, violet, and orange for predictions).\n"
            "Return ONLY the raw JSON string matching the Plotly schema. No markdown formatting ticks."
        )

        prompt = (
            f"User Question: \"{user_query}\"\n"
            f"Query Results Data:\n{df.head(100).to_json(orient='records')}\n\n"
            f"Analytical Context & Forecasts:\n{analysis_summary}\n\n"
            "Generate the Plotly JSON specification."
        )

        logger.info("Generating Plotly JSON specification via Gemini...")
        try:
            # Call with json_mode=True
            plotly_json = call_gemini(prompt, system_instruction=system_instruction, json_mode=True)
            
            # Basic validation
            spec = json.loads(plotly_json)
            if "data" not in spec or "layout" not in spec:
                raise ValueError("JSON missing 'data' or 'layout' keys.")
                
            # Inject dark-mode styling override if not present
            if "paper_bgcolor" not in spec["layout"]:
                spec["layout"]["paper_bgcolor"] = "rgba(0,0,0,0)"
            if "plot_bgcolor" not in spec["layout"]:
                spec["layout"]["plot_bgcolor"] = "rgba(0,0,0,0)"
            if "font" not in spec["layout"]:
                spec["layout"]["font"] = {"color": "#f8fafc"}
            
            # Return validated string
            return json.dumps(spec)
        except Exception as e:
            logger.warning(f"Failed to generate Plotly spec: {e}. Falling back to simple default bar chart...")
            # Fallback basic trace
            try:
                cols = list(df.columns)
                x_col = cols[1] if len(cols) > 1 else cols[0]
                y_col = cols[2] if len(cols) > 2 else (cols[1] if len(cols) > 1 else cols[0])
                
                fallback_spec = {
                    "data": [{
                        "x": df[x_col].tolist(),
                        "y": df[y_col].tolist(),
                        "type": "bar",
                        "marker": {"color": "#3b82f6"}
                    }],
                    "layout": {
                        "title": f"{y_col.replace('_', ' ').title()} by {x_col.replace('_', ' ').title()}",
                        "paper_bgcolor": "rgba(0,0,0,0)",
                        "plot_bgcolor": "rgba(0,0,0,0)",
                        "font": {"color": "#f8fafc"},
                        "xaxis": {"title": x_col.replace('_', ' ').title()},
                        "yaxis": {"title": y_col.replace('_', ' ').title()}
                    }
                }
                return json.dumps(fallback_spec)
            except Exception as ex:
                return json.dumps({"data": [], "layout": {"title": "Error generating chart"}})

    def execute_node(self, state: AgentState) -> AgentState:
        """LangGraph node execution function."""
        state["plotly_spec"] = self.generate_plotly_spec(state)
        return state
