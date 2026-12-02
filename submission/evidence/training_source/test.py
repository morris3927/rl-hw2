"""Root entry point: python test.py --model part2/models/model.pth --episodes 100 --seed 42."""
import runpy
import sys
from pathlib import Path
part2 = Path(__file__).resolve().parent/'part2'
sys.path.insert(0, str(part2))
runpy.run_path(str(part2/'test.py'), run_name='__main__')
