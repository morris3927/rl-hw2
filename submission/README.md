# CSE727 HW2 — Task A

學號：M144020057　姓名：楊翊愷

本作業以 Double DQN 產生四旋翼的 heading-frame 速度與 yaw-rate 指令，plugin 內層仍是原有的 PID。目標是擾動下的位置與朝向保持。主模型為 training seed 3303、300,000 transitions 的 checkpoint。

課程 starter：[NSYSU-ARL/Assignment2](https://github.com/NSYSU-ARL/Assignment2)，本次使用 commit `51751ce00e3f69e6ef7304acd831ee00bc3b6229`。ROS plugin、PID 及原始 classical law 來自課程 repo；本檔附上自訂環境、學習器、評估與自動化，原 repo license 保留在 `evidence/STARTER_LICENSE`。

## 先讀結果與限制

- 原生 Humble 主實驗：選定模型獨立測試 **99/100**，reference disturbance 下 mean episode reward **992.466**。所有回合皆依 Task A 跑滿 300 步，最後 30 步判定成功。
- DQN／Double DQN 各三個 training seeds、相同 300k 預算的比較，以及 0.5／1／2 倍擾動測試均有紀錄。
- 原始 classical law 在相同 Task A 標準為 6%；有 heading 回授的離散 PD 對照為 100%。不宣稱 RL 優於調整後的傳統控制。
- Part 1 的 20/20 是「任意連續 3 秒位置停穩」，與 Task A 的位置加朝向、最後三秒標準不同。
- ROS 2 Iron／Python 3.10／PyTorch 2.6 CPU：相同 seed 70001 的八環境 100 局為 **99%**；另一個 seed 90001 的單環境 100 局為 **92%**，mean reward **871.382**。版本與完整紀錄見 `evidence/iron_compatibility/`，不和 Humble 的 99% 混算。
- plugin 的擾動亂數沒有可用的 seed 介面，重跑相同 CLI seed 不保證相同成功率或訓練權重。固定的是目標序列、greedy 決策與自行使用的亂數來源。

## 1. 安裝與環境

**助教評估環境**：Ubuntu 22.04、ROS 2 Iron、Gazebo Classic、Python 3.10，已有老師的 Assignment2 workspace。評估只需 CPU，不需要 CUDA／GUI。

先 source 系統 ROS 與已編譯的作業 workspace，勿將另一個 ROS／Conda 環境混入：

```bash
source /opt/ros/iron/setup.bash
source /path/to/ros2_ws/install/setup.bash

# CPU wheel 可避免下載評估不需要的 CUDA 套件。
python3 -m pip install torch==2.6.0 --index-url https://download.pytorch.org/whl/cpu
python3 -m pip install -r requirements.txt
python3 tools/check_environment.py
```

`requirements.txt` 固定 Iron 評估用的 Python 套件。原實驗訓練環境不同：ROS 2 Humble、Gazebo Classic 11.15.1、Python 3.14.10、PyTorch 2.10.0+cu128、NumPy 2.5.4。完整 Conda snapshot 與 Python inventory 另放在 `environment/`；inventory 是紀錄，不是建議在 Iron 上全部 pip 安裝。

## 2. 模擬器由外部啟動

在 simulator 的 `nsysu_drone_bringup/config/drone.yaml` 設定以下值，重建 workspace 並重新啟動。`part2/config/plugin_params.yaml` **僅是紀錄，模擬器不會載入它**：

```yaml
motionSmallNoise: 0.05
motionDriftNoise: 0.10
motionDriftNoiseTime: 5.0
```

若課程之後另公告確認值，應以新公告為準；測試程式不會用提交的 YAML 覆蓋助教設定。

Terminal A：

```bash
export ROS_DOMAIN_ID=0
export ROS_LOCALHOST_ONLY=1

# 某些 Iron Debian 套件沒有 gazebo_ros/worlds/empty.world；
# Gazebo 自帶的同內容 empty.world 是不含障礙物的替代檔。
HW2_WORLD=/opt/ros/iron/share/gazebo_ros/worlds/empty.world
test -f "$HW2_WORLD" || HW2_WORLD=/usr/share/gazebo-11/worlds/empty.world
test -f "$HW2_WORLD" || exit 1
export GAZEBO_MODEL_PATH=/usr/share/gazebo-11/models:${GAZEBO_MODEL_PATH:-}
export GAZEBO_MODEL_DATABASE_URI=""

ros2 launch nsysu_drone_bringup nsysu_drone_gazebo.launch.py \
  use_gui:=false world:="$HW2_WORLD"
```

開跑前確認 `ground_plane` 與 drone 都已載入。若 log 出現 `Unable to find uri[model://ground_plane]`，請先修正模型搜尋路徑；不要把沒有地面的場景當成正常評估。`test.py` 不會替助教啟動 simulator、建立地面、改 YAML 或切換 world。

## 3. 助教的正式評估指令

Terminal B source 同一套 ROS／workspace，切到本 ZIP 解壓後的根目錄：

```bash
export ROS_DOMAIN_ID=0
export ROS_LOCALHOST_ONLY=1

python test.py --model part2/models/ddqn_seed3303_step300000.pth --episodes 100 --seed 42
```

可只替換 `--seed`。程式不假設已起飛；每局自行執行官方 reset。輸出逐局結果，最後印 JSON 的 `success_rate` 與 `mean_episode_reward`。完整 100 局加上 reset，單環境通常需要約一小時。

若要保存完整紀錄，額外給一個**尚不存在**的輸出目錄：

```bash
python test.py --model part2/models/ddqn_seed3303_step300000.pth \
  --episodes 100 --seed 42 --output evaluation_seed42 --trace-episodes -1
```

目標由 base seed 的 NumPy generator 依序生成；第 i 局 reset seed 為 base seed+i。每局資料包含目標、位置、heading error、動作、reward 分項及控制等待時間。所有回合的分數皆為未折扣總和；DQN 學習與 reward audit 使用 gamma=.99。

`--max-infrastructure-retries 2` 為預設值：只有 stale ROS observation／reset timeout 可完整重設後重試同一個目標，並寫出 `infrastructure_errors.jsonl` 和未完成 attempt trace。正常越界、失去姿態、horizon 失敗都直接計為失敗，不會重試成成功。重試耗盡時程式失敗退出，不能將未完成的局數當成 100 局成績。

## 4. Part 1 重現

沿用相同 simulator，但先設定無擾動 profile 並重啟，執行預設或指定目標：

```bash
python part1/fly_straight.py --goal 5 3 2 0 --output default_target_run
python part1/run_baseline.py --episodes 1 --goal -2 4 1.5 0 --output target_run_2
python part1/run_baseline.py --episodes 1 --goal 5 3 2 0 \
  --kp 4 --max-speed 2 --output high_gain_run
```

`--goal` 是 x/y/z（m）與 heading（degrees）。原始 classical law 不控制 heading；該欄只是為相同任務評分提供目標。

設定 reference disturbance、重啟後執行 20 局：

```bash
python part1/run_baseline.py --episodes 20 --seed 40001 --output baseline_20_reproduction
```

本檔 `part1/baseline_results.csv` 是已完成的 20 局資料。`part1/reference_20/trajectories/` 為原始逐步資料；`part1/tuning/` 有四個目標、四個調參案例和 logs；`part1/terminal_log.txt` 包含無擾動成功案例及擾動測試紀錄。三張 screenshot 來自實際 GUI，紅球是純 visual 目標標記，沒有碰撞幾何。

## 5. 從頭訓練與 ablation

終端機 A 在相同 reference disturbance 下啟動八個獨立 simulator：

```bash
python tools/launch_pool.py --instances 8 --domain-start 80 --output simulator_logs_new
```

終端機 B 訓練一個模型：

```bash
python part2/train.py --algorithm double --seed 3303 --envs 8 --domain-start 80 \
  --steps 20000 --device cuda:0 --output retrain_20k

python part2/train.py --algorithm double --seed 3303 --envs 8 --domain-start 80 \
  --steps 100000 --device cuda:0 --resume retrain_20k/models/resume.pth --output retrain_100k

python part2/train.py --algorithm double --seed 3303 --envs 8 --domain-start 80 \
  --steps 300000 --device cuda:0 --resume retrain_100k/models/resume.pth --output retrain_300k
```

沒有 GPU 可選 `--device cpu`。`--steps` 是累積 transitions 的目標，不是新增的步數；callback 同時回覆時可能多收極少量 transitions。每 5,000 步保存權重和包含 replay／optimizer／RNG 的 `resume.pth`。由於 checkpoint 不保存 Gazebo 瞬間物理狀態，恢復時會重設環境；collector seeds 由 training seed 和已收集步數衍生。

前面的 CPU wheel 安裝步驟是給評估使用。若要用 `--device cuda:0` 重訓，需在 GPU 訓練環境中安裝支援該主機驅動的 CUDA 版 PyTorch；CPU wheel 請改用 `--device cpu`。原生訓練所用 PyTorch/CUDA 版本另有 inventory，不將兩種環境混裝。

將 `--algorithm double` 改為 `dqn`，其他設定不變，即為本作業 ablation。對每種方法使用 1101／2202／3303，於 20k／100k／300k 用 base seed 60001 的 20 局 validation 選模型，最後才用 seed 70001 的 100 局評估。不可從 final 成績反過來選 checkpoint。評估時訓練收集器須先停止，避免兩個控制器同時操作同一台模擬無人機。

網路、動作、reward 與完整超參數見報告及 `part2/task.py`、`part2/agent.py`。UTD 約 .25，target 每 1,000 次 optimizer updates 同步。81 個動作是四個分量各三個離散值的 Cartesian product，沒有 hidden PID fallback。`test.py --controller discrete_pd` 僅為分開標示的診斷對照。

## 6. 附帶檔案與稽核

- `HW2_M144020057_report.pdf`：8 頁報告；`report.tex` 為可編輯來源。
- `READING_GUIDE.md`：閱讀與理解導引。
- `part2/models/ddqn_seed3303_step300000.pth`：主模型；SHA-256 為 `f7b543e661671bd93e6ddb4db760c1789a3e43ff7ad7ff073733d06ac8de315f`。
- `part2/models/ablation/`：六組比較模型。
- `part2/logs/`：有效訓練歷程、validation、final 及擾動比較；主模型的 100 局 trace 全數附上。
- `evidence/frozen-selection.json`：在 final 前凍結的選擇依據；`evidence/training_source/` 是主要 campaign 的原始 Python 版本。
- `evidence/experiment_automation/`：原生主機實際使用的 campaign 佇列與環境腳本，供追溯。其預設路徑是當時的 Conda workspace；助教不需執行它，通用重現方式使用上方指令。
- `evidence/reward_audit/`：刻意撰寫的遠處懸停／下降 probe；不是聲稱 DQN 自己學出了漏洞。
- `evidence/iron_compatibility/`：Iron 新環境的建置、測試、版本與評估紀錄。
- `environment/`：原訓練版本；`SOURCE_CHANGES.md`：繳交程式相對於 campaign 版本的可靠性改動。
- `MANIFEST.sha256`、`AUDIT.json`：封裝前完整性檢查。

測試與繪圖：

```bash
cd part2
python -m unittest -v test_core
cd ..
python tools/audit_submission.py
python tools/plot_results.py
```

先稽核原始檔再重畫圖；跨 Matplotlib／字型版本重畫可能改變 PNG 的位元組，屆時原始發行檔的 checksum 不再適用。

重編報告需 XeLaTeX 相容環境或 Tectonic，並具備 `report.tex` 所列字型。本稿中文使用微軟正黑體、英文使用 Arial，等寬字型為 Menlo；Microsoft 字型路徑設為本機 Word 的字型目錄，可依編譯主機調整：

```bash
tectonic report.tex
cp report.pdf HW2_M144020057_report.pdf
```

修改報告或程式後，需重新產生 ZIP 與 checksums；原本的 `AUDIT.json` 只對應這次封裝內容。

實驗由 AI 協助程式、部署、分析、查證與文稿整理；完整範圍見報告 Acknowledgement。沒有自動上傳或繳交任何檔案。
