"""
Trad-O CLI - Command line interface for the Trad-O trading framework.
"""

import sys
from pathlib import Path

__version__ = "0.1.0"

# Setup paths for importing Trad-O modules
_PROJECT_ROOT = Path(__file__).parent.parent
_STRATEGY_TRADER_ROOT = _PROJECT_ROOT / "Trad-loop" / "StrategyTrader"
_OPTIMUS_ROOT = _PROJECT_ROOT / "Optimus"

for _path in [str(_STRATEGY_TRADER_ROOT), str(_OPTIMUS_ROOT)]:
    if _path not in sys.path:
        sys.path.insert(0, _path)
