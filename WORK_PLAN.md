# HW2 工作計畫與目前狀態

> 2026/11/12 完成更新：實驗、四篇文獻、8 頁報告、閱讀導引、Iron 驗證、重現說明與 ZIP 均已完成。入口見 `hw2/README.md`。以下保留原工作計畫與歷史狀態；沒有自動上傳繳交。

## 已確認

- 已閱讀 Revision 2 講義與完整勘誤；原文公告另見 `announcements.md`。
- Starter code 已下載至 `starter/`，commit：`51751ce00e3f69e6ef7304acd831ee00bc3b6229`。
- 本機 Docker daemon 可用，架構為 Linux aarch64；尚未建立或執行本作業模擬器。
- 原始 Dockerfile 下載的 VirtualGL 與 TurboVNC 安裝包為 AMD64；原始啟動腳本要求 NVIDIA GPU。Mac 不能直接照此流程執行，需確認遠端 Ubuntu 主機，或另外驗證本機 CPU 路徑。
- 尚無本作業的實測結果、訓練模型或完成的報告。

## 遠端建置進度（2026/11/11）

- 已透過 SSH 連上使用者指定的區網主機。Ubuntu 22.04.5 / x86_64，兩張 RTX 2080 Ti（各 11 GB），約 251 GiB RAM，根目錄尚餘約 518 GB。
- 該帳號沒有 sudo 權限，也無權直接操作 Docker daemon。因此改走使用者目錄內的原生 Conda 環境，不更動系統套件。
- 遠端工作目錄：`~/rl_hw2/`；starter code 已下載至 `~/rl_hw2/starter`，commit 與本機一致。
- 利用既有 `/opt/miniconda3/bin/conda`，開始建立 `~/rl_hw2/env`，使用 `robostack-humble` 與 `conda-forge` 安裝 ROS 2 Humble、Gazebo Classic bridge 及編譯工具。Humble 為 starter code README 支援的發行版；與助教 Iron 環境的相容性仍須測試。
- 建置 log：`~/rl_hw2/logs/conda-install.log`；PID 檔：`~/rl_hw2/logs/conda-install.pid`。最後檢查仍在收集套件 metadata，尚未宣稱安裝成功。
- 尚未編譯 drone plugin、啟動 Gazebo、執行 baseline 或開始訓練。

### 後續實測更新

上述建置中狀態已完成更新：原生環境安裝成功，三個 starter 套件編譯成功，Gazebo 與無人機控制介面已跑通。未使用 root。現已在 reference disturbance 下測過 1、4、8 個獨立模擬器；合計控制階段吞吐量約 10、40、80 steps/s，各步均實際等待至少 0.1 秒。完整紀錄、限制與 reset 檢查修正見 `experiments/native_smoke/RESULTS.md`。這是收集資料的基礎設施測試，尚不包含 RL learner；Part 1 baseline 與 RL 訓練仍待執行。測試程序已關閉其啟動的模擬器。

## 暫定實作方向

選擇 Task A：reference disturbance 下的精準懸停與朝向控制。以 Double DQN 為初始演算法，沿用 HW1 的訓練、驗證、獨立測試與紀錄架構，依本作業修改狀態及動作空間。動作設計、reward 與訓練預算須在檢查 plugin 實作與模擬器效能後定案。

## 執行順序

1. 確認執行主機，建立 ROS 2 Iron / Gazebo Classic 環境，在指定 empty.world 驗證起飛、官方 reset、實際控制間隔、odom 速度及 reference disturbance。
2. Part 1：執行預設與至少三個替代目標、Kp/max_speed 調參，記錄至少一個 overshoot 或 oscillation 案例；完成 20 次擾動 baseline，保存截圖、原始 log、目標與 time-to-hold 表。
3. 實作 Gymnasium Task A、離散動作、Double DQN 訓練與 greedy `test.py`；先驗證官方 reset、seed 衍生、每步一次 cmd_vel、0.1 秒真實等待、失敗判定與最後 30 步成功判定。
4. 訓練與調整 reward；保存失敗軌跡及實際觀察到的 reward hacking 與修正前後紀錄。不得以假設案例取代實測。
5. 用獨立 seeds 跑 100 局評估；PID 另依 Task A 相同成功標準評分。Part 1「任意連續 3 秒位置達標」與 Task A「最後 3 秒位置及 heading 達標」分開呈現。
6. 查證四篇 2021 年起的論文，涵蓋 value-based 方法、continuous control、UAV RL、sim-to-real / domain randomization，連結到實際設計決策。
7. 整理 4–8 頁報告、Appendix A/B、AI Acknowledgement、固定套件版本與 README；使用者確認自己理解實作與反思內容後，產出符合清單的繳交 ZIP。

## 時間規劃限制

10 Hz 真實時間控制下，100,000 steps 單計控制等待約需 2.78 小時；1,000,000 steps 約需 27.78 小時。Reset、驗證、建置與故障排除另計。每組 100 局 Task A 評估，若皆跑滿 30 秒，單計 episode 約需 50 分鐘。這些是控制步的算術估計，尚非本機效能量測。

## 實驗不可省略的規則

- 使用官方完整 reset；不使用 `/reset_simulation`。
- 所有 waits 為真實經過時間；每步恰好一次 `cmd_vel`。
- 速度來自 `/simple_drone/odom`；處理 heading frame 與 body frame 的差異。
- 所有自有亂數由 CLI `--seed` 衍生；plugin disturbance 本身不保證可重現。
- Task A target：x/y ∈ [-3,5]、z ∈ [1,3]，heading ∈ [-180,180) 度。
- Task A 除失敗外跑滿 300 步；最後 30 步均符合位置 <0.3 m、heading <10° 才成功。
- `test.py` 不啟動模擬器、不依賴 GUI，也不假設已起飛。
- Reference profile：motionSmallNoise=0.05、motionDriftNoise=0.10、motionDriftNoiseTime=5.0；注意助教可能另公布確認值。

完整規格仍以講義及勘誤為準。
