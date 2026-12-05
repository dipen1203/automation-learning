import sys
from pathlib import Path

# Resolves the '07_functions' folder relative to this script's parent directory
functions_dir = Path(__file__).resolve().parent.parent / "07_functions"
sys.path.insert(0, str(functions_dir))

from password_gen import user_cmd_gen

print(user_cmd_gen('admin1', 15))
