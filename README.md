# LeRobot — XLeRobot Edition

[![en](https://img.shields.io/badge/lang-en-blue.svg)](README.md)
[![中文](https://img.shields.io/badge/lang-中文-brown.svg)](README_CN.md)

> Based on [HuggingFace LeRobot](https://github.com/huggingface/lerobot) with XLeRobot hardware support integrated.
>
> Includes XLerobot (3-wheel omni / 2-wheel differential / mecanum) robot driver modules.

---

## Environment Setup

### 1. Create Environment

Requires Python **>= 3.12**:

```bash
conda create -y -n lerobot python=3.12
conda activate lerobot
```

### 2. Install LeRobot

```bash
# Install from source (recommended)
cd lerobot
pip install -e .

# Or via pip
pip install lerobot
```

### 3. Install VLA Model Dependencies

Install the extra dependencies for your chosen VLA model:

| Model | Command |
|-------|---------|
| X-VLA | `pip install -e ".[xvla]"` or `pip install 'lerobot[xvla]'` |
| SmolVLA | `pip install -e ".[smolvla]"` or `pip install 'lerobot[smolvla]'` |

### 4. Install ffmpeg (Required for Video Decoding)

```bash
conda install ffmpeg -c conda-forge
```

---

## Robot Drivers

### Setup Symlink

Make Python find XLeRobot's robot modules:

```bash
bash /home/zach/XLeRobot/shared/setup_local.sh
```

Or import directly from this repository:

```python
from lerobot.robots.xlerobot import XLerobot
from lerobot.robots.xlerobot_2wheels import XLerobot2Wheels
```

### Supported Robots

| Module | Description | DOF |
|--------|-------------|-----|
| `xlerobot` | 3-wheel omni base | 17-DOF |
| `xlerobot_2wheels` | 2-wheel differential drive | 16-DOF |
| `xlerobot_mecanum` | Mecanum wheel base | 17-DOF |

---

## Quick Start

For the complete hardware operation guide (calibration, data collection, dataset inspection, troubleshooting), see the XLeRobot repository:

```
xlerobot/shared/GUIDE.md
```

### Calibrate Arms

```bash
# Calibrate leader arms
lerobot-calibrate \
  --teleop.type=bi_so_leader \
  --teleop.left_arm_config.port=/dev/ttyACM2 \
  --teleop.right_arm_config.port=/dev/ttyACM3 \
  --teleop.id=bimanual_leader

# Calibrate follower arms (full XLerobot calibration)
python /home/zach/XLeRobot/shared/calibrate_xlerobot.py \
  --port1 /dev/ttyACM0 --port2 /dev/ttyACM1
```

### Record Data

```bash
# Mode A: XLerobot recording
python /home/zach/XLeRobot/software/src/record.py \
  --robot.type=xlerobot_2wheels \
  --robot.port1=/dev/ttyACM0 \
  --robot.port2=/dev/ttyACM1 \
  --dataset.repo_id=your/your-dataset \
  --dataset.single_task="your task" \
  --dataset.num_episodes=50

# Mode B: LeRobot recording
cd /home/zach/XLeRobot/shared
python collect_data.py --num-episodes 50 --task "your task"
```

---

## VLA Model Guides

Training and inference steps for each VLA model are documented in the XLeRobot repository:

| Model | Guide |
|-------|-------|
| **X-VLA** | `xlerobot/xvla_deploy/GUIDE.md` |
| **SmolVLA** | `xlerobot/smolvla_deploy/GUIDE.md` |

---

## Citation

```bibtex
@misc{cadene2024lerobot,
    author = {Cadene, Remi and Alibert, Simon and Soare, Alexander and Gallouedec, Quentin and Zouitine, Adil and Palma, Steven and Kooijmans, Pepijn and Aractingi, Michel and Shukor, Mustafa and Aubakirova, Dana and Russi, Martino and Capuano, Francesco and Pascal, Caroline and Choghari, Jade and Moss, Jess and Wolf, Thomas},
    title = {LeRobot: State-of-the-art Machine Learning for Real-World Robotics in Pytorch},
    howpublished = "\url{https://github.com/huggingface/lerobot}",
    year = {2024}
}
```
