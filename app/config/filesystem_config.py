
from pathlib import Path

# Project root: AI-Agent-Lab/
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Only this directory is accessible through the File System Manager.
WORKSPACE_ROOT = PROJECT_ROOT / "workspace"

# Initial security limits.
MAX_READ_SIZE = 2 * 1024 * 1024
MAX_WRITE_SIZE = 2 * 1024 * 1024

MAX_TREE_DEPTH = 8
MAX_TREE_ENTRIES = 1000

# Hidden files and binary files are not accessible in this phase.
ALLOW_HIDDEN_FILES = False
ALLOW_BINARY_FILES = False

# File execution is not supported.
ALLOW_FILE_EXECUTION = False
