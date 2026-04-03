import os
import cv2
from openpyxl import load_workbook, Workbook
from typing import Optional, Tuple, List, Dict, Any

Point = Tuple[int, int]
AnnotatedImage = cv2.Mat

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
        print(f"无法获取视频帧率: {video_path}")
        return None
    fps = cap.get(cv2.CAP_PROP_FPS)
    cap.release()
    if fps and fps > 0:
        return fps
    return None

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
    """拼接两张标注图并添加角度、频率、角速度等信息并保存。"""
    y1, y2, y3 = 40, 80, 120
    add_text(img_max, f"Max angle: {angle_max:.2f} deg", y1)
    if frame_max is not None and time_max is not None:
        add_text(img_max, f"Frame: {frame_max}  Time: {time_max:.2f}s", y2)
        
    add_text(img_min, f"Min angle: {angle_min:.2f} deg", y1)
    if frame_min is not None and time_min is not None:
        add_text(img_min, f"Frame: {frame_min}  Time: {time_min:.2f}s", y2)
        
    if freq is not None and omega is not None:
        add_text(img_max, f"Frequency: {freq:.3f} Hz", y3)
        add_text(img_min, f"Angular velocity: {omega:.3f} rad/s", y3)

    swing = abs(angle_max - angle_min)
    left, right = pad_to_same_height(img_max, img_min)
    combined = cv2.hconcat([left, right])
    result = cv2.copyMakeBorder(combined, 0, 100, 0, 0, cv2.BORDER_CONSTANT, value=(0, 0, 0))
    
    swing_text = f"Angle diff: {swing:.2f} deg"
    detail_text = []
    if freq is not None:
        detail_text.append(f"f={freq:.3f} Hz")
    if omega is not None:
        detail_text.append(f"omega={omega:.3f} rad/s")
        
    bottom_text = swing_text + (" | " + " | ".join(detail_text) if detail_text else "")
    cv2.putText(result, bottom_text, (20, result.shape[0] - 30), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2, cv2.LINE_AA)
    
    cv2.imwrite(out_path, result)


def read_excel_tasks(excel_path: str) -> List[Dict[str, Any]]:
    """
    通用读取 Excel 任务，兼容单图或双图 Excel 格式。
    读取第一至第四列分别为: ID, 视频名, 帧A, 帧B (如果有的话)。
    """
    if not os.path.exists(excel_path):
        return []
    wb = load_workbook(excel_path, data_only=True)
    ws = wb.active
    tasks = []
    
    for row_idx in range(2, ws.max_row + 1):
        task = {
            "row_idx": row_idx,
            "id": ws.cell(row_idx, 1).value,
            "video_name": ws.cell(row_idx, 2).value,
            "frame_a": ws.cell(row_idx, 3).value,
            "frame_b": ws.cell(row_idx, 4).value if ws.max_column >= 4 else None,
        }
        tasks.append(task)
    return tasks


def write_excel_results(excel_path: str, updates: List[Dict[int, Any]], headers: Dict[int, str] = None) -> None:
    """
    通用的 Excel 数据写入函数。
    updates 结构: [{'row_idx': 2, 5: 12.3, 6: 0.5}, ...] （键为列序号或特定的字符串标识）
    headers 结构: {5: "result", 6: "frequency"}
    """
    if not os.path.exists(excel_path):
        wb = Workbook()
        ws = wb.active
    else:
        wb = load_workbook(excel_path)
        ws = wb.active

    # 填充空表头
    if headers:
        for col_idx, text in headers.items():
            if not ws.cell(1, col_idx).value:
                ws.cell(1, col_idx).value = text

    # 写入行数据
    for row_data in updates:
        row_idx = row_data.get("row_idx")
        if not row_idx:
            row_idx = ws.max_row + 1 # 缺省则追加
            
        for k, v in row_data.items():
            if k == "row_idx":
                continue
            ws.cell(row_idx, k).value = v

    wb.save(excel_path)
