# Remote experiment currently running

## Delivery completed (2026/11/12)

The report, literature review, clearer Gazebo screenshots, reproduction instructions and ZIP have now been completed. See `hw2/README.md` for the three main deliverables. Additional Iron/Python 3.10 validation completed 100/100 episodes: 99% for matched seed 70001 and 92% for fresh seed 90001, plus a successful two-episode seed-17 smoke. The ZIP was extracted and audited successfully. No file has been submitted. The historical progress entries below are retained for provenance.

## Update: experiments completed and recovered (2026/11/12)

The campaign completed on 2026/11/11 at 22:30:45, after 10.913 hours. The raw run directory (approximately 1.1 GiB) and selected model have now been recovered into `hw2/experiments/campaign-20261111-113557/`. Remote raw data remains intact.

The selected Double DQN (training seed 3303, 300,000-step stage) achieved 99/100 Task A successes on its primary held-out evaluation. All 100 primary trajectories were checked against the aggregate, including reward sums, 300-step horizon, control waits >=0.1 s, and the final 30-step success criterion. The recovered source snapshot matches its original SHA-256 manifest.

Details and limitations: see `experiments/campaign-20261111-113557/RESULTS_REVIEW.md`. Training is no longer running. The sections below preserve the original launch plan and recovery instructions.

Campaign: `campaign-20261111-113557` on the user-specified `.6` host.

- Remote directory: `~/rl_hw2/runs/campaign-20261111-113557/`
- Main campaign PID at launch: `1375747`; verified reparented to PID 1, independent of SSH.
- Postprocessing/archive watcher PID at launch: `1386533`; also reparented to PID 1.
- At 2026/11/11 11:41, the campaign entered Double DQN training, seed 1101, target 20,000 steps, with 8 collectors and GPU 0.
- Completed: core tests, eight no-disturbance/tuning flights, 20 reference-disturbance baseline runs, scripted reward audit, collector/checkpoint smoke run, and 20 action-set feasibility episodes. The feasibility controller is a discrete PD diagnostic and is not an RL result.
- Measured Part 1 position-only success: 20/20. Task A heading-aware success for this baseline: 0/20. These are different criteria; do not conflate them.

## Queued experiments

1. DQN and Double DQN, each with training seeds 1101, 2202 and 3303.
2. Each run trains through 20,000, 100,000 and 300,000 total transitions, with 20-episode validation at each stage.
3. If the strongest Double DQN validation result is below 70%, continue that seed to 600,000 and then at most 1,000,000 transitions, checking validation after each stage.
4. Freeze model selection before held-out evaluation: 100 episodes per candidate, the selected primary model, the original classical law and the discrete PD diagnostic.
5. Selected RL model and classical baseline at 0.5x, 1x and 2x disturbance amplitudes; drift resampling time stays 5 seconds.
6. Postprocess raw records into figures/tables and archive the campaign remotely. No submission/upload is performed.

The matched algorithm comparison has 1.8 million transitions in total. Optional continuation of the selected seed can add up to 700,000 transitions. This is an experiment budget, not a claim that the policy will reach a given success rate.

## Reliability and outputs

Every 5,000 transitions writes model weights and a resumable checkpoint containing replay, optimizer and RNG state. Model/collector errors are logged; training stages and failed evaluation jobs retry up to twice. A fatal campaign error records its traceback and stops the campaign rather than claiming success. The archive watcher also preserves partial data after such a failure. A full host reboot still requires a later restart; nohup protects against SSH disconnection, not loss of power.

Outputs include per-episode CSV, sampled full training trajectories, all final evaluation trajectories, configuration, source hashes, selection metadata, models, simulator logs and generated analysis. Raw data stays on `.6`; closing or shutting down the Mac does not stop remote processes.

The Gazebo GUI evidence capture is a separate isolated instance; its log is `gui-capture.log`. Screenshot quality/completeness still needs inspection.

## Check status / recover later

```bash
ssh 192.168.1.6 'cat "$(cat ~/rl_hw2/latest_campaign.txt)/status.json"'
ssh 192.168.1.6 'tail -n 15 ~/rl_hw2/logs/campaign-console.log'
```

From this local RL workspace:

```bash
bash hw2/automation/recover_campaign.sh campaign-20261111-113557
```

After the watcher finishes, a compressed archive is also stored under `~/rl_hw2/archives/`.

To request a clean stop later, create a `STOP` file in the campaign directory. The supervisor will stop its own child processes and preserve its existing checkpoints and error/status log.

Literature review, interpretation with the student, the 4–8 page report, and the final submission ZIP remain to be completed after the experiment data is recovered and checked.
