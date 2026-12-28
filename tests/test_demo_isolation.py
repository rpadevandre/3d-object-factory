"""Regression test for the sample run modifying the checked-in strategy."""
import os
from pathlib import Path
import subprocess
import sys


def test_demo_leaves_strategy_and_assets_untouched(tmp_path):
    root = Path(__file__).resolve().parents[1]
    strategy = root / 'config' / 'strategy.yaml'
    before = strategy.read_bytes()
    output = tmp_path / 'external'
    env = dict(os.environ, ASSETS_ROOT=str(output), GENERATION_PROVIDER='mock',
               PUBLISH_MODE='dry_run', ANTHROPIC_API_KEY='', PYTHONUTF8='1')
    result = subprocess.run([sys.executable, 'scripts/demo_cycle.py'], cwd=root,
                            env=env, capture_output=True, timeout=90, check=True)
    assert b'dry-run' in result.stdout
    assert strategy.read_bytes() == before
    assert not output.exists()
