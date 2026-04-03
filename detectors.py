import cv2
import sys
import numpy as np
from typing import Tuple

Point = Tuple[int, int]
AnnotatedImage = cv2.Mat

class MLDetector:
    """
    基于 YOLOv11-Pose (或者 ONNX 格式) 关键点检测的全自动检测器。
    读取深学习模型进行推理，直接输出识别的两个关键点。
    """
    def __init__(self, model_path: str = "models/best.pt"):
        try:
            from ultralytics import YOLO
        except ImportError:
            raise ImportError("自动检测模式需要 ultralytics 库，请运行: pip install ultralytics")
            
        import os
        self.model_path = model_path
        if not os.path.exists(model_path):
            print(f"警告: 找不到模型文件 {model_path}。")
            self.model = None
        else:
            # 兼容 .pt 或 .onnx 格式
            task_type = "pose" if model_path.endswith(".onnx") else None
            self.model = YOLO(model_path, task=task_type)

    def detect(self, image: np.ndarray, window_title: str = "Auto Detect") -> Tuple[Tuple[int, int], Tuple[int, int], np.ndarray]:
        if image is None:
            raise ValueError("输入图像为空")

        annotated = image.copy()
        h, w = image.shape[:2]
        
        # 兜底坐标：如果什么都没检测到，就返回一个默认的中心点竖直线
        default_p1 = (w // 2, int(h * 0.3))
        default_p2 = (w // 2, int(h * 0.7))

        if self.model is None:
            print("模型未加载，返回默认锚点坐标。")
            return default_p1, default_p2, annotated

        # 使用模型进行预测
        results = self.model(image, verbose=False)
        
        if len(results) == 0 or results[0].keypoints is None or len(results[0].keypoints) == 0:
            print("警告: 深度模型未输出任何姿态关键点(Keypoints)！")
            return default_p1, default_p2, annotated
            
        kpts = results[0].keypoints.xy[0].cpu().numpy()
        
        if len(kpts) < 2:
            print("警告: 当前目标检测到的关键点不足2个！")
            return default_p1, default_p2, annotated
            
        p1 = (int(kpts[0][0]), int(kpts[0][1]))
        p2 = (int(kpts[1][0]), int(kpts[1][1]))
        
        if p1 == (0, 0) or p2 == (0, 0):
            print("警告: 关键点被遮挡返回 (0, 0)，使用默认坐标！")
            return default_p1, default_p2, annotated

        cv2.line(annotated, p1, p2, (0, 255, 0), 3)
        cv2.circle(annotated, p1, 8, (0, 0, 255), -1)
        cv2.circle(annotated, p2, 8, (255, 0, 0), -1)

        return p1, p2, annotated


class ManualDetector:
    """
    手动交互式检测器。
    通过弹出 OpenCV 窗口，让人工使用鼠标点选摆杆的上下端点。
    """
    def __init__(self, scale: float = 1.5):
        self.scale = scale

    def detect(self, image: cv2.Mat, display_title: str = "Select Points") -> Tuple[Point, Point, AnnotatedImage]:
        """
        弹窗展示图像，捕获用户鼠标点击的两点并返回。
        注：这里完全封存了原有的拾取逻辑，保证纯净和内聚。
        """
        if image is None:
            raise ValueError("传入检测器的图像为空。")

        cv2.namedWindow(display_title, cv2.WINDOW_NORMAL)

        points = []
        scale = self.scale
        height, width = image.shape[:2]
        display_size = (int(width * scale), int(height * scale))

        def on_mouse(event, x, y, flags, param):
            x_orig = int(round(x / scale))
            y_orig = int(round(y / scale))
            # 限制不出界
            if x_orig < 0 or x_orig >= width or y_orig < 0 or y_orig >= height:
                return
                
            if event == cv2.EVENT_LBUTTONDOWN and len(points) < 2:
                points.append((x_orig, y_orig))
            elif event == cv2.EVENT_RBUTTONDOWN:
                if points:
                    points.pop()

        cv2.setMouseCallback(display_title, on_mouse)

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
                info = "Selected 2 points, processing..."
            else:
                info = "Left click: point, Right: undo, r: reset, q: quit"
            
            cv2.putText(display, info, (int(10 * scale), int(30 * scale)), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 3, cv2.LINE_AA)
            cv2.putText(display, info, (int(10 * scale), int(30 * scale)), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
            cv2.imshow(display_title, display)
            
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
            raise RuntimeError("未选满两个点。")

        # 生成带标记的输出图像
        annotated = image.copy()
        cv2.line(annotated, points[0], points[1], (0, 255, 0), 4)
        cv2.circle(annotated, points[0], 7, (0, 0, 255), -1)
        cv2.circle(annotated, points[1], 7, (255, 0, 0), -1)
        
        return points[0], points[1], annotated
