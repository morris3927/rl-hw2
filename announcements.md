# HW2 課程公告

以下保留老師提供的兩則公告原文。公告發布日期未提供；第二則所指的 Revision 2 講義日期為 2026/11/06。

## 公告一：Homework 2 released

Dear all,

Homework 2 is now released, and the full handout is attached. In this assignment, you will train an RL agent to control a quadrotor in the NSYSU Drone simulator (ROS 2 Iron + Gazebo Classic) and compare it against the classical PID baseline.

KEY INFORMATION
• Due: Wednesday, December 2, 2026, 08:59
• Points: 100 (+5 bonus)
• Individual assignment: discussion is allowed, but your code and report must be your own
• Starter code: https://github.com/NSYSU-ARL/Assignment2

WHAT YOU WILL DO
• Part 1, Setup and classical baseline (20 pts): Get the Docker/VNC environment running, fly fly_straight.py to several targets, and measure its success rate over 20 runs under the reference disturbance profile. This number is your baseline.
• Part 2, RL on the quadrotor (75 pts): Pick ONE core task: (A) precision hover under disturbance, (B) trajectory tracking, (C) sequential waypoints with heading alignment, (D) autonomous landing, or (E) obstacle avoidance (advanced). Build a Gymnasium environment, train at least one Lecture 4 method (DQN or a DQN variant), and write a 4–8 page reflection report.
• Part 3, Appendices (5 pts): Your controller-tuning observations and your exact evaluation protocol.
• Bonus (+5, pick one): A DQN-variant ablation, a disturbance sweep, or Task E.

PLEASE NOTE
• rl_fly_to_target.py is a template only. Its task (flying to a static target with no disturbance) is not an acceptable Part 2 submission.
• Read the reward-hacking warning in Section 4.3 carefully. Your report must describe at least one hacking behavior you observed and how you fixed it.

SUBMISSION
Submit one ZIP archive named HW2_StudentID_Name.zip. It should contain your source code, your trained model, your report (HW2_StudentID_report.pdf), your Part 1 materials in a part1/ folder, and a README.md with reproduction steps. Section 5 of the handout has the full checklist and a suggested folder layout.

Late policy: ×0.9 if within 24 hours, ×0.7 if within 48 hours, not accepted after 48 hours.

You may use AI tools as assistants, but you must say how you used them in an Acknowledgement section at the end of your report. If substantially similar code or reports are found, everyone involved receives 0.

Good luck, and enjoy flying!

Best regards,
Chien-Cheng

## 公告二：Revision 2 and errata

Dear all,

Revision 2 of the HW2 handout (HW2_Quadrotor_RL_V2, dated 2026/11/06) is now on the course site, together with an errata document, "HW2 Errata and Clarifications (Revision 2)". Revision 2 replaces the earlier handout. Please work from it from now on.

What stays the same: the deadline (2026/12/02, Wed, 08:59), the task menu, the point allocation, and the repository code. There is nothing new to pull.

What changes: the revision corrects statements that did not match the simulator and settles evaluation rules that were ambiguous. The errata lists every change section by section. The ones most likely to affect your code are:

1. Reset. The plugin's reset does not move the drone. Start every episode, and every Part 1 baseline run, with the official reset procedure in section 4.2, item 8.
2. Timing. The waits and the 0.1 s control step must be real elapsed time, with exactly one cmd_vel per step. The spin_once calls in the template do not wait.
3. Seeds. --seed 42 is only an example; the TAs will change the value. Derive all randomness from --seed.
4. Velocity. Read velocity from /simple_drone/odom. gt_vel is not in the body frame.
5. World. Run Part 1 and Tasks A to D in the obstacle-free world described in section 2.1. The obstacles in the default world are not part of these tasks.
6. Task A. Targets come from the Part 1 box, the heading from [-180, 180) degrees, and evaluation always runs the full 300 steps.
7. Literature review. The four required papers must be published in 2021 or later.

If you have already started, please check your environment against items 1 to 5 first. If you measured your Part 1 baseline with the old reset sequence or in the default world, please run it again.

Thank you to the students who read the plugin source closely and reported these issues. Questions about the revision shall go to the course discussion forum.

Best Regards,
Chien-Cheng

## 工作重點摘要（依上述公告整理）

- 以 Revision 2 與勘誤文件為依據；本資料夾已存有 `HW2_Quadrotor_RL_V2.pdf` 與 `CSE727 HW2 Errata and Clarifications.pdf`。
- 截止：2026/12/02（三）08:59。滿分 100，另有最多 5 分 bonus。
- Part 1（20 分）：Docker/VNC、PID 飛行與 reference disturbance 下的 20 次 baseline 評估。
- Part 2（75 分）：A–E 擇一，建立 Gymnasium 環境，至少使用一種 Lecture 4 的 DQN／DQN 變體方法，完成 4–8 頁報告。無擾動的靜態目標範例不符合要求。
- Part 3（5 分）：附上控制器調參觀察與完整、精確的評估流程。
- 每局及每次 baseline 都須使用 §4.2 第 8 項的官方 reset 流程；plugin reset 本身不會移動機體。
- 控制步為真實經過的 0.1 秒，每步恰好發布一次 `cmd_vel`；不能把範例的 `spin_once` 當成等待。
- 所有隨機性均由 CLI `--seed` 衍生，不能把 42 寫死。
- 速度讀取 `/simple_drone/odom`；`gt_vel` 並非機體座標系速度。
- Part 1 與 Tasks A–D 使用 §2.1 指定的無障礙物世界。
- Task A 的目標從 Part 1 box 抽樣，heading 範圍為 `[-180, 180)` 度，評估必須跑滿 300 步。
- 文獻回顧必須包含四篇 2021 年（含）以後發表的論文。
- 報告須交代至少一種實際觀察到的 reward hacking 行為及修正方式，並在文末 Acknowledgement 說明 AI 工具的使用。
- 繳交 `HW2_StudentID_Name.zip`，內含程式、訓練模型、`HW2_StudentID_report.pdf`、`part1/` 與重現用 `README.md`；完整清單以講義 §5 為準。
- 遲交 24 小時內乘 0.9、48 小時內乘 0.7，超過 48 小時不收。
