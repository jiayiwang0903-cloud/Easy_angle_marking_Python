import os
import cv2
from pathlib import Path
from utils.io_utils import read_excel_tasks

def extract_frames_from_excel(excel_path="data_input.xlsx", video_dir="origin_video", out_dir="datasets/images"):
    """
    根据 Excel 文件提供的视频名和帧号，精确抽取图像作为数据集。
    """
    os.makedirs(out_dir, exist_ok=True)
    
    tasks = read_excel_tasks(excel_path)
    if not tasks:
        print(f"未能从 {excel_path} 读取到任务或文件不存在！")
        return

    # 按视频名称将需要抽取的帧号汇总，避免同一个视频被反复打开读取
    frames_by_video = {}
    for task in tasks:
        v_name = task.get("video_name")
        if not v_name:
            continue
            
        if v_name not in frames_by_video:
            frames_by_video[v_name] = set()
            
        # 提取 frame_a 和 frame_b (如果存在)
        if task.get("frame_a") is not None:
            try:
                frames_by_video[v_name].add(int(task["frame_a"]))
            except ValueError:
                pass
        if task.get("frame_b") is not None:
            try:
                frames_by_video[v_name].add(int(task["frame_b"]))
            except ValueError:
                pass

    saved_count = 0

    for v_name, frames in frames_by_video.items():
        vp = os.path.join(video_dir, str(v_name))
        if not os.path.exists(vp):
            print(f"找不到视频: {vp}")
            continue
            
        cap = cv2.VideoCapture(vp)
        if not cap.isOpened():
            print(f"无法打开视频: {vp}")
            continue
            
        # 排序后依次提取，提高读取效率
        for idx in sorted(list(frames)):
            cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ret, frame = cap.read()
            if ret:
                # 生成文件名: 视频名_帧号.jpg
                v_stem = Path(vp).stem
                out_name = f"{v_stem}_frame_{idx:05d}.jpg"
                out_path = os.path.join(out_dir, out_name)
                cv2.imwrite(out_path, frame)
                saved_count += 1
                
        cap.release()
        print(f"已从 {v_name} 抽取 {len(frames)} 帧。")
        
    print(f"\n精确抽帧完成！共抽取了 {saved_count} 帧，保存在 '{out_dir}' 目录下。")

if __name__ == "__main__":
    extract_frames_from_excel()

