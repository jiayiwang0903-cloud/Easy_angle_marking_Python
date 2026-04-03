# Pendulum Tracker ⏱️🪀

![License](https://img.shields.io/badge/license-MIT-blue.svg)
![Python](https://img.shields.io/badge/python-3.8%2B-blue.svg)
![OpenCV](https://img.shields.io/badge/OpenCV-4.x-green.svg)
![YOLO](https://img.shields.io/badge/YOLO-v8%2Fv11-orange.svg)

Pendulum Tracker 是一款基于机器视觉的物理摆系统极值测量与分析工具。
项目不仅支持传统的手动选点标定（Manual 定标），也集成了基于超轻量深度学习（YOLO Pose）的全自动无感测算能力。它专为物理力学分析、工业钟摆测速和学术实验记录而设计，只需提供视频，即可批量、高精度地产出带有标注结果的可视化分析数据及 Excel 报表。

---

## 🌟 核心特性 (Key Features)

- **🤖 混合态智能检测引擎**: 提供即插即用的 `Manual` 和 `AI` 双模式。通过 YOLOv11/v8 Pose 模型实现抗干扰极强的端到端双点回归（轴心点与摆锤点），抛弃了脆弱的传统图像边缘/轮廓检测。
- **📊 自动化批处理流 (Excel IO)**: 输入视频和由外部提供的特定关键帧清单（Excel），程序全自动截取分析、比对单图状态、计算极大/极小振幅差值，将力学结果无缝回写到表格内。
- **⏱️ 专业物理学测算**: 基于视频的帧率与时间戳自动计算摆锤系统的各项关键数据：
  - **最大/最小值振幅**及其 **摆幅差 (Swing Diff)**
  - **垂线夹角及运动周期频率 (Frequency)**
  - **角速度 (Angular Velocity)**
- **💻 跨平台硬件加速支持**: 搭载对 macOS Apple Silicon (MPS 引擎) 友好的本地化推理训练通道，且针对 ONNX runtime 格式的模型部署进行了全面适配。
- **🛡️ 模块级工程架构**: 彻底告别面条式脚本。数学算法 (`utils/math_utils.py`)、IO 管理 (`utils/io_utils.py`)与检测器管线 (`detectors.py`) 高度解耦，易于扩展与二次开发。

---

## 👀 效果演示 (Demo)

### 1. 结构化结果图 (Visual Analysis)

| 案例 1 | 案例 2 | 案例 3 |
| :---: | :---: | :---: |
| <img src="result/7_result.png" width="280" /> | <img src="result/666_result.png" width="280" /> | <img src="result/877_result.png" width="280" /> |

### 2. 自动化批处理报表 (Excel Output)

提取出的数据会立刻以批处理的形式写入 Excel。精度高，适合立刻投入学术研究与工程分析：

| No | Video_name | frame_a | frame_b | swing_diff | frequency | angular_velocity | angle_max | angle_min | frame_rate |
|:---:|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **7** | `C0003.MP4` | 195 | 214 | **3.07°** | 3.15 Hz | 0.34 rad/s | -40.47° | -37.39° | ~120 fps |
| **666** | `C0246.MP4` | 648 | 777 | **22.97°** | 0.46 Hz | 0.37 rad/s | 34.93° | 11.97° | ~120 fps |
| **877** | `C0326.MP4` | 212 | 231 | **13.11°** | 3.15 Hz | 1.44 rad/s | 9.73° | 22.83° | ~120 fps |

---

## 🚀 快速开始 (Quick Start)

### 1. 环境准备

推荐使用 Anaconda 或 venv 等虚拟环境进行隔离安装：

```bash
# 1. 克隆本项目
git clone https://github.com/jiayiwang0903-cloud/Pendulum-Tracker.git
cd Pendulum-Tracker

# 2. 安装项目依赖
pip install -r requirements.txt
```

> **注意针对不同硬件的 AI 加速**: 
> - 如果你是 macOS 用户 (M1/M2/M3)，训练与推理脚本已预设为启用 `mps` 加速。
> - Windows / Linux 带 NVIDIA 显卡的用户，请单独安装正确的 `onnxruntime-gpu` 及其对应的 CUDA 工具包。

### 2. 模型下载与配置 (若使用 AI 模式)

由于 GitHub 存在单个文件大小限制，我们将训练好的 AI 模型作为附加资源处理。请按照以下步骤配置：

1. **下载预训练模型**：请从 [https://github.com/jiayiwang0903-cloud/Pendulum-Tracker/releases/tag/v1.0](#) 下载最新的 `best.onnx` 权重文件。
2. **放置模型**：将下载好的模型文件拷贝并放置在项目根目录的 `models/` 文件夹下。
3. **自定义模型**：如果你是通过 Roboflow 等平台自行训练的数据集，也将导出后的 `onnx` 或 `pt` 模型放到 `models/` 目录下即可。确保它是一个 `Keypoint / Pose` 检测模型。

---

## 📖 使用指南 (Usage)

本项目的入口统一由 `main.py` 接管，通过参数传递提供极高的灵活度。

### 常用参数说明

```text
--mode         : 检测模式（manual 手动鼠标点选，ai 神经网络自动测算，默认：manual）
--source       : 来源类型（img 单图片，img-pair 两张图片比对极值，excel 视频帧批处理，默认：excel）
--model-path   : 若使用 ai 模式，请指定你的 yolov8/v11 权重路径 (默认：models/best.pt)
--excel        : Excel的路径 (默认：data_input.xlsx)
--video-dir    : 视频存在于哪一个目录
--out-dir      : 结果输出目录
```

### 场景 1. AI 全自动 Excel 视频分析 (强烈推荐)

根据 `data_input.xlsx` 中的帧号记录，在 `origin_video/` 内查找视频，推理计算物理极值并在表格中更新。

```bash
python main.py \
    --mode ai \
    --model-path models/best.onnx \
    --source excel \
    --excel data_input.xlsx \
    --video-dir origin_video \
    --out-dir results
```

### 场景 2. 人工标定单帧测试

没有模型时，使用 `manual` 模式人工打点（双击画布两次：第一次选轴心，第二次选摆锤）。

```bash
python main.py \
    --mode manual \
    --source img \
    --img ./path_to_test_image.jpg
```

### 场景 3. AI 双极值合成测试

提供摆动到最高与最低处的两张图，输出一张整合了差异、角速度和摆幅的结果画卷。

```bash
python main.py \
    --mode ai \
    --model-path models/best.pt \
    --source img-pair \
    --img-max ./left_swing.jpg \
    --img-min ./right_swing.jpg
```

---

## 🛠 开发与自训练 (Custom Training)

若你需要自行采集你的物理摆样本并进行训练：
1. **采样脚本**: 在 `data_input.xlsx` 填写视频提取点，运行 `python extract_samples.py` 即可得到海量标注用原图并导入标注平台。
2. **打点规范**: 训练需要提供有两个 keypoint 的标注点数据 (Point 0: Pivot/锚点、Point 1: Bob/锤球)。
3. **训练流程**: 配置并修改 `train_pose.py` 中的 `data.yaml` 地址执行端到端一键训练。

## 📝 证书 (License)
本项目遵守 [MIT](LICENSE) 开源协议。



