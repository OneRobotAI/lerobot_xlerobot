# LeRobot — XLeRobot 版

> 基于 [HuggingFace LeRobot](https://github.com/huggingface/lerobot)，集成 XLeRobot 机器人支持。
>
> 包含 XLerobot（3轮全向/2轮差速/麦克纳姆轮）机器人驱动模块。

---

## 环境安装

### 1. 创建环境

要求 Python **>= 3.12**：

```bash
conda create -y -n lerobot python=3.12
conda activate lerobot
```

### 2. 安装 LeRobot

```bash
# 源码安装（推荐）
cd lerobot
pip install -e .

# 或 pip 安装
pip install lerobot
```

### 3. 安装 VLA 模型依赖

按需安装对应模型的额外依赖：

| 模型 | 命令 |
|------|------|
| X-VLA | `pip install -e ".[xvla]"` 或 `pip install 'lerobot[xvla]'` |
| SmolVLA | `pip install -e ".[smolvla]"` 或 `pip install 'lerobot[smolvla]'` |

### 4. 安装 ffmpeg（视频解码必需）

```bash
conda install ffmpeg -c conda-forge
```

---

## 机器人驱动

### 设置软链接

让 Python 能找到 XLeRobot 的机器人模块：

```bash
bash /home/zach/XLeRobot/shared/setup_local.sh
```

或直接从本仓库导入：

```python
from lerobot.robots.xlerobot import XLerobot
from lerobot.robots.xlerobot_2wheels import XLerobot2Wheels
```

### 支持的机器人

| 模块 | 说明 | DOF |
|------|------|-----|
| `xlerobot` | 3 轮全向底盘 | 17-DOF |
| `xlerobot_2wheels` | 2 轮差速底盘 | 16-DOF |
| `xlerobot_mecanum` | 麦克纳姆轮底盘 | 17-DOF |

---

## 快速上手

完整的硬件操作指南（校准、数据采集、数据集检查、排错）请见 XLeRobot 仓库：

```
xlerobot/shared/GUIDE_CN.md
```

### 校准机械臂

```bash
# 校准主臂
lerobot-calibrate \
  --teleop.type=bi_so_leader \
  --teleop.left_arm_config.port=/dev/ttyACM2 \
  --teleop.right_arm_config.port=/dev/ttyACM3 \
  --teleop.id=bimanual_leader

# 校准从臂（XLerobot 全校准）
python /home/zach/XLeRobot/shared/calibrate_xlerobot.py \
  --port1 /dev/ttyACM0 --port2 /dev/ttyACM1
```

### 采集数据

```bash
# 模式 A：XLerobot 采集
python /home/zach/XLeRobot/software/src/record.py \
  --robot.type=xlerobot_2wheels \
  --robot.port1=/dev/ttyACM0 \
  --robot.port2=/dev/ttyACM1 \
  --dataset.repo_id=your/your-dataset \
  --dataset.single_task="your task" \
  --dataset.num_episodes=50

# 模式 B：LeRobot 采集
cd /home/zach/XLeRobot/shared
python collect_data.py --num-episodes 50 --task "your task"
```

---

## VLA 模型指南

各 VLA 模型的训练和推理部署，见 XLeRobot 仓库下对应目录的 `GUIDE_CN.md`：

| 模型 | 指南 |
|------|------|
| **X-VLA** | `xlerobot/xvla_deploy/GUIDE_CN.md` |
| **SmolVLA** | `xlerobot/smolvla_deploy/GUIDE_CN.md` |

---

## 引用

```bibtex
@misc{cadene2024lerobot,
    author = {Cadene, Remi and Alibert, Simon and Soare, Alexander and Gallouedec, Quentin and Zouitine, Adil and Palma, Steven and Kooijmans, Pepijn and Aractingi, Michel and Shukor, Mustafa and Aubakirova, Dana and Russi, Martino and Capuano, Francesco and Pascal, Caroline and Choghari, Jade and Moss, Jess and Wolf, Thomas},
    title = {LeRobot: State-of-the-art Machine Learning for Real-World Robotics in Pytorch},
    howpublished = "\url{https://github.com/huggingface/lerobot}",
    year = {2024}
}
```
