# HW2 成果整理（給小組報告用）

給組員合併比較用的重點。完整內容見 [`submission/HW2_M144020057_report.pdf`](submission/HW2_M144020057_report.pdf)。

## 任務
**Task A：擾動下的精準懸停（Precision Hover under Disturbance）**
- 四旋翼要飛到隨機目標點 (x, y, z, yaw)，並保持在位置誤差 < 0.3 m、朝向誤差 < 10° 以內
- 每局 300 步（dt = 0.1 s），環境有 drift noise 擾動
- 失敗條件：出界（|x|、|y| > 10，z < 0.2 或 > 6），或 roll/pitch > 60°

## 方法

| 項目 | 設定 |
|---|---|
| 演算法 | Double DQN（主模型），另外跑了 vanilla DQN 對照 |
| 動作空間 | 離散 81 個動作：vx、vy、vz ∈ {−0.6, 0, 0.6} × yaw rate ∈ {−0.8, 0, 0.8}（heading-frame 速度指令，內層仍由 plugin 的 PID 控制） |
| 觀測 | 16 維：heading-frame 位置誤差、速度、yaw 誤差 (sin/cos)、yaw rate、roll/pitch、上一個指令、剩餘時間比例 |
| 網路 | MLP 16 → 256 → 256 → 81（ReLU） |
| Hyperparameters | lr 3e-4、γ 0.99、batch 256、buffer 200k、warmup 2k、每 4 步更新一次、target 每 1000 次更新同步一次、ε 在 60k 步內從 1 線性降到 0.05、Huber loss、梯度裁切 |
| 訓練量 | 300k transitions，8 個平行環境 |
| Seeds | 1101、2202、3303（DQN 和 Double DQN 各三個） |

## Reward 設計（[`submission/part2/task.py`](submission/part2/task.py) 的 `reward()`）

| 項目 | 公式 |
|---|---|
| 位置進步 | 2 × (上一步距離 − 這一步距離) |
| 朝向進步 | 0.5 × (上一步 yaw 誤差絕對值 − 這一步 yaw 誤差絕對值) |
| 距離成本 | −min(距離, 10) / 5 |
| 朝向成本 | −0.2 × yaw 誤差絕對值 / π |
| 速度成本 | −0.02 × min(‖v‖², 4) |
| 位置保持 | 在容許範圍內 +2 |
| 姿態保持 | 位置和朝向都在範圍內，再 +2 |
| 最終成功 | 結束時成功 +30 |
| 失敗懲罰 | −5 × 剩餘步數的折扣和（等於把剩下的時間都當成每步 −5，避免學到「早點墜機反而扣比較少」） |

## 結果

### 評估（100 局，eval seed 70001）

| 模型 | Success rate | 平均 episode reward |
|---|---:|---:|
| **主模型 Double DQN seed 3303**（重新評估） | **99%** | 992.5 |
| Double DQN seed 1101 | 93% | 901.4 |
| Double DQN seed 2202 | 96% | 951.6 |
| Double DQN seed 3303 | 98% | 979.7 |
| DQN seed 1101 | 92% | 868.5 |
| DQN seed 2202 | 98% | 992.3 |
| DQN seed 3303 | 88% | 827.0 |
| 原始 PD（starter 的 fly_straight） | 6% | 492.5 |
| 改良離散 PD（有 heading 補償） | 100% | 1014.1 |

### 擾動強度掃描（主模型 vs 原始 PD）

| Drift 倍率 | RL | 原始 PD |
|---|---:|---:|
| 0.5× | 99% | 5% |
| 1.0× | 99% | 6% |
| 2.0× | 97% | 2% |

### 收斂速度（訓練中最近幾局的 success rate，含 ε 探索）

| Run | 首次 ≥ 50% | 首次 ≥ 80% | 訓練結束時 |
|---|---:|---:|---:|
| Double seed 1101 | 205k | 215k | 88% |
| Double seed 2202 | 130k | 140k | 96% |
| Double seed 3303 | 120k | 120k | 94% |
| DQN seed 1101 | 130k | 145k | 88% |
| DQN seed 2202 | 115k | 125k | 96% |
| DQN seed 3303 | 95k | 120k | 96% |

## 可以拿來跟組員比較的重點
- **Seed 間差異很大**：同一個演算法換 seed，success rate 從 88% 到 98%，比 DQN 和 Double DQN 之間的差距還大，比較組員結果時要注意各自跑了幾個 seed
- **DQN 和 Double DQN 差不多**：這個任務上 Double DQN 沒有明顯勝過 DQN
- **手調 PD 其實是 100%**：改良後的 PD 比 RL 還好，RL 的優勢主要是相對於 starter 的原始控制器
- **Reward 的失敗懲罰很關鍵**：沒有失敗成本的版本（`unsafe_no_failure_cost`）會學到提早墜機
- **離散動作**：用 81 個離散動作配 DQN 系列，跟用連續動作（PPO/SAC）的組員比較時要特別說明

## 文獻（4 篇，筆記在 [`research/LITERATURE_NOTES.md`](research/LITERATURE_NOTES.md)）
1. Revisiting Rainbow（ICML 2021）：DQN 系列組件的比較
2. REDQ（ICLR 2021）：高 UTD 的 ensemble Q-learning，提升 sample efficiency
3. Swift（Nature 2023）：RL 無人機競速達到冠軍水準
4. RMA（RSS 2021）：快速適應環境變化，跟 sim-to-real 有關

## 給組員的資料位置

| 要什麼 | 檔案 |
|---|---|
| 畫 reward curve / success rate 曲線 | `submission/part2/logs/training/<algo>_seed<n>/updates.csv`（每 5k 步一筆：recent_success_rate、recent_reward、loss、mean_q） |
| 每一局的訓練紀錄 | `submission/part2/logs/training/<algo>_seed<n>/episodes.csv` |
| 評估結果 | `submission/evidence/final-summary.json`、`submission/evidence/sweep-summary.json`、`submission/part2/logs/comparison/` |
| 現成的圖 | `submission/figures/`（training_main、disturbance_sweep、failure_case、controller_tuning） |
| 環境、reward、agent 程式 | `submission/part2/`（task.py、agent.py、train.py、drone_env.py） |
| 模型權重 | `submission/part2/models/` |
