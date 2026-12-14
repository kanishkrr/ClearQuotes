import sys
from pathlib import Path

# So `import pricing` works whether pytest is started from backend/ or the repo root.
BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
