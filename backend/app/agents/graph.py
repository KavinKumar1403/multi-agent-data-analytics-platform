import logging
from langgraph.graph import StateGraph, END

from app.agents.state import AgentState
from app.agents.sql_agent import SQLAgent
from app.agents.analytics import AnalyticsAgent
from app.agents.visualization import VisualizationAgent
from app.agents.report import ReportAgent
from app.database import engine

logger = logging.getLogger("app.agents.graph")

# Instantiate agents
sql_agent = SQLAgent(engine)
analytics_agent = AnalyticsAgent()
vis_agent = VisualizationAgent()
report_agent = ReportAgent()

# Define node wrappers
def sql_node(state: AgentState) -> AgentState:
    logger.info("Executing node: sql_node")
    return sql_agent.execute_node(state)

def analytics_node(state: AgentState) -> AgentState:
    logger.info("Executing node: analytics_node")
    return analytics_agent.execute_node(state)

def visualization_node(state: AgentState) -> AgentState:
    logger.info("Executing node: visualization_node")
    return vis_agent.execute_node(state)

def report_node(state: AgentState) -> AgentState:
    logger.info("Executing node: report_node")
    return report_agent.execute_node(state)

# Define routing logic
def sql_router(state: AgentState) -> str:
    if state["sql_valid"]:
        logger.info("SQL Validated. Routing to analytics.")
        return "analytics"
    elif state.get("retry_count", 0) < 3:
        logger.info(f"SQL execution failed. Retrying... Attempt {state.get('retry_count', 0)}")
        return "sql_generation"
    else:
        logger.warning("SQL execution failed. Max retries exceeded. Exiting graph.")
        return END

# Build Graph
workflow = StateGraph(AgentState)

# Add Nodes
workflow.add_node("sql_generation", sql_node)
workflow.add_node("analytics", analytics_node)
workflow.add_node("visualization", visualization_node)
workflow.add_node("report", report_node)

# Set Entry Point
workflow.set_entry_point("sql_generation")

# Add Conditional Edges
workflow.add_conditional_edges(
    "sql_generation",
    sql_router,
    {
        "analytics": "analytics",
        "sql_generation": "sql_generation",
        END: END
    }
)

# Add standard transitions
workflow.add_edge("analytics", "visualization")
workflow.add_edge("visualization", "report")
workflow.add_edge("report", END)

# Compile the workflow graph
app_graph = workflow.compile()
logger.info("LangGraph workflow compiled successfully.")
