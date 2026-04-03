import math
from typing import Tuple

Point = Tuple[int, int]

def compute_signed_vertical_angle(p1: Point, p2: Point) -> float:
    """
    计算线段相对竖直方向的带符号角度（右侧为正，左侧为负）。
    """
    # 以 y 小的为上端，y 大的为下端，保证方向一致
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

def compute_swing_diff(angle_max: float, angle_min: float) -> float:
    """
    计算摆幅的角度差值（绝对值）。
    """
    return abs(angle_max - angle_min)

def compute_frequency(half_period_time: float) -> float:
    """
    根据半周期时间计算频率 (Hz)。
    """
    if half_period_time <= 0:
        return 0.0
    full_period = half_period_time * 2
    return 1.0 / full_period

def compute_angular_velocity(angle_diff_deg: float, half_period_time: float) -> float:
    """
    计算角速度 (rad/s)。
    公式：角度差(转为弧度) / 半周期时间。
    """
    if half_period_time <= 0:
        return 0.0
    return math.radians(angle_diff_deg) / half_period_time
