import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


def pytest_addoption(parser):
    parser.addoption("--model", default=None, help="hand spec YAML for the regression gate (default: human spec)")
