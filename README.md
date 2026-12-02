# HW2 完成交付檔案

> 小組報告（tw-final）用的整理：[PRESENTATION_NOTES.md](PRESENTATION_NOTES.md)

更新：2026/11/12。技術檔案已整理、測試、封裝，尚未上傳繳交。

2026/11/23 補充：閱讀導引已擴充為完整中文繳交與程式說明，十個主要 Python 檔案已補中文註解；僅修改說明與註解，程式邏輯、模型及實驗資料維持原版。繳交 ZIP 與 checksum 已隨本次更新重新產生。

同日報告修訂：改用較自然的中文說明方法，以文字與表格代替長公式；操作指令留在 README。正式 PDF 維持 8 頁，評估條件、數據與必要附錄保留，ZIP 已更新。

最新報告版：題目改為 `Task A — Precision Hover under Disturbance`，中文使用微軟正黑體，大標採「一、二、三、」；精簡反覆說明限制的句子，保留兩份必要附錄與簡短 AI 使用說明。無頁首，頁尾只有頁碼；僅標題與兩層章節標題加粗。

- [繳交 ZIP：HW2_M144020057_楊翊愷.zip](HW2_M144020057_楊翊愷.zip)（約 29 MiB）
- [8 頁報告 PDF](submission/HW2_M144020057_report.pdf)
- [先讀這份閱讀導引](submission/READING_GUIDE.md)
- [執行與重現 README](submission/README.md)
- [封裝稽核結果](submission/AUDIT.json)

ZIP 內有程式、主模型、六組 ablation 模型、Part 1 資料與截圖、訓練／評估紀錄、圖表、四篇文獻的引用與 AI 使用說明。原始完整 campaign 備份仍在 `experiments/campaign-20261111-113557/`，沒有把登入設定放進 ZIP。

已完成原生主實驗與額外 Iron 驗證：

| 測試 | 結果 |
|---|---:|
| 原生 Humble 主模型，seed 70001，100 局 | 99% |
| Iron 相同目標序列，seed 70001，100 局 | 99% |
| Iron 新目標序列，seed 90001，單環境 100 局 | 92% |
| Iron 換 seed 17 的 CLI smoke | 2/2 |

七項核心回歸測試通過。原 campaign 的 1,320 局資料已和原始軌跡交叉核對；交付包內主模型與 Iron 的 302 局軌跡也已核對。ZIP 重新解壓後的 checksum／模型／資料稽核通過。

先讀導引，再讀報告。報告如實保留改良 PD 的 100% 結果、RL 的失敗案例、不同 seed 的表現差異與 AI 協作範圍；閱讀理解後再自行提交。
