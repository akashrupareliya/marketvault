"""Vercel deployment MUST retain All Deployments authentication."""
import os
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent/'runtime'))
from marketvault.api import create_app
app=create_app('/tmp/marketvault',remote=True,platform_protected=True)
