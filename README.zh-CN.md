<h1 align="center">AsyncSim</h1>
<p align="center"><strong>面向机器人策略评测的异步仿真框架</strong></p>

<p align="center"><a href="#start-on-cpu">快速开始</a> &nbsp;·&nbsp; <a href="#profiles">时序配置</a> &nbsp;·&nbsp; <a href="#run-a-policy">策略评测</a> &nbsp;·&nbsp; <a href="#results">结果对比</a> &nbsp;·&nbsp; <a href="README.md">English</a></p>

AsyncSim 在机器人策略推理期间持续推进物理仿真。固定任务、场景布局和模型权重后，可以分别改变传感器延迟、丢帧概率和命令生效时间，评估这些因素对任务成功率的影响。

[RoboDojo](https://github.com/2306nian/RoboDojo) 在 Isaac Sim 中构建场景并计算任务得分。[AsyncSim](async_server/) 按各传感器的频率采样，控制观测何时可读，并执行控制命令。[ManiMux](https://github.com/OpenManiHub/ManiMux) 负责选取观测、调用策略和衔接相邻的动作序列。

<p align="center">
  <a href="examples/observation_age.py"><img width="100%" src="docs/media/observation-age.svg" alt="仿真时间为 220 毫秒时，最新可读的头部图像、双腕图像和关节状态分别采集于 86.7、120 和 4 毫秒前。"></a><br>
  <sub>固定延迟下的一次观测快照。双腕相机在 100 ms 时采集图像（圆点），图像在 200 ms 时可读（方块），到 220 ms 读取时已有 120 ms 的帧龄。</sub>
</p>

<a id="start-on-cpu"></a>

## 快速开始

安装 Git 和 [uv](https://docs.astral.sh/uv/) 后即可复现上图。[CPU 示例](examples/observation_age.py) 用时间戳模拟传感器数据，无需初始化子模块，也不依赖 Isaac Sim、模型权重或 GPU。

```bash
git clone --depth 1 https://github.com/OpenManiHub/AsyncSim.git
cd AsyncSim
uv sync --python 3.11 --locked
uv run --no-sync python -m examples.observation_age
```

[仿真时钟](async_runtime/)每步推进 4 ms。示例在第 55 步结束时（220 ms）读取各路传感器最新可用的数据。只有满足 `available_ts <= sim_ts` 的数据才可读。**帧龄**指从采样到读取经过的仿真时间，即 `sim_ts - capture_ts`。

| 观测流 | 采样频率 | 零注入延迟下的帧龄 | 固定延迟下的帧龄 |
| --- | ---: | ---: | ---: |
| 头部相机 | 30 Hz | 20 ms | 86.7 ms |
| 左、右腕相机 | 30 Hz | 20 ms | 120 ms |
| 关节状态 | 250 Hz | 0 ms | 4 ms |

即使没有额外延迟，相机在 220 ms 时可提供的最新图像仍来自 20 ms 前。上一帧采集于 200 ms，下一帧要到 233.3 ms 才会采集。

<a id="profiles"></a>

## 时序配置

[时序配置文件](async_config/profiles/)（profile）可以分别设置各路观测的采样频率、延迟、抖动、丢帧概率和缓存大小，还可以设置命令延迟。[仿真服务](scripts/run_robodojo_async_server.py)和[评测程序](scripts/run_async_benchmark.py)需要使用同一份配置。

| 配置 | 观测时序 | 命令延迟 |
| --- | --- | ---: |
| [manimux_zero_delay](async_config/profiles/manimux_zero_delay.yml) | 相机 30 Hz，关节状态 250 Hz，无额外延迟 | 0 ms |
| [manimux_fixed_delay](async_config/profiles/manimux_fixed_delay.yml) | 头部相机延迟 80 ms，双腕相机各延迟 100 ms，关节状态延迟 3 ms | 20 ms |
| [jitter_drop](async_config/profiles/jitter_drop.yml) | 在固定延迟基础上加入抖动，每帧 RGB 图像有 2% 的概率丢失 | 20 ms |
| [manimux_pi05_zero_delay](async_config/profiles/manimux_pi05_zero_delay.yml) | 相机与语言指令 25 Hz，关节状态 250 Hz，无额外延迟 | 0 ms |
| [manimux_pi05_fixed_delay](async_config/profiles/manimux_pi05_fixed_delay.yml) | 观测配置与 `manimux_pi05_zero_delay` 相同 | 20 ms |

**零注入延迟下，仿真仍然异步运行。** 采样、推理和通信期间，物理仿真持续推进。若要单独考察等待下一段动作的影响，可以[在动作队列为空时暂停仿真](docs/STRICT_IDLE_PAUSE.md)。如需同步基线，请用 RoboDojo 原生同步流程完成评测，再[导入结果](#results)。

<a id="run-a-policy"></a>

## 在 Isaac Sim 中评测策略

[Pi_05 示例](scripts/run_pi05_insert_tubes_zero_delay.sh) 在零注入延迟下采用实时动作分块（RTC），执行一回合插管任务（`insert_tubes`）。相机和控制频率均为 25 Hz，物理仿真频率为 250 Hz。运行需要 NVIDIA GPU、可用的 RoboDojo 和 Isaac Lab 环境、任务资产及 Pi_05 模型权重。

<details>
<summary><strong>准备仿真环境、模型服务和评测程序</strong></summary>

在 Linux 上从 AsyncSim 仓库根目录执行以下命令。[子模块](.gitmodules)需要相应仓库的 SSH 访问权限。先安装 Git LFS 和 FFmpeg，再获取仓库指定版本的依赖与任务资产。首次下载请预留数十 GB 磁盘空间。

```bash
git submodule update --init RoboDojo manimux
git -C RoboDojo submodule update --init third_party/IsaacLab third_party/curobo XPolicyLab
git -C manimux submodule update --init XPolicyLab
bash RoboDojo/scripts/init_assets.sh
```

参照 [RoboDojo 安装指南](https://robodojo-benchmark.com/doc/usage/install-and-download/) 完成安装，激活使用 Python 3.11 或 3.12 的仿真环境。模型服务使用 `manimux/XPolicyLab` 中的代码。默认配置从 `RoboDojo/XPolicyLab/policy/Pi_05/checkpoints/RoboDojo-sim-arx_x5-joint-0/59999/` 读取权重，请在该目录下准备好 `params/` 和归一化参数文件 `assets/arx_x5_sim/norm_stats.json`。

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

在同一终端中运行以下命令，确保仿真服务和模型服务所用的本地端口 `18765` 和 `18766` 空闲。这里的 `SEED=0` 表示选取 RoboDojo 的 `eval-seed=0` 数据集中编号为 0 的布局。

```bash
RUN_ROOT="async_eval_result/insert_tubes_$(date +%Y%m%d_%H%M%S)"
SEED=0 OUTPUT_ROOT="$RUN_ROOT" bash scripts/run_pi05_insert_tubes_zero_delay.sh
```

脚本会自动启动仿真和模型服务，并在退出时关闭本次启动的服务。日志、相机录像和评测结果保存在 `$RUN_ROOT` 下。批量评测和断点续跑见 [Pi_05 插管任务指南](docs/PI05_INSERT_TUBES_ZERO_DELAY.zh-CN.md)。

<a id="results"></a>

## 对比评测结果

| 记录内容 | 每次运行目录中的文件 |
| --- | --- |
| 任务得分和成功率 | `_result.json` |
| 观测选择、帧龄和命令生效延迟 | `_audit.json`、`_async_metrics.json` |
| 场景布局、模型权重和实际生效的配置 | `_manifest.json`、`_profile.yml`、`_manimux_config.json` |

<details>
<summary><strong>导入 RoboDojo 同步评测基线</strong></summary>

确认两次评测使用相同的任务、布局、策略、模型权重和控制设置。将 `SYNC_RESULT` 设为该布局对应的 RoboDojo 原始 `_result.json` 文件路径。[导入脚本](scripts/import_robodojo_result.py)直接读取已完成的评测结果，无需启动 Isaac Sim。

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

[汇总程序](async_benchmark/summarize.py)按时序配置分组。先查看成功配对的布局数量 `paired_seed_count`。在这些布局上，`async_penalty` 表示平均任务得分相对同步基线的降幅。没有配对布局时，该值为 `null`。成功率 `success_rate` 单独统计。

---

[基准运行指南](docs/ASYNC_BENCHMARK.md) · [原生动作序列执行](docs/NATIVE_CHUNK_EXECUTION.md) · [单环境实验](docs/SINGLE_ENV_EXPERIMENT_SNAPSHOT.md) · [CPU 测试](.github/workflows/ci.yml) · [Demo2Eval](https://github.com/OpenManiHub/Demo2Eval)
