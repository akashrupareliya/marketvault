"""Official MCP SDK; read-only tools by default, no downloads or secrets exposed."""
import json
from mcp.server.fastmcp import FastMCP
from .service import MarketVault


def build_server(root=None):
    v=MarketVault(root);server=FastMCP('MarketVault')
    @server.tool()
    def list_providers()->list:
        """Capabilities and limitations. Does not access a remote provider."""
        return v.providers()
    @server.tool()
    def check_data_coverage(symbol:str)->list:
        """Read cached coverage and provenance. Never download automatically."""
        return v.coverage(symbol)
    @server.tool()
    def get_dataset_sample(dataset:str,limit:int=20)->dict:
        """Return at most 100 rows from a validated local dataset handle."""
        frame=v.store.query(dataset,limit=max(1,min(limit,100)))
        return dict(rows=json.loads(frame.to_json(orient='records',date_format='iso')),source='local immutable snapshot')
    @server.tool()
    def get_range_plan(plan_id:str)->dict:
        """Read a previously computed RangeForge acquisition envelope by handle."""
        return v.load_plan(plan_id)
    @server.tool()
    def get_historical_option_chain(dataset:str,at:str,plan_id:str,require_delta:bool=False)->dict:
        """Only observed contracts known at the simulated clock. Missing Greeks stay missing."""
        return v.get_option_chain(dataset,at,plan_id,require_delta)
    return server
