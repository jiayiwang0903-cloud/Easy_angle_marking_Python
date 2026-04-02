#!/usr/bin/env python3
"""简单的单图（或单帧）手动摆角测量工具。

两种使用方式：
1. 直接传入一张图片：窗口中点选摆杆上下端，输出角度、保存标注图、可写入 Excel。
2. 通过 Excel 批处理：表头格式须为 [No, Video_name, frame, result]，
   程序会从指定视频目录提取对应帧，交互式标注角度，并将结果写回 result 列，同时保存标注图。
"""

import argparse
import math
import os
import sys
from typing import List, Tuple, Optional

import cv2
from openpyxl import Workbook, load_workbook

Point = Tuple[int, int]
AnnotatedImage = cv2.Mat

# ------------------------------------------------------------
# 交互选点
# ------------------------------------------------------------

def pick_line(image: cv2.Mat, window_title: str = "Select Pendulum Line") -> Tuple[Point, Point, AnnotatedImage]:
    if image is None:
        raise ValueError("输入图像为空，无法标注")

    window = window_title
    cv2.namedWindow(window, cv2.WINDOW_NORMAL)

    points: List[Point] = []
    scale = 1.5  # 显示缩放比例
    h, w = image.shape[:2]
    disp_size = (int(w * scale), int(h * scale))

    def on_mouse(event, x, y, flags, param):
        nonlocal points
        x_orig = int(round(x / scale))
        y_orig = int(round(y / scale))
        if x_orig < 0 or x_orig >= w or y_orig < 0 or y_orig >= h:
            return
        if event == cv2.EVENT_LBUTTONDOWN and len(points) < 2:
            points.append((x_orig, y_orig))
        elif event == cv2.EVENT_RBUTTONDOWN:
            if points:
                points.pop()

    cv2.setMouseCallback(window, on_mouse)

    finished = False
    while not finished:
        display = cv2.resize(image, disp_size)
        for idx, pt in enumerate(points):
            pt_scaled = (int(pt[0] * scale), int(pt[1] * scale))
            cv2.circle(display, pt_scaled, 6, (0, 0, 255), -1)
            cv2.putText(display, str(idx + 1), (pt_scaled[0] + 8, pt_scaled[1] - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
        if len(points) == 2:
            pts_scaled = [(int(p[0] * scale), int(p[1] * scale)) for p in points]
            cv2.line(display, pts_scaled[0], pts_scaled[1], (0, 255, 0), 2)
            info = "选满两点，稍候进入下一步..."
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
        raise RuntimeError("未选满两个点")

    annotated = image.copy()
    cv2.line(annotated, points[0], points[1], (0, 255, 0), 4)
    cv2.circle(annotated, points[0], 7, (0, 0, 255), -1)
    cv2.circle(annotated, points[1], 7, (255, 0, 0), -1)
    return points[0], points[1], annotated


# ------------------------------------------------------------
# 数学运算与输出
# ------------------------------------------------------------

def compute_signed_vertical_angle(p1: Point, p2: Point) -> float:
    """计算线段相对竖直方向的带符号角度（右偏为正，左偏为负）。"""
    if p1[1] > p2[1]:
        top, bottom = p2, p1
    else:
        top, bottom = p1, p2
    dx = bottom[0] - top[0]
    dy = bottom[1] - top[1]
    if dy == 0:
        return 90.0 if dx >= 0 else -90.0
    angle_rad = math.atan2(abs(dx), abs(dy))
    angle_deg = math.degrees(angle_rad)
    return angle_deg if dx >= 0 else -angle_deg


def add_text(image: AnnotatedImage, text: str, y: int) -> None:
    cv2.putText(image, text, (20, y), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(image, text, (20, y), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2, cv2.LINE_AA)


def save_excel_row(excel_path: str, headers: Tuple[str, ...], row_values: Tuple) -> None:
    """追加写入 Excel（若不存在则创建并写入表头）。"""
    if os.path.exists(excel_path):
        wb = load_workbook(excel_path)
        ws = wb.active
        if ws.max_row == 0:
            ws.append(headers)
    else:
        wb = Workbook()
        ws = wb.active
        ws.title = "Angles"
        ws.append(headers)

    ws.append(row_values)
    wb.save(excel_path)


# ------------------------------------------------------------
# 文件夹批处理模式（多图）
# ------------------------------------------------------------

def process_image_directory(image_dir: str, out_dir: str, excel_path: str) -> None:
    """遍历文件夹中的图片，逐张标注角度并输出到 Excel。"""
    if not os.path.isdir(image_dir):
        raise FileNotFoundError(f"图片文件夹不存在: {image_dir}")

    os.makedirs(out_dir, exist_ok=True)

    supported_exts = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff"}
    image_files = [
        fname
        for fname in sorted(os.listdir(image_dir))
        if os.path.splitext(fname)[1].lower() in supported_exts
    ]
    if not image_files:
        print(f"目录 {image_dir} 中未找到可处理的图片。")
        return

    headers = ("filename", "angle_deg")
    print(f"共检测到 {len(image_files)} 张图片，逐张标注中...")
    for fname in image_files:
        image_path = os.path.join(image_dir, fname)
        image = cv2.imread(image_path, cv2.IMREAD_COLOR)
        if image is None:
            print(f"跳过无法读取的图片: {image_path}")
            continue

        title = f"{fname} - 标注角度"
        p1, p2, annotated = pick_line(image, title)
        angle = compute_signed_vertical_angle(p1, p2)
        add_text(annotated, f"Angle vs vertical: {angle:.2f} deg", 40)

        base_name, _ = os.path.splitext(fname)
        out_path = os.path.join(out_dir, f"{base_name}_marked.png")
        cv2.imwrite(out_path, annotated)
        save_excel_row(excel_path, headers, (fname, angle))

        print(f"{fname}: 角度 {angle:.2f} 度，标注图 -> {out_path}")

    print(f"\nExcel 结果已生成: {excel_path}")


# ------------------------------------------------------------
# 单图模式
# ------------------------------------------------------------

def process_single_image(image_path: str, out_image: str, excel_path: Optional[str]) -> None:
    image = cv2.imread(image_path, cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(f"无法读取图片: {image_path}")

    p1, p2, annotated = pick_line(image)
    angle = compute_signed_vertical_angle(p1, p2)
    add_text(annotated, f"Angle vs vertical: {angle:.2f} deg", 40)

    cv2.imwrite(out_image, annotated)
    print("\n—— 单图测量结果 ——")
    print(f"图片: {image_path}")
    print(f"角度(相对竖直，右正左负): {angle:.2f} 度")
    print(f"标注图已保存: {out_image}")

    if excel_path:
        save_excel_row(excel_path, ("filename", "angle_deg"), (image_path, angle))
        print(f"角度已写入 Excel: {excel_path}")


# ------------------------------------------------------------
# Excel 批处理模式（单帧）
# ------------------------------------------------------------

def extract_frame(video_path: str, frame_index: int) -> Optional[cv2.Mat]:
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print(f"无法打开视频: {video_path}")
        return None
    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
    ok, frame = cap.read()
    cap.release()
    if not ok:
        print(f"读取视频 {video_path} 的帧 {frame_index} 失败")
        return None
    return frame


def process_excel(excel_path: str, video_dir: str, out_dir: str) -> None:
    """按 Excel 表 [No, Video_name, frame, result] 批量处理。"""
    wb = load_workbook(excel_path)
    ws = wb.active
    if ws.max_row < 2:
        print("Excel 表中没有数据行。")
        return

    os.makedirs(out_dir, exist_ok=True)

    for row_idx in range(2, ws.max_row + 1):
        case_id = ws.cell(row_idx, 1).value
        video_name = ws.cell(row_idx, 2).value
        frame_idx = ws.cell(row_idx, 3).value

        if video_name in (None, "") or frame_idx is None:
            continue
        try:
            frame_idx = int(frame_idx)
        except ValueError:
            print(f"第 {row_idx} 行: 帧号无效，跳过")
            continue

        video_path = os.path.join(video_dir, str(video_name))
        if not os.path.exists(video_path):
            print(f"第 {row_idx} 行: 视频不存在 -> {video_path}")
            continue

        frame = extract_frame(video_path, frame_idx)
        if frame is None:
            continue

        title = f"{case_id or row_idx} - {video_name} - frame {frame_idx}"
        p1, p2, annotated = pick_line(frame, title)
        angle = compute_signed_vertical_angle(p1, p2)
        add_text(annotated, f"Angle vs vertical: {angle:.2f} deg", 40)

        out_name = f"{case_id}_result.png" if case_id else f"row{row_idx}_result.png"
        out_path = os.path.join(out_dir, out_name)
        cv2.imwrite(out_path, annotated)
        ws.cell(row_idx, 4).value = angle
        wb.save(excel_path)

        print(
            f"第 {row_idx} 行完成 -> 视频 {video_name}, 帧 {frame_idx}, 角度 {angle:.2f} 度, 标注图 {out_path}"
        )

    wb.save(excel_path)
    print(f"\nExcel 已更新: {excel_path}")


# ------------------------------------------------------------
# 入口
# ------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="单图/单帧手动摆角测量")
    parser.add_argument("image", nargs="?", help="单图模式下的图片路径")
    parser.add_argument("--out-image", default=None, help="输出标注图路径，默认在原始文件名后追加 _marked.png")
    parser.add_argument("--excel", help="Excel 表路径，批处理模式下必填")
    parser.add_argument("--video-dir", default="origin_video", help="视频所在目录，用于 Excel 模式截帧")
    parser.add_argument("--out-dir", default="simple_results", help="批处理标注图输出目录")
    parser.add_argument("--single-excel", help="单图模式下追加写入的 Excel 文件")
    parser.add_argument("--image-dir", help="直接指定图片文件夹，逐张标注角度")
    parser.add_argument("--image-dir-out", default="folder_results", help="图片文件夹模式下标注图输出目录")
    parser.add_argument(
        "--image-dir-excel",
        default="folder_angles.xlsx",
        help="图片文件夹模式下的 Excel 输出路径",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if args.excel:
        if not os.path.exists(args.excel):
            print(f"Excel 文件不存在: {args.excel}")
            return
        process_excel(args.excel, args.video_dir, args.out_dir)
        return

    if args.image_dir:
        excel_output = args.image_dir_excel
        if not os.path.isabs(excel_output):
            excel_output = os.path.join(args.image_dir, excel_output)
        process_image_directory(args.image_dir, args.image_dir_out, excel_output)
        return

    if not args.image:
        print("请提供图片路径，或使用 --excel 进入批量模式。")
        return

    out_image = args.out_image or os.path.splitext(args.image)[0] + "_marked.png"
    process_single_image(args.image, out_image, args.single_excel)


if __name__ == "__main__":
    main()
