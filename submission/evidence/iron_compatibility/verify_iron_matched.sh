#!/usr/bin/env bash
set -eo pipefail
source /opt/ros/iron/setup.bash
source /work/ws/install/setup.bash
export ROS_LOCALHOST_ONLY=1
export GAZEBO_MODEL_DATABASE_URI=""
export GAZEBO_MODEL_PATH="/usr/share/gazebo-11/models:${GAZEBO_MODEL_PATH:-}"
export GAZEBO_RESOURCE_PATH="/usr/share/gazebo-11:${GAZEBO_RESOURCE_PATH:-}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
mkdir -p /opt/ros/iron/share/gazebo_ros/worlds
ln -sfn /usr/share/gazebo-11/worlds/empty.world /opt/ros/iron/share/gazebo_ros/worlds/empty.world
mkdir -p /work/matched_results
python3 /submission/tools/launch_pool.py --instances 8 --domain-start 90 --master-port 11700 \
  --output /work/matched_results/simulators > /work/matched_results/pool.log 2>&1 &
HW2_MATCHED_POOL_PID=$!
trap 'kill -TERM "$HW2_MATCHED_POOL_PID" 2>/dev/null || true' EXIT
cd /submission
HW2_MATCHED_WORKERS=()
for i in $(seq 0 7); do
  HW2_MATCHED_INDICES=$(seq "$i" 8 99)
  ROS_DOMAIN_ID=$((90+i)) python3 test.py --model /work/selected_model.pth \
    --episodes 100 --seed 70001 --indices $HW2_MATCHED_INDICES --trace-episodes -1 \
    --output "/work/matched_results/worker-$i" > "/work/matched_results/worker-$i.log" 2>&1 &
  HW2_MATCHED_WORKERS+=("$!")
done
HW2_MATCHED_CODE=0
for worker in "${HW2_MATCHED_WORKERS[@]}"; do
  wait "$worker" || HW2_MATCHED_CODE=1
done
test "$HW2_MATCHED_CODE" = 0
python3 - <<'PY'
import csv,json
from pathlib import Path
root=Path('/work/matched_results')
rows=[]
for path in root.glob('worker-*/episodes.csv'):
    with path.open() as f: rows.extend(csv.DictReader(f))
rows.sort(key=lambda row:int(row['episode']))
assert len(rows)==100 and {int(r['episode']) for r in rows}==set(range(100))
with (root/'episodes.csv').open('w',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
summary=dict(episodes=100,seed=70001,ros='iron',evaluation='matched target sequence, parallel',
             success_rate=sum(r['success']=='True' for r in rows)/100,
             mean_episode_reward=sum(float(r['reward']) for r in rows)/100,
             infrastructure_retry_count=sum(int(r['infrastructure_retries']) for r in rows))
(root/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary),flush=True)
PY
