from pathlib import Path

import pytest


@pytest.fixture
def write_market(tmp_path):
    def write(rows):
        path = tmp_path / "market.csv"
        path.write_text(
            "Timestamp,Open,High,Low,Close,Volume\n" + "\n".join(rows) + "\n",
            encoding="utf-8",
        )
        return path

    return write


@pytest.fixture
def example_config():
    return Path(__file__).resolve().parents[1] / "examples" / "buy_and_hold.toml"
