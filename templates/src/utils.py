import json
from pathlib import Path
from typing import Any


class Utils:
    @staticmethod
    def get_data_from_json(path: str | Path) -> Any:
        with open(path, encoding="utf-8") as f:
            return json.load(f)

    @staticmethod
    def write_data_to_json(path: str | Path, data: Any) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
