import re
from pathlib import Path

import spendfence
from spendfence.cli import main


def test_version_matches_pyproject():
    pyproject = Path(__file__).parent.parent / "pyproject.toml"
    match = re.search(r'^version = "([^"]+)"', pyproject.read_text(), re.M)
    assert match is not None
    assert spendfence.__version__ == match.group(1)


def test_version_flag_prints_package_version(capsys):
    assert main(["--version"]) == 0
    assert capsys.readouterr().out.strip() == f"spendfence {spendfence.__version__}"
