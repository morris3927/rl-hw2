"""Adapt the starter P controller to the shared official-reset/evaluation runner.

The control law is in part2/task.py:classical_command. No heading fix is applied.
Use run_baseline.py to select targets, Kp, max_speed and collect complete logs.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'part2'))
from task import classical_command

__all__ = ['classical_command']


# 此入口沿用 baseline runner，預設只飛一局至 (5, 3, 2)，並保存完整紀錄。
if __name__ == '__main__':
    import time
    from run_baseline import main
    if '--episodes' not in sys.argv:
        sys.argv.extend(['--episodes','1'])
    if '--goal' not in sys.argv:
        sys.argv.extend(['--goal','5','3','2','0'])
    if '--output' not in sys.argv:
        sys.argv.extend(['--output',f'fly_straight_run_{time.time_ns()}'])
    main()
