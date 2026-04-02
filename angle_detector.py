#!/usr/bin/env python3
"""手动摆角测量工具。

支持两种模式：
1. 命令行传入两张图片：分别选择最大/最小摆位置的上下端点。
2. Excel 批处理：根据 Excel 每行指定的视频和帧号提取图像，人工点取摆杆并生成结果，自动计算角度差、频率、角速度。
"""

import argparse
import math
import os
import sys
from typing import List, Optional, Tuple

import cv2
from openpyxl import load_workbook

# 类型别名，便于理解
Point = Tuple[int, int]
AnnotatedImage = cv2.Mat


def pick_line_from_array(image: cv2.Mat, window_title: str) -> Tuple[Point, Point, AnnotatedImage]:
    """在图像上交互式选择两个点（摆杆上下端）。"""
    if image is None:
        raise ValueError("输入图像为空")

    window = window_title
    cv2.namedWindow(window, cv2.WINDOW_NORMAL)

    points: List[Point] = []
    scale = 1.5
    height, width = image.shape[:2]
    display_size = (int(width * scale), int(height * scale))

    def on_mouse(event, x, y, flags, param):
        # 将显示坐标折算回原图坐标
        x_orig = int(round(x / scale))
        y_orig = int(round(y / scale))
        if x_orig < 0 or x_orig >= width or y_orig < 0 or y_orig >= height:
            return
        nonlocal points
        if event == cv2.EVENT_LBUTTONDOWN and len(points) < 2:
            points.append((x_orig, y_orig))
        elif event == cv2.EVENT_RBUTTONDOWN:
            if points:
                points.pop()

    cv2.setMouseCallback(window, on_mouse)

    finished = False
    while not finished:
        display = cv2.resize(image, display_size)
        for idx, pt in enumerate(points):
            pt_scaled = (int(pt[0] * scale), int(pt[1] * scale))
            cv2.circle(display, pt_scaled, 6, (0, 0, 255), -1)
            cv2.putText(display, str(idx + 1), (pt_scaled[0] + 8, pt_scaled[1] - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
        if len(points) == 2:
            pts_scaled = [(int(p[0] * scale), int(p[1] * scale)) for p in points]
            cv2.line(display, pts_scaled[0], pts_scaled[1], (0, 255, 0), 2)
            info = "已选两点，马上进入下一张..."
        else:
            info = "左键选点, 右键撤销, r 重置, q 退出"
        cv2.putText(display, info, (int(10 * scale), int(30 * scale)), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(display, info, (int(10 * scale), int(30 * scale)), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
        cv2.imshow(window, display)
        key = cv2.waitKey(10) & 0xFF
        if key in (27, ord("q")):
            cv2.destroyAllWindows()
            sys.exit(0)
        if key == ord("r"):
            points.clear()
        if len(points) == 2:
            cv2.waitKey(600)
            finished = True

    cv2.destroyAllWindows()
    if len(points) != 2:
        raise RuntimeError("未选择到两个点")

    # 制作带标注的输出图像
    annotated = image.copy()
    cv2.line(annotated, points[0], points[1], (0, 255, 0), 4)
    cv2.circle(annotated, points[0], 7, (0, 0, 255), -1)
    cv2.circle(annotated, points[1], 7, (255, 0, 0), -1)
    return points[0], points[1], annotated


def pick_line_from_path(image_path: str, title: str) -> Tuple[Point, Point, AnnotatedImage]:
    """从磁盘读取图片后调用 pick_line_from_array。"""
    image = cv2.imread(image_path, cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(f"无法读取图片: {image_path}")
    return pick_line_from_array(image, title)


def compute_signed_angle_vertical(p1: Point, p2: Point) -> float:
    """计算线段相对竖直方向的带符号角度（右侧为正，左侧为负）。"""
    # 以 y 小的为上端，y 大的为下端，保证方向一致
    if p1[1] > p2[1]:
        top, bottom = p2, p1
    else:
        top, bottom = p1, p2
    dx = bottom[0] - top[0]
    dy = bottom[1] - top[1]
    if dy == 0:
        return 90.0 if dx >= 0 else -90.0
    angle_rad = math.atan2(abs(dx), abs(dy))  # 与竖直的夹角大小
    angle_deg = math.degrees(angle_rad)
    return angle_deg if dx >= 0 else -angle_deg


def add_text(image: AnnotatedImage, text: str, y: int) -> None:
    """叠加带描边的文字。"""
    cv2.putText(image, text, (20, y), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(image, text, (20, y), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2, cv2.LINE_AA)


def pad_to_same_height(img1: AnnotatedImage, img2: AnnotatedImage) -> Tuple[AnnotatedImage, AnnotatedImage]:
    """拉伸较小的图像，使两张图高度一致，方便拼接。"""
    h1, w1 = img1.shape[:2]
    h2, w2 = img2.shape[:2]
    if h1 == h2:
        return img1, img2
    if h1 > h2:
        scale = h1 / h2
        img2_resized = cv2.resize(img2, (int(w2 * scale), h1))
        return img1, img2_resized
    scale = h2 / h1
    img1_resized = cv2.resize(img1, (int(w1 * scale), h2))
    return img1_resized, img2


def extract_frame(video_path: str, frame_index: int) -> Optional[cv2.Mat]:
    """从视频中提取指定帧，失败返回 None。"""
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print(f"无法打开视频: {video_path}")
        return None
    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
    ok, frame = cap.read()
    cap.release()
    if not ok:
        print(f"读取帧 {frame_index} 失败: {video_path}")
        return None
    return frame


def get_video_fps(video_path: str) -> Optional[float]:
    """获取视频帧率，失败返回 None。"""
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print(f"无法打开视频以获取帧率: {video_path}")
        return None
    fps = cap.get(cv2.CAP_PROP_FPS)
    cap.release()
    if fps and fps > 0:
        return fps
    print(f"视频 {video_path} 未能提供有效帧率。")
    return None


def save_result_image(
    img_max: AnnotatedImage,
    img_min: AnnotatedImage,
    angle_max: float,
    angle_min: float,
    out_path: str,
    frame_max: Optional[int] = None,
    time_max: Optional[float] = None,
    frame_min: Optional[int] = None,
    time_min: Optional[float] = None,
    freq: Optional[float] = None,
    omega: Optional[float] = None,
) -> None:
    """拼接两张标注图并添加角度/时间/帧号/频率/角速度信息。"""
    y1, y2, y3 = 40, 80, 120
    add_text(img_max, f"Max angle (vs vertical): {angle_max:.2f} deg", y1)
    if frame_max is not None:
        add_text(img_max, f"Frame: {frame_max}  Time: {time_max:.2f}s", y2)
    add_text(img_min, f"Min angle (vs vertical): {angle_min:.2f} deg", y1)
    if frame_min is not None:
        add_text(img_min, f"Frame: {frame_min}  Time: {time_min:.2f}s", y2)
    if freq is not None and omega is not None:
        add_text(img_max, f"Frequency: {freq:.3f} Hz", y3)
        add_text(img_min, f"Angular velocity: {omega:.3f} rad/s", y3)

    swing = abs(angle_max - angle_min)
    left, right = pad_to_same_height(img_max, img_min)
    combined = cv2.hconcat([left, right])
    result = cv2.copyMakeBorder(combined, 0, 100, 0, 0, cv2.BORDER_CONSTANT, value=(0, 0, 0))
    swing_text = f"Angle difference: {swing:.2f} deg"
    detail_text = []
    if freq is not None:
        detail_text.append(f"f={freq:.3f} Hz")
    if omega is not None:
        detail_text.append(f"omega={omega:.3f} rad/s")
    bottom_text = swing_text + (" | " + " | ".join(detail_text) if detail_text else "")
    cv2.putText(result, bottom_text, (20, result.shape[0] - 30), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.imwrite(out_path, result)


def process_image_pair(path_max: str, path_min: str, out_path: str) -> None:
    """处理双图模式：分别选点，计算角度，保存结果图。"""
    print("开始选择最大摆幅图的摆杆上下端点...")
    p1_max, p2_max, annotated_max = pick_line_from_path(path_max, "Max Swing Image")
    angle_max = compute_signed_angle_vertical(p1_max, p2_max)

    print("开始选择最小摆幅图的摆杆上下端点...")
    p1_min, p2_min, annotated_min = pick_line_from_path(path_min, "Min Swing Image")
    angle_min = compute_signed_angle_vertical(p1_min, p2_min)

    save_result_image(annotated_max, annotated_min, angle_max, angle_min, out_path)

    print("\n—— 手动摆角测量结果 ——")
    print(f"最大位相对水平角度: {angle_max:.2f} 度")
    print(f"最小位相对水平角度: {angle_min:.2f} 度")
    print(f"摆幅角度差: {abs(angle_max - angle_min):.2f} 度")
    print(f"结果图片保存至: {out_path}")


def process_excel(excel_path: str, video_dir: str, out_dir: str, default_result_name: str) -> None:
    """批处理模式：读取 Excel，多行依次处理。"""
    wb = load_workbook(excel_path)
    ws = wb.active

    if ws.max_row < 2:
        print("Excel 表中没有数据行。")
        return

    # 如果列头不足，则补齐 result / frequency / angular_velocity
    headers = [ws.cell(1, col).value for col in range(1, ws.max_column + 1)]
    header_map = {
        5: "result",
        6: "frequency",
        7: "angular_velocity",
        8: "angle_max",
        9: "angle_min",
        10: "frame_rate",
    }
    for col_idx, title in header_map.items():
        if len(headers) < col_idx or ws.cell(1, col_idx).value in (None, ""):
            ws.cell(1, col_idx).value = title

    os.makedirs(out_dir, exist_ok=True)

    for row_idx in range(2, ws.max_row + 1):
        case_id = ws.cell(row_idx, 1).value
        video_name = ws.cell(row_idx, 2).value
        frame_a = ws.cell(row_idx, 3).value
        frame_b = ws.cell(row_idx, 4).value

        if not video_name or frame_a is None or frame_b is None:
            continue

        try:
            frame_a = int(frame_a)
            frame_b = int(frame_b)
        except ValueError:
            print(f"第 {row_idx} 行: 帧号不是有效整数")
            continue

        video_path = os.path.join(video_dir, str(video_name))
        if not os.path.exists(video_path):
            print(f"第 {row_idx} 行: 找不到视频 -> {video_path}")
            continue

        print(f"\n处理第 {row_idx} 行: ID={case_id}, 视频={video_name}, 帧号=({frame_a}, {frame_b})")

        frame_rate = get_video_fps(video_path) or 120

        frame_max = extract_frame(video_path, frame_a)
        frame_min = extract_frame(video_path, frame_b)
        if frame_max is None or frame_min is None:
            print(f"第 {row_idx} 行: 无法提取所需帧")
            continue

        title_max = f"ID {case_id} - Frame {frame_a}"
        title_min = f"ID {case_id} - Frame {frame_b}"

        p1_max, p2_max, annotated_max = pick_line_from_array(frame_max, title_max)
        angle_max = compute_signed_angle_vertical(p1_max, p2_max)

        p1_min, p2_min, annotated_min = pick_line_from_array(frame_min, title_min)
        angle_min = compute_signed_angle_vertical(p1_min, p2_min)

        half_period_time = abs(frame_b - frame_a) / frame_rate if frame_rate else 0.0
        full_period_time = half_period_time * 2
        frequency = (1.0 / full_period_time) if full_period_time else 0.0
        angle_diff = abs(angle_max - angle_min)
        angular_velocity_rad = math.radians(angle_diff) / half_period_time if half_period_time else 0.0

        out_name = f"{case_id}_result.png" if case_id else default_result_name
        out_path = os.path.join(out_dir, out_name)

        save_result_image(
            annotated_max,
            annotated_min,
            angle_max,
            angle_min,
            out_path,
            frame_max=frame_a,
            time_max=frame_a / frame_rate if frame_rate else None,
            frame_min=frame_b,
            time_min=frame_b / frame_rate if frame_rate else None,
            freq=frequency,
            omega=angular_velocity_rad,
        )

        ws.cell(row_idx, 5).value = angle_diff
        ws.cell(row_idx, 6).value = frequency
        ws.cell(row_idx, 7).value = angular_velocity_rad
        ws.cell(row_idx, 8).value = angle_max
        ws.cell(row_idx, 9).value = angle_min
        ws.cell(row_idx, 10).value = frame_rate

        wb.save(excel_path)

        print(
            f"已保存 {out_path} | 角差 {angle_diff:.2f} 度 | 频率 {frequency:.3f} Hz | 角速度 {angular_velocity_rad:.3f} rad/s"
        )

    wb.save(excel_path)
    print(f"\nExcel 已更新: {excel_path}")


def parse_args() -> argparse.Namespace:
    """解析命令行参数。"""
    parser = argparse.ArgumentParser(description="手动摆角测量")
    parser.add_argument("image_max", nargs="?", help="最大摆幅图片路径")
    parser.add_argument("image_min", nargs="?", help="最小摆幅图片路径")
    parser.add_argument("--out-image", default="manual_result.png", help="输出图片路径")
    parser.add_argument("--excel", help="Excel 文件路径，批量处理")
    parser.add_argument("--video-dir", default="origin_video", help="视频所在目录")
    parser.add_argument("--out-dir", default="results", help="批处理结果图输出目录")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if args.excel:
        if not os.path.exists(args.excel):
            print(f"Excel 文件不存在: {args.excel}")
            return
        process_excel(args.excel, args.video_dir, args.out_dir, args.out_image)
        return

    if not args.image_max or not args.image_min:
        print("请提供两张图片，或使用 --excel 进入批量模式。")
        return

    process_image_pair(args.image_max, args.image_min, args.out_image)


if __name__ == "__main__":
    main()


