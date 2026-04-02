## 角度识别工具（两张摆动截图）

source /Users/jiayi/Desktop/识别角度/.venv/bin/activate
python angle_detector.py --excel data_input.xlsx --video-dir origin_video --out-dir results


source /Users/jiayi/Desktop/识别角度/.venv/bin/activate
python simple_angle.py --excel data_input1.xlsx --video-dir origin_video --out-dir simple_results
本工具用于从两张截图中识别一个“类似钟摆结构”的摆杆与竖直方向的夹角，并输出两帧之间的角度差（摆幅范围）。

python3 simple_angle.py --image-dir /Users/jiayi/Desktop/识别角度/graph


### 安装依赖

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 基本用法

```bash
python angle_detector.py <最大位截图> <最小位截图> \
  [--pivot-x X --pivot-y Y] \
  [--debug-dir out_debug] \
  [--canny-sigma 0.33] \
  [--roi x,y,w,h] \
  [--pivot-max-dist-ratio 0.15] \
  [--min-line-ratio 0.35]
```

- `--pivot-x/--pivot-y`：可选，枢轴（摆杆上端铰接点）像素坐标。提供后能显著提升稳定性。
- `--debug-dir`：可选，输出调试可视化图片（标出检测到的主线与角度）。
- `--canny-sigma`：可选，自动 Canny 阈值调节系数，建议范围 0.2~0.5，画面噪声较多时可调大。
- `--roi`：可选，格式 `x,y,w,h`，仅在 ROI 内做直线检测，强烈建议将 ROI 框在摆杆附近，避免量角器刻度干扰。
- `--pivot-max-dist-ratio`：可选，候选线段到枢轴的最大允许距离（相对短边比例）。调小可进一步抑制远离枢轴的刻度线，如 0.1。
- `--min-line-ratio`：可选，最小线段长度占短边比例。刻度较短，适当调大（如 0.4~0.5）能过滤它们。

### 输出示例

```
—— 角度识别结果 ——
最大位截图角度(相对竖直): 18.42
最小位截图角度(相对竖直): 2.07
摆幅范围(两者差值): 16.35 度
```

角度定义：相对竖直方向（向下为参考）的最小夹角，范围约为 0°~90°（极端情况下可能略大，取决于检测线段）。

### 识别失败怎么办

- 提供枢轴坐标（`--pivot-x --pivot-y`）。
- 提高或降低 `--canny-sigma`（如 0.25、0.4）。
- 确保截图中摆杆占据一定长度，背景不要过于复杂；必要时可裁剪到上半部分主体区域或设置 `--roi`。

### 已知局限
## 视频模式

从视频中自动取样每 N 帧进行角度识别，并输出最小角/最大角与摆幅范围，同时保存对应帧及调试图。

```bash
python angle_detector.py \
  --video /path/to/video.mp4 \
  --sample-every 2 \
  --start-sec 0 --end-sec 20 \
  --canny-sigma 0.33 \
  --hough-threshold-ratio 0.06 --max-line-gap-ratio 0.04 \
  --save-frames-dir out_debug
```

- `--sample-every`：每 N 帧检测一次（默认 2）。
- `--start-sec/--end-sec`：限定处理时间窗口。
- `--save-frames-dir`：保存 `video_min_frame.jpg/video_min_debug.jpg` 与 `video_max_frame.jpg/video_max_debug.jpg`。


- 该方法基于直线检测（Canny + Hough）。若摆杆非直线、存在强反光/遮挡或图像模糊，可能失败。
- 若画面存在多条与摆杆相似的直线，可能误检；提供枢轴坐标可缓解。


