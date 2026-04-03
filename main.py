#!/usr/bin/env python3
import argparse
import os
import cv2

# 从各自高度内聚的模块中导入工具和检测器
from detectors import ManualDetector, MLDetector
from utils.io_utils import (
    extract_frame,
    get_video_fps,
    save_result_image,
    read_excel_tasks,
    write_excel_results,
    add_text
)
from utils.math_utils import (
    compute_signed_vertical_angle,
    compute_swing_diff,
    compute_frequency,
    compute_angular_velocity
)

def run_single_mode(img_path: str, out_path: str, detector):
    """单图处理模式：直接输入图像，计算一个角度并保存。"""
    image = cv2.imread(img_path)
    if image is None:
        print(f"无法读取图片: {img_path}")
        return
        
    p1, p2, annotated = detector.detect(image, f"Single Angle: {os.path.basename(img_path)}")
    angle = compute_signed_vertical_angle(p1, p2)
    
    add_text(annotated, f"Angle vs vertical: {angle:.2f} deg", 40)
    cv2.imwrite(out_path, annotated)
    print(f"单图模式处理完毕！角度: {angle:.2f}。标注图已在: {out_path}。")

def run_dual_mode(img_max_path: str, img_min_path: str, out_path: str, detector):
    """双图处理模式：分别选点，计算摆幅和角度差并合并输出大图。"""
    img_max = cv2.imread(img_max_path)
    img_min = cv2.imread(img_min_path)
    
    p1_max, p2_max, ann_max = detector.detect(img_max, "Max Swing Image")
    angle_max = compute_signed_vertical_angle(p1_max, p2_max)
    
    p1_min, p2_min, ann_min = detector.detect(img_min, "Min Swing Image")
    angle_min = compute_signed_vertical_angle(p1_min, p2_min)
    
    save_result_image(ann_max, ann_min, angle_max, angle_min, out_path)
    print(f"双图模式完成！最大: {angle_max:.2f}°，最小: {angle_min:.2f}°。差距: {abs(angle_max - angle_min):.2f}°")

def run_excel_batch_mode(excel_path: str, video_dir: str, out_dir: str, detector):
    """Excel 批处理模式：提取多行参数执行。"""
    tasks = read_excel_tasks(excel_path)
    if not tasks:
        print("未获取到任务行，或 Excel 格式不正确。")
        return

    os.makedirs(out_dir, exist_ok=True)
    updates = []
    
    for task in tasks:
        row_idx = task["row_idx"]
        video_name = task["video_name"]
        frame_a = task["frame_a"]
        frame_b = task["frame_b"]
        
        if not video_name or frame_a is None:
            continue
            
        video_path = os.path.join(video_dir, str(video_name))
        if not os.path.exists(video_path):
            print(f"({row_idx}行) 找不到视频: {video_path}")
            continue

        fps = get_video_fps(video_path) or 120.0
        
        is_single_frame = frame_b is None or str(frame_b).strip() == ""
        
        if is_single_frame:
            frame_img = extract_frame(video_path, int(frame_a))
            if frame_img is None:
                continue
                
            p1, p2, ann_img = detector.detect(frame_img, f"Row {row_idx}: frame {frame_a}")
            angle = compute_signed_vertical_angle(p1, p2)
            
            add_text(ann_img, f"Angle vs vertical: {angle:.2f} deg", 40)
            out_name = os.path.join(out_dir, f"r{row_idx}_f{frame_a}_result.png")
            cv2.imwrite(out_name, ann_img)
            
            updates.append({"row_idx": row_idx, 4: angle})
            print(f"行 {row_idx} 处理完成(单帧)，角度: {angle:.2f}")
        else:
            fa, fb = int(frame_a), int(frame_b)
            img_a = extract_frame(video_path, fa)
            img_b = extract_frame(video_path, fb)
            if img_a is None or img_b is None:
                continue

            p1_a, p2_a, ann_a = detector.detect(img_a, f"Row {row_idx}: ID {task['id']} - Max Frame {fa}")
            ang_a = compute_signed_vertical_angle(p1_a, p2_a)

            p1_b, p2_b, ann_b = detector.detect(img_b, f"Row {row_idx}: ID {task['id']} - Min Frame {fb}")
            ang_b = compute_signed_vertical_angle(p1_b, p2_b)
            
            ang_diff = compute_swing_diff(ang_a, ang_b)
            half_t = abs(fb - fa) / fps if fps else 0.0
            freq = compute_frequency(half_t)
            omega = compute_angular_velocity(ang_diff, half_t)

            out_n = f"{task['id']}_result.png" if task.get("id") else f"row{row_idx}_result.png"
            save_result_image(
                ann_a, ann_b, ang_a, ang_b, 
                os.path.join(out_dir, out_n),
                frame_max=fa, time_max=fa/fps,
                frame_min=fb, time_min=fb/fps,
                freq=freq, omega=omega
            )
            
            updates.append({
                "row_idx": row_idx,
                5: ang_diff, 6: freq, 7: omega,
                8: ang_a, 9: ang_b, 10: fps
            })
            print(f"行 {row_idx} 处理完成(双帧)，摆幅: {ang_diff:.2f}°")
            
    headers = {
        4: "result", 5: "result(diff)", 6: "frequency", 
        7: "angular_velocity", 8: "angle_max", 9: "angle_min", 10: "frame_rate"
    }
    write_excel_results(excel_path, updates, headers=headers)
    print(f"所有批处理执行完毕！Excel 已更新: {excel_path}")


def main():
    parser = argparse.ArgumentParser(description="Pendulum Tracker: 模块化的物理摆极值测量工具")
    parser.add_argument("--mode", choices=["manual", "ai"], default="manual", help="选择检测模式: manual(手动), ai(神经网络)")
    parser.add_argument("--model-path", default="models/best.pt", help="AI模式下指定模型权重的路径")
    parser.add_argument("--source", choices=["img", "img-pair", "excel"], default="excel", help="选择要解析的目标模式：单图/双图/Excel批量数据分析")
    
    parser.add_argument("--img", help="单张图片路径 (--source img 时必填)")
    parser.add_argument("--img-max", help="最大振幅图片 (--source img-pair 时必填)")
    parser.add_argument("--img-min", help="最小振幅图片 (--source img-pair 时必填)")
    
    parser.add_argument("--excel", default="data_input.xlsx", help="多行数据分析输入文件 (--source excel 时必填)")
    parser.add_argument("--video-dir", default="origin_video", help="视频根目录 (--source excel 时视频抽样定位使用)")
    parser.add_argument("--out-dir", default="results", help="结果图存放路徑")
    
    args = parser.parse_args()

    print(f"当前工作模式: {args.mode.upper()}")
    # 初始化 Detector
    if args.mode == "ai":
        detector = MLDetector(args.model_path)
    else:
        detector = ManualDetector()

    if args.source == "excel":
        if not os.path.exists(args.excel):
            print(f"找不到指定的 Excel: {args.excel}")
            return
        run_excel_batch_mode(args.excel, args.video_dir, args.out_dir, detector)
    elif args.source == "img-pair":
        if not args.img_max or not args.img_min:
            print("双张模式必须提供 --img-max 与 --img-min！")
            return
        out_path = os.path.join(args.out_dir, "dual_result.png")
        os.makedirs(args.out_dir, exist_ok=True)
        run_dual_mode(args.img_max, args.img_min, out_path, detector)
    elif args.source == "img":
        if not args.img:
            print("单图模式必须提供 --img！")
            return
        out_path = os.path.join(args.out_dir, "single_result.png")
        os.makedirs(args.out_dir, exist_ok=True)
        run_single_mode(args.img, out_path, detector)
    else:
        parser.print_help()

if __name__ == "__main__":
    main()