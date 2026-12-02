# 查證過的文獻與本作業連結

這份檢索與補讀發生在主要實驗之後。以下是設計對照及報告修訂的依據，不代表已在訓練前完整重現這四篇方法。所有報告圖表使用本作業資料，沒有挪用論文圖片。

1. **J. S. Obando-Ceron and P. S. Castro (ICML 2021), Revisiting Rainbow: Promoting more insightful and inclusive deep reinforcement learning research.**
   - 原始來源：[PMLR 頁面](https://proceedings.mlr.press/v139/ceron21a.html)、[全文](https://proceedings.mlr.press/v139/ceron21a/ceron21a.pdf)。
   - 查閱位置：§2.2 的 Double Q-learning；§4 的小型控制任務；§5 的方法與架構／loss 選擇。
   - 本作業：以相同網路和互動預算呈現 DQN/Double DQN 三個 seeds，明列其他 Rainbow 組件未實作。

2. **X. Chen, C. Wang, Z. Zhou, and K. Ross (ICLR 2021), Randomized Ensembled Double Q-Learning: Learning Fast Without a Model.**
   - 原始來源：[作者 arXiv 版本](https://arxiv.org/abs/2101.05982)、[全文 HTML](https://arxiv.org/html/2101.05982v2)。論文標示 Published as a conference paper at ICLR 2021。
   - 查閱位置：§2／Algorithm 1（以 SAC 為具體底層方法）、§2.1、Appendix B。
   - 本作業：分開說明 UTD、收集器吞吐量和 wall time。這是 continuous-control SAC 變體文獻；本作業沒有執行 SAC/REDQ。

3. **E. Kaufmann, L. Bauersfeld, A. Loquercio, M. Müller, V. Koltun, and D. Scaramuzza (Nature 2023), Champion-level drone racing using deep reinforcement learning, 620:982–987.**
   - 原始來源：[DOI](https://doi.org/10.1038/s41586-023-06419-4)、[研究團隊全文](https://rpg.ifi.uzh.ch/docs/Nature23_Kaufmann.pdf)。
   - 查閱位置：The Swift system、Training the control policy、Residual models／Simulation results。
   - 本作業：對照低維 task-relative observation 與任務層級目標；在主要結果中保留改良 PD，並限制對模擬／實機能力的宣稱。

4. **A. Kumar, Z. Fu, D. Pathak, and J. Malik (RSS 2021), RMA: Rapid Motor Adaptation for Legged Robots.**
   - 原始來源：[RSS 出版頁面](https://www.roboticsproceedings.org/rss17/p011.html)、[全文 HTML](https://arxiv.org/html/2107.04034v1)、[DOI](https://doi.org/10.15607/RSS.2021.XVII.011)。
   - 查閱位置：§III 的基本策略與 adaptation module、§V 的訓練／測試條件差異。
   - 本作業：區分擾動掃描與 sim-to-real，說明未觀測 drift、缺少歷史適應模組的限制。

四篇發表年皆為 2021 年或以後；舊版 DQN/Double DQN 原始論文可作背景，但不列入這四篇的年份額度。PDF 保留於研究工作區供閱讀，沒有將整篇論文放進繳交 ZIP。
