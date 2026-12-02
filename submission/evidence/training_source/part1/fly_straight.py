"""Adapt the starter P controller to the shared official-reset/evaluation runner.

The control law is in part2/task.py:classical_command. No heading fix is applied.
Use run_baseline.py to select targets, Kp, max_speed and collect complete logs.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'part2'))
from task import classical_command

__all__ = ['classical_command']
