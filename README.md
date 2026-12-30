<h1 align="center">AsyncSim</h1>
<p align="center"><strong>Asynchronous Simulation for Robot Policy Evaluation</strong></p>

<p align="center"><a href="#start-on-cpu">Quick start</a> &nbsp;·&nbsp; <a href="#profiles">Timing profiles</a> &nbsp;·&nbsp; <a href="#run-a-policy">Run a policy</a> &nbsp;·&nbsp; <a href="#results">Results</a> &nbsp;·&nbsp; <a href="README.zh-CN.md">简体中文</a></p>

AsyncSim evaluates robot policies in simulation while physics advances independently of policy inference. Compare runs with the same task, scene layout and policy checkpoint to measure how sensor latency, frame drops and command delays affect task success.

[RoboDojo](https://github.com/2306nian/RoboDojo) builds the scene in Isaac Sim and scores the task. [AsyncSim](async_server/) schedules sensor samples, controls when they become available and applies commands. [ManiMux](https://github.com/OpenManiHub/ManiMux) selects observations, calls the policy and manages the transition between action chunks.

<p align="center">
  <a href="examples/observation_age.py"><img width="100%" src="docs/media/observation-age.svg" alt="At 220 ms, the latest available head image is 86.7 ms old, both wrist images are 120 ms old and the joint state is 4 ms old."></a><br>
  <sub>With a 100 ms delay, the wrist frames captured at 100 ms became available at 200 ms. At the 220 ms snapshot, they were 120 ms old.</sub>
</p>

<a id="start-on-cpu"></a>

## Quick start

Reproduce the figure with Git and [uv](https://docs.astral.sh/uv/). The [CPU example](examples/observation_age.py) uses timestamps as sensor data and runs without submodules, Isaac Sim, model weights or a GPU.

```bash
git clone --depth 1 https://github.com/OpenManiHub/AsyncSim.git
cd AsyncSim
uv sync --python 3.11 --locked
uv run --no-sync python -m examples.observation_age
```

The example advances the [simulation clock](async_runtime/) by 55 steps of 4 ms and reads each stream at 220 ms. A sample becomes visible when `available_ts <= sim_ts`. Its **age** at the time of the read is `sim_ts - capture_ts`.

| Stream | Sampling rate | Age with zero delay | Age with fixed delay |
| --- | ---: | ---: | ---: |
| Head camera | 30 Hz | 20 ms | 86.7 ms |
| Left and right wrist cameras | 30 Hz | 20 ms | 120 ms |
| Joint state | 250 Hz | 0 ms | 4 ms |

At 220 ms, even a camera with zero added latency returns a frame that is 20 ms old. The last capture was at 200 ms and the next is due at 233.3 ms.

<a id="profiles"></a>

## Timing profiles

A [profile](async_config/profiles/) sets each stream’s sampling rate, latency, jitter, drop probability and buffer size. It also sets the command delay. Pass the same profile to the [simulation server](scripts/run_robodojo_async_server.py) and the [benchmark runner](scripts/run_async_benchmark.py).

| Profile | Observation timing | Command delay |
| --- | --- | ---: |
| [manimux_zero_delay](async_config/profiles/manimux_zero_delay.yml) | 30 Hz cameras and 250 Hz joint state, no added latency | 0 ms |
| [manimux_fixed_delay](async_config/profiles/manimux_fixed_delay.yml) | 80 ms for the head camera, 100 ms for each wrist camera, 3 ms for joint state | 20 ms |
| [jitter_drop](async_config/profiles/jitter_drop.yml) | Fixed delays plus timing jitter and a 2% drop probability per RGB frame | 20 ms |
| [manimux_pi05_zero_delay](async_config/profiles/manimux_pi05_zero_delay.yml) | 25 Hz cameras and language instructions, 250 Hz joint state, no added latency | 0 ms |
| [manimux_pi05_fixed_delay](async_config/profiles/manimux_pi05_fixed_delay.yml) | Same observations as `manimux_pi05_zero_delay` | 20 ms |

**Zero injected delay is still asynchronous.** Sampling, inference and communication take time while the simulator runs. To isolate the effect of waiting for the next action chunk, [pause physics when the action queue is empty](docs/STRICT_IDLE_PAUSE.md). For a synchronous baseline, run the original RoboDojo evaluation and [import its results](#results).

<a id="run-a-policy"></a>

## Run a policy in Isaac Sim

The [Pi_05 example](scripts/run_pi05_insert_tubes_zero_delay.sh) runs one `insert_tubes` episode with real-time chunking (RTC) and zero injected delay. Cameras and control run at 25 Hz, physics at 250 Hz. You need an NVIDIA GPU, a working RoboDojo and Isaac Lab installation, task assets and a Pi_05 checkpoint.

<details>
<summary><strong>Set up the simulator, policy and benchmark environments</strong></summary>

Run these commands from the AsyncSim root on Linux. The [submodules](.gitmodules) require SSH access. Install Git LFS and FFmpeg, then fetch the pinned dependencies and task assets. Allow tens of GB for the initial download.

```bash
git submodule update --init RoboDojo manimux
git -C RoboDojo submodule update --init third_party/IsaacLab third_party/curobo XPolicyLab
git -C manimux submodule update --init XPolicyLab
bash RoboDojo/scripts/init_assets.sh
```

Follow the [RoboDojo installation guide](https://robodojo-benchmark.com/doc/usage/install-and-download/) and activate the simulator environment with Python 3.11 or 3.12. The policy service uses `manimux/XPolicyLab`. The default configuration reads the checkpoint from `RoboDojo/XPolicyLab/policy/Pi_05/checkpoints/RoboDojo-sim-arx_x5-joint-0/59999/`. Supply both `params/` and `assets/arx_x5_sim/norm_stats.json` there.

```bash
export ROBODOJO_PYTHON="$(command -v python)"
export RUNNER_VENV="$PWD/.venv-eval"
export RUNNER_PYTHON="$RUNNER_VENV/bin/python"
bash scripts/setup_pi05_eval_env.sh

(
  cd manimux/XPolicyLab/policy/Pi_05/openpi
  uv sync --frozen --group lerobot
  uv pip install --python .venv/bin/python -e ../../..
)
```

</details>

In the same shell, keep local ports `18765` and `18766` free for the simulator and policy. Here `SEED=0` selects the first layout in RoboDojo’s `eval-seed=0` set.

```bash
RUN_ROOT="async_eval_result/insert_tubes_$(date +%Y%m%d_%H%M%S)"
SEED=0 OUTPUT_ROOT="$RUN_ROOT" bash scripts/run_pi05_insert_tubes_zero_delay.sh
```

The launcher starts both services and closes them on exit. Look in `$RUN_ROOT` for logs, camera recordings and episode results. The [Pi_05 guide](docs/PI05_INSERT_TUBES_ZERO_DELAY.zh-CN.md) (Chinese) covers multi-episode evaluation and resuming an interrupted run.

<a id="results"></a>

## Compare results

| Recorded data | Files in each run directory |
| --- | --- |
| Task score and success rate | `_result.json` |
| Observation selection, sample age and command latency | `_audit.json`, `_async_metrics.json` |
| Layout, checkpoint and effective settings | `_manifest.json`, `_profile.yml`, `_manimux_config.json` |

<details>
<summary><strong>Import a synchronous RoboDojo baseline</strong></summary>

Match the task, layout, policy, checkpoint and control settings. Set `SYNC_RESULT` to the path of the original RoboDojo `_result.json` for that layout. The [importer](scripts/import_robodojo_result.py) reads the completed episode without starting Isaac Sim.

```bash
uv run --no-sync python scripts/import_robodojo_result.py \
  --input "$SYNC_RESULT" --task insert_tubes --seed 0 --policy Pi_05 \
  --checkpoint RoboDojo-sim-arx_x5-joint-0/59999 --output "$RUN_ROOT"
```

</details>

```bash
uv run --no-sync python scripts/summarize_async_benchmark.py "$RUN_ROOT" \
  --output "$RUN_ROOT/comparison.json"
```

The [summary](async_benchmark/summarize.py) groups runs by timing profile. Check `paired_seed_count` first. For matching layouts, `async_penalty` measures the relative drop in mean task score from the synchronous baseline. With no matches it is `null`. The report lists `success_rate` separately.

---

[Benchmark guide (中文)](docs/ASYNC_BENCHMARK.md) · [Native action chunks](docs/NATIVE_CHUNK_EXECUTION.md) · [Single-environment experiments](docs/SINGLE_ENV_EXPERIMENT_SNAPSHOT.md) · [CPU checks](.github/workflows/ci.yml) · [Demo2Eval](https://github.com/OpenManiHub/Demo2Eval)
