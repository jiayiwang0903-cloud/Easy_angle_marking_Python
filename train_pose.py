import os
from ultralytics import YOLO

def train():
    """
    YOLOv8-Pose 关键点检测模型训练脚本。
    """
    # 1. 加载预训练的 YOLOv8 姿态估计模型 (Nano版最快，如果本地没有会自动下载)
    model = YOLO("yolov8n-pose.pt")

    print("开始训练模型...")
    # 2. 开始训练
    # 使用 OS 获取绝对路径，防止 ultralytics 找不到带有空格的文件夹路径
    data_path = os.path.abspath("Keypoint Detection.v2i.yolov8/data.yaml")
    
    results = model.train(
        data=data_path,             # 使用绝对路径
        epochs=200,                 # 训练 200 轮
        imgsz=1920,                 # 图片大小
        batch=8,                    # 每次放入显存的图片张数(若显存溢出可改为8或4)
        name="pendulum_pose",       # 训练结果保存目录的名字
        patience=20,                # 早停机制：20轮准确率不上升则停止训练
        workers=4,                  # 数据加载线程数
        device="mps"                # 【新增】：强制指定使用 Mac 本地的 Apple Silicon GPU 进行加速！
    )
    
    print("\n训练完成！")
    print("最佳模型权重保存在: runs/pose/pendulum_pose/weights/best.pt")

if __name__ == "__main__":
    train()
