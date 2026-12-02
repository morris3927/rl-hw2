# HW2 繳交內容與程式中文導讀

這份作業要做的是：先量測原始傳統控制器，再讓強化學習控制四旋翼，依老師統一的規則測試，最後用報告解釋方法、結果和失敗原因。我們選 Task A，實驗、報告和 ZIP 已完成；本機紀錄沒有上傳繳交。

先讀「老師要求交什麼」和「我們完成了哪些實驗」，再往下看方法與程式。不用先背每一行 ROS，但要能解釋成功標準、控制流程與結果的限制。本文依本機的 Revision 2 講義、勘誤與實驗檔案整理，繳交前仍須查看課程平台的最終擾動公告。

## 老師要求交什麼

截止是 **2026 年 12 月 2 日星期三 08:59**。只交一個 ZIP：`HW2_M144020057_楊翊愷.zip`，在本文件上一層的 `hw2/`。不要另外把整個研究工作區或原始 campaign 備份一起上傳。遲交 24 小時內乘 0.9，48 小時內乘 0.7，超過 48 小時不收。

| 部分 | 配分 | 老師要看的內容 | 我們放在哪裡 |
|---|---:|---|---|
| Part 1 | 20 | 環境能運作；預設目標與至少三個其他目標；至少一個過衝或振盪案例；reference disturbance 下 20 局 baseline | `part1/` 的腳本、截圖、terminal log、CSV 與軌跡 |
| Part 2 程式 | 30 | Gymnasium 環境、相對目標觀測、離散動作、DQN 或變體、reward、訓練與正式測試入口 | `part2/` 與根目錄 `test.py` |
| Part 2 模型 | 15 | 模型能載入；助教換 seed 後跑 100 局，依成功率給模型表現分 | `part2/models/ddqn_seed3303_step300000.pth` |
| Part 2 報告 | 30 | 任務與動機、傳統方法痛點、四篇新文獻、方法、實驗比較與失敗分析 | `HW2_M144020057_report.pdf`，8 頁 A4 |
| Part 3 | 5 | 附錄 A：調參與擾動觀察；附錄 B：精確評估流程 | 報告第 7、8 頁 |
| Bonus | 最多 +5 | 三選一；我們選 DQN 與 Double DQN 消融比較 | 報告第 5、6 頁；擾動掃描另作額外分析 |

ZIP 還必須有 `README.md`、固定版本的 `requirements.txt`、訓練與評估指令、ROS／Python 版本，以及訓練用擾動值。這些均已附上。模型檔不用改名；名稱對應 Double DQN、training seed 3303、300,000 步。

Part 1 的細項是環境展示 8 分、替代目標與過衝 4 分、20 局擾動表 6 分、附錄觀察 2 分。報告的五項依序為任務 5、痛點 5、文獻 8、方法 7、實驗討論 5 分。模型 15 分中，5 分看能否載入，其餘 10 分看助教的測試：成功率至少 70% 得 10 分，40–69% 得 7 分，10–39% 得 4 分，低於 10% 得 0 分。我們自己的成功率不等於助教最後一定得到相同數字。

報告須為 4–8 頁；講義建議 A4、12 pt、1.5 倍行距。四篇文獻須在 2021 年或之後發表，分別涵蓋 Lecture 4 方法、連續控制、UAV RL、sim-to-real／domain randomization，並說明與具體設計的關係。報告也須有實際失敗、reward hacking 與修正，以及文末的 AI 使用說明。圖表必須來自自己的資料；原生安裝被講義允許，不強制只能用 Docker。

## 我們完成了哪些實驗

| 實驗 | 實際完成內容 | 結果與用途 |
|---|---|---|
| Part 1 無擾動 | 預設 (5,3,2) 與另外三個目標，另測四組調參案例 | 預設停穩約 10.1 秒；慢速組約 23.2 秒；高增益組過衝約 1.69 公尺且未停穩 |
| Part 1 有擾動 | seed 40001 抽 20 個目標，逐局官方 reset | 位置停穩 20/20，資料在 `part1/baseline_results.csv` |
| RL 訓練 | DQN、Double DQN 各用 1101／2202／3303 三個 training seeds，各訓練約 300k transitions | 共六組、約 180 萬筆互動，整個 campaign 約 10 小時 55 分鐘 |
| Validation | 每組在 20k／100k／300k 用 seed 60001 測 20 局 | 選好模型後才進 final，不用 final 成績反過來挑模型 |
| 主模型 final | seed 70001，100 局，reference disturbance | Double DQN seed 3303 成功 99/100，平均未折扣 reward 約 992.47 |
| 公平的 classical 對照 | 同一批 final 目標、同擾動、同 Task A 成功標準 | 原始控制律 6/100；另列的 heading-aware 離散 PD 為 100/100 |
| DQN 消融 | 六組模型各測 100 局 | Double DQN 三組為 93%、96%、98%；DQN 為 92%、98%、88% |
| 擾動掃描 | jitter 與 drift 幅度縮放 0.5／1／2 倍，間隔固定 5 秒 | RL 為 99／99／97%；原始 classical 為 5／6／2% |
| Iron 相容性 | Python 3.10、PyTorch 2.6 CPU 上另外驗證 | seed 70001：99/100；新 seed 90001：92/100；seed 17：2/2 smoke |

消融表中的 98% 與主模型 99% 來自同一份權重的兩次分開測試。擾動不完全受 seed 控制，所以結果可不同；不能把兩次合成一個數字，也不能挑較好的結果聲稱演算法一定更強。

原生主實驗使用 ROS 2 Humble、Gazebo Classic、RTX 2080 Ti；另做 Iron 測試確認交付版本可執行。八個平行環境是八個獨立模擬器，各有自己的 ROS domain，並非八架無人機擠在同一個場景。模型只學高階速度與轉向，內層 PID 仍由老師 plugin 提供。

## 老師修訂的規則如何落在程式

1. 每局先清零指令、降落並確認 state 0，再呼叫 `/reset_world`。核心順序固定為 reset、真等 0.5 秒、takeoff、真等 1 秒；核心之後不再加等待或控制命令。
2. 每個控制步真等至少 0.1 秒，只發布一次 `cmd_vel`；不能把一次 `spin_once` 當成已經等滿。
3. 助教可更換 `--seed`；目標和自有 RNG 都從 CLI seed 衍生，正式推論不做 epsilon 探索。
4. 速度讀 `/simple_drone/odom`，不使用有座標問題的 `gt_vel`。
5. Part 1 和 Task A 都用無障礙的 `empty.world`，不使用有路障和人物的預設場景。
6. Task A 的 x、y 在 [-3,5] 公尺、z 在 [1,3] 公尺、heading 在 [-180,180) 度；成功不提早結束。
7. 四篇文獻為 Revisiting Rainbow（2021）、REDQ（2021）、Swift（2023）、RMA（2021）。

本次中文註解加在交付程式，歷史訓練程式快照與原始 logs 保留原樣，方便追溯實驗版本。

## 先抓住任務

這次不是「飛到某一點」就結束。系統會隨機給位置和機頭方向；無人機要在 30 秒結束前，最後連續三秒都保持位置誤差小於 0.3 公尺、朝向誤差小於 10 度。

所以原始控制器的兩個數字不衝突：Part 1 是 20/20，但 Task A 只有 6%。前者只要求某段時間位置停穩；後者還看最後三秒、還要求機頭朝向。原始程式沒有控制指定 heading。

先讀報告第 1 頁，再看第 6 頁的比較。

## 我們到底用 RL 控制哪裡？

神經網路選的是「向前／向旁／向上多快，以及向哪個方向轉」。它沒有直接控制四個馬達。老師 plugin 裡的內層 PID 還在，負責把這些指令變成推力和姿態。

因此不能說這份實驗證明 RL 可以全面取代 PID。改良後、會處理 heading 的離散 PD 對照組，這次就有 100% 成功。

## DQN 在做什麼？

輸入是當下觀測。輸出有 81 個 Q 值，對應 81 種速度／轉向組合。Q 值是預期的折扣累積回報，不是動作機率；推論時挑 Q 最大的動作。

訓練有四件事：

1. 跟模擬器互動，拿到一筆「狀態、動作、reward、下一狀態」。
2. 放進 replay buffer，之後隨機抽資料，減少相鄰時間步的相關性。
3. 依 Bellman target 更新 online network。
4. 每隔一段更新 target network，讓學習目標不要每一步都一起亂動。

Double DQN 跟 DQN 主要差在：下一狀態的動作用 online 挑，價值用 target 估。這是降低高估偏差的方法；不是說多一個 network 就一定比較好。這次三個 seeds 的結果只能描述這次測試。

讀程式順序：`part2/task.py` → `part2/agent.py` → `part2/drone_env.py` → `part2/ros_bridge.py`。最後才讀比較長的 `train.py`。

## 為什麼不直接給網路絕對座標？

網路需要知道的是「目標相對於我在哪裡」。無論目標在世界哪個位置，只要相對誤差與速度相似，需要的修正通常也相似。這讓一個策略可以處理不同目標。

指令是在 heading frame，不是固定世界 x/y。速度又來自 body frame，所以程式做了座標轉換。角度用 sin/cos，避免 +179 度和 -179 度在輸入看起來差了 358 度。

16 個觀測分量和 81 個動作的定義，都在報告第 3 頁。未知 drift 並沒有直接被觀測，因此「用 MDP 描述」不等於我們已取得完整的 Markov 狀態。

## Reward hacking 是怎麼查的？

若每步離目標遠就扣分，但越界沒有足夠代價，控制器可能發現「趕快失敗，後面就不用一直扣分」。這是獎勵設計的漏洞。

我們實際跑了兩個刻意寫的策略：留在遠處、一直下降到失敗。沒有 failure cost 時，後者的折扣回報較高；加入 failure cost 後，後者較低。

要注意兩件事：這是刻意寫的 probe，不是 DQN 自己學出來的行為；而比較用的是 gamma=.99 的折扣回報，不能拿未折扣總分直接替代。報告第 4 頁和 `evidence/reward_audit/` 有數字。

## 99% 要怎麼解讀？

主模型在固定的 100 個 held-out goals 成功 99 次。相同權重在另一個預排測試是 98 次，因為 plugin 的擾動本身沒有被 CLI seed 固定。

CLI seed 仍有作用：它固定目標位置、朝向和我們自己的 RNG。不能因此保證模擬器每一步完全一樣。

失敗的第 70 局沒有 crash，但一直沒有往目標收斂，最後仍差約 10 公尺。這也是失敗，不能因為它還在飛就算成功。讀報告第 7 頁，看圖比只讀成功率更清楚。

## 為什麼 HW1 很快，這次跑了一晚？

HW1 的環境可以快速 step；這次每步要真的經過 0.1 秒。八個獨立模擬器可以一起收資料，但每個還是照規定等待。GPU 負責小型網路，主要時間仍花在模擬互動。

這次六組模型各約 30 萬 transitions，加上評估約花 10 小時 55 分鐘。不是每個模型都跑了 200 萬步。

## 最後怎麼確認不是只會在我們的機器跑？

原訓練是 Humble／Python 3.14，另建 Iron／Python 3.10 環境檢查模型載入、七項回歸測試與獨立評估。結果和版本放在 `evidence/iron_compatibility/`。這仍不代表已驗證每一台助教主機，尤其地面模型、world 路徑和擾動參數都必須正確。

## 準備自己說明時，至少能回答這幾題

- Part 1 與 Task A 的成功標準差在哪裡？
- RL 輸出什麼？內層 PID 還負責什麼？
- 16 維觀測和 81 個動作各是怎麼來的？
- DQN 和 Double DQN 的 target 有什麼差別？
- 為什麼 reward audit 看折扣回報，報表卻記未折扣總分？
- 為什麼 99% 不能證明比所有傳統控制器都強？
- 哪些部分有 AI 協助？哪些結果有原始紀錄可以核對？

不確定的地方可以從對應頁面和程式追下去；不要把這份導引當成已完成自己理解的證明。

## 跟著一局飛行理解程式

1. 根目錄 `test.py` 把執行交給 `part2/test.py`。助教已先啟動 simulator，這個入口只連接它。
2. 讀入模型，設定 CLI seed，抽出 100 個位置與 heading。`Agent.load()` 會檢查動作順序和觀測維度是否與模型相容。
3. `DroneEnv.reset()` 呼叫 `DroneBridge.official_reset()`，讓無人機回到起點並起飛，再組出第一筆觀測。
4. `Agent.act(..., explore=False)` 將 16 個輸入送進網路，挑 81 個 Q 值中最大的動作。
5. `DroneEnv.step()` 把動作編號換成四個速度／轉向分量；`DroneBridge.control_step()` 發一次指令，真等 0.1 秒。
6. 從 ROS 讀回位置、姿態與 odom 速度，算位置誤差、heading error、reward 和是否失敗，接著做下一步。
7. 沒有失敗就跑到第 300 步，檢查最後 30 步是否全都達標，記錄該局分數和成敗，再 reset 下一局。
8. 100 局結束後輸出成功率與平均 episode reward。正式測試不更新網路權重。

訓練時多了「探索、存 replay、抽樣更新網路」：`worker.py` 負責各模擬器的互動，`train.py` 把互動交給 `agent.py` 學習。每筆 transition 是一次控制步，不是一整局；300k transitions 也不是 300k 局。

## 程式檔案與中文註解位置

| 檔案 | 負責什麼 | 讀的時候抓住什麼 |
|---|---|---|
| `part2/task.py` | 數學定義、目標抽樣、座標、觀測、reward、失敗判定、classical law | 任務的規則集中在這裡；內部角度用弧度 |
| `part2/agent.py` | Q 網路、DQN／Double DQN、replay、存檔與讀檔 | 兩層 256 單元；online 選動作、target 評價；正式測試 greedy |
| `part2/drone_env.py` | Gym reset／step，串起 ROS 與任務評分 | 分清 Task A 最後 30 步與 Part 1 任意三秒 |
| `part2/ros_bridge.py` | ROS topic／service、官方 reset、真實時間等待 | 不重新抽樣擾動的重複指令、不用 `/reset_simulation` |
| `part2/train.py` | 平行收集、學習、曲線及 checkpoint | `--steps` 是累積目標；300 步 horizon 不連到下一局的價值 |
| `part2/worker.py` | 每個獨立環境的子程序 | 每個 worker 使用不同 domain 和衍生 seed |
| `part2/test.py` | 正式 100 局 greedy 評估、CLI seed、軌跡與統計 | 通訊錯誤可重試同一目標；真正的策略失敗不能重試成成功 |
| 根目錄 `test.py` | 助教指定的入口 | 轉交上面的正式測試程式 |
| `part1/fly_straight.py` | 單次原始 P 控制器展示 | 預設目標 (5,3,2)，沿用共用 runner |
| `part1/run_baseline.py` | 批次 baseline、兩種標準評分、保存資料 | 原始 P 沒有目標 heading 回授，不暗中改成較強的控制器 |

原始實驗快照在 `evidence/training_source/`；環境與測試證據在 `evidence/`。一般理解作業先看上表，不需要從底層 ROS plugin 或整個 campaign 自動化開始。

## Reward 和超參數怎麼讀

Reward 是訓練時用來引導學習的分數；正式成功率仍依位置、heading 與保持時間判定。高 reward 不保證成功，沒有撞機也不保證成功。

| Reward 項目 | 白話用途 |
|---|---|
| 位置與 heading 的進度差 | 比上一步更接近目標時加分 |
| 距離與朝向誤差成本 | 長期偏離目標就持續扣分 |
| 速度成本 | 避免到達後仍高速晃動 |
| position hold／pose hold | 位置達標每步 +2；位置與 heading 同時達標再 +2 |
| final success | 第 300 步通過完整最後 30 步條件，再 +30 |
| failure cost | 提早失敗時補上剩餘時間的折扣成本，抑制逃離場地來停止扣分 |

訓練使用 γ＝0.99；它讓較遠未來的獎勵權重逐步變小。網路為 16→256→256→81，learning rate＝0.0003，batch＝256，replay 最多存 200,000 筆，先收 2,000 筆再學；每新增四筆經驗約更新一次，每 1,000 次更新同步 target network。探索率 epsilon 從 1 降至 0.05，歷時 60,000 transitions。正式評估沒有這個隨機探索。

每 5,000 步存 checkpoint。`resume.pth` 除了權重，還有 replay、optimizer 和 RNG，能接續學習；但不保存 Gazebo 當下物理狀態，恢復時要重設模擬器。

## 報告八頁各在說什麼

| 頁碼 | 內容 |
|---|---|
| 1 | Task A、巡檢動機、原始控制器的量測問題、Gazebo 截圖 |
| 2 | 四篇 2021 年以後文獻，與本作業的設計／分析對照 |
| 3 | 16 維觀測、81 個動作、Double DQN 的運作方式、網路與超參數 |
| 4 | Reward 各項、提早失敗漏洞 probe、官方 reset 與等待 |
| 5 | 三個 seeds 的訓練曲線、validation、硬體與時間預算 |
| 6 | final 比較、主模型、原始 classical、改良 PD、bonus 與擾動掃描 |
| 7 | 真實失敗案例、限制、附錄 A 調參觀察 |
| 8 | 附錄 B 精確評估、Iron 驗證、參考文獻、AI Acknowledgement |

## 繳交前要確認的事

1. 到課程平台核對有沒有新的最終 reference disturbance 公告；目前使用 noise＝0.05、drift＝0.10、interval＝5 秒。提交的 YAML 只是紀錄，助教的 simulator 不會讀取它。
2. 自己讀懂報告，尤其是 20/20 和 6% 的差異、99% 的適用範圍，以及 reward probe 的來源。AI 使用範圍已在報告揭露，課程仍要求個人理解。
3. 文獻雖符合年份和類別，但在主要實驗後補讀，部分連結偏向結果解釋而非實作變更；reward hacking 是手寫 probe。這兩點有評分解讀空間，不能改寫成從未發生的研究過程或學習行為。
4. 上傳 `HW2_M144020057_楊翊愷.zip`，並確認課程平台顯示繳交成功、保存收據。現在本機沒有繳交成功紀錄。

助教的正式指令如下。你若只想閱讀作業，不必在 Mac 上硬跑；要執行須先依 `README.md` 準備 ROS、Gazebo 與啟動無障礙模擬器。

```bash
python test.py --model part2/models/ddqn_seed3303_step300000.pth --episodes 100 --seed 42
```

42 只是示例，助教會換成其他 seed。詳細安裝、啟動、訓練和輸出紀錄方式以 `README.md` 為準。
