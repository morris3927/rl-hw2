# Iron 相容性驗證

這是額外的測試，不是用來重新選擇模型。主模型的 weights、reward、observation/action order 都沒有為 Iron 調整。

已驗證的環境為 Ubuntu 22.04／ROS 2 Iron／Gazebo Classic 11.10.2／Python 3.10.12／PyTorch 2.6.0+cpu／NumPy 2.2.6／Gymnasium 1.2.3。使用主機的一般帳號以 rootless Podman 建立隔離環境，沒有取得或使用主機 root 密碼。

完整結果與版本在 `evidence/iron_compatibility/`：

- `evaluation_100/`：以正式根目錄 `test.py`，seed 90001、單一模擬器連續 100 局，保存全數 trajectories。
- `matched_70001/`：與原主實驗相同目標序列，在八個獨立 Iron 環境測 100 局。
- `seed_17_smoke/`：另換 seed 17 做兩局 CLI smoke test。
- `unit-tests.log`：七項核心及重試行為回歸測試。
- `environment.json`、`pip-freeze.txt`、`ros-gazebo-versions.txt`：實際版本。
- `validation_notes.json`：有效結果及排除的環境初始化診斷。

## 發現並修正的環境問題

Iron final 的 Debian 套件缺少講義指定的 `/opt/ros/iron/share/gazebo_ros/worlds/empty.world`，且需要明確加入 `/usr/share/gazebo-11/models` 以找到 sun／ground_plane。修正前的兩次啟動沒有有效地面，無人機在起飛前就落到 z<0；這些是無效的環境檢查，沒有列為 100 局模型成績。

測試環境使用 Gazebo 自帶的 `/usr/share/gazebo-11/worlds/empty.world`，其 XML 與原生訓練使用的 empty.world 一致，只有 sun 和 ground_plane，沒有障礙物。腳本在隔離環境中將講義路徑連到該檔案，並設定模型搜尋路徑。`test.py` 自己不會修改 simulator／world；reset 還會確認最終確實 airborne，避免對無地面的錯誤場景產生誤導性評分。

## 完整重現隔離測試（可選，約一小時）

助教若已經有正確的課程環境，不需要建這個 image，直接依根目錄 README 跑 `test.py` 即可。

以下在 Linux、有 rootless Podman 的帳號執行。從解壓後的繳交根目錄開始，另建立工作目錄：

```bash
HW2_DELIVERY_ROOT="$(pwd)"
HW2_IRON_WORK="$(pwd)/../hw2_iron_reproduction"
mkdir -p "$HW2_IRON_WORK"
git clone https://github.com/NSYSU-ARL/Assignment2.git "$HW2_IRON_WORK/starter"
git -C "$HW2_IRON_WORK/starter" checkout 51751ce00e3f69e6ef7304acd831ee00bc3b6229
```

將該 starter 的 `nsysu_drone_bringup/config/drone.yaml` 設為 .05／.10／5.0 的 reference disturbance。接著：

```bash
cp part2/models/ddqn_seed3303_step300000.pth "$HW2_IRON_WORK/selected_model.pth"
cp evidence/iron_compatibility/verify_iron.sh "$HW2_IRON_WORK/verify_iron.sh"

podman build -f evidence/iron_compatibility/Containerfile.iron -t localhost/hw2-iron-verify:1 .
podman run --rm --network host --shm-size 256m \
  -v "$HW2_IRON_WORK:/work:rw" \
  -v "$HW2_IRON_WORK/starter:/starter:rw" \
  -v "$HW2_DELIVERY_ROOT:/submission:ro" \
  localhost/hw2-iron-verify:1 bash /work/verify_iron.sh
```

編譯產物、版本、log 及資料會在另一個工作目錄，不會覆寫繳交檔案。`verify_iron.sh` 是獨立測試 harness：先編譯及啟動 simulator，再呼叫正式 `test.py`；正式入口本身仍符合不啟動 simulator 的要求。

這項檢查證明在列出的軟體組合中可以建置、載入模型並完成評估，不代表所有機器、擾動或未知目標都會得到同一成功率。主實驗與這兩組新測試分開報告。
