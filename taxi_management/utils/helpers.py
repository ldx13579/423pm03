import uuid
import math
from datetime import timedelta
from typing import Optional


def generate_id(prefix: str = "", length: int = 8) -> str:
    unique_id = str(uuid.uuid4())[:length]
    if prefix:
        return f"{prefix}_{unique_id}"
    return unique_id


def format_currency(amount: float) -> str:
    return f"¥{amount:.2f}"


def format_duration(seconds: float) -> str:
    minutes, seconds = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    
    parts = []
    if hours > 0:
        parts.append(f"{hours}小时")
    if minutes > 0:
        parts.append(f"{minutes}分钟")
    if seconds > 0 and not parts:
        parts.append(f"{seconds}秒")
    
    return "".join(parts) if parts else "0秒"


def format_timedelta(td: timedelta) -> str:
    seconds = td.total_seconds()
    return format_duration(seconds)


def calculate_distance(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float
) -> float:
    R = 6371.0
    
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    lon1_rad = math.radians(lon1)
    lon2_rad = math.radians(lon2)
    
    dlon = lon2_rad - lon1_rad
    dlat = lat2_rad - lat1_rad
    
    a = math.sin(dlat / 2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon / 2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    
    distance = R * c
    return distance


def generate_location(base_lat: float, base_lon: float, radius_km: float = 5.0) -> tuple:
    import random
    
    radius_deg = radius_km / 111.0
    
    u = random.random()
    v = random.random()
    w = radius_deg * math.sqrt(u)
    t = 2 * math.pi * v
    x = w * math.cos(t)
    y = w * math.sin(t)
    
    new_lat = base_lat + x
    new_lon = base_lon + y / math.cos(math.radians(base_lat))
    
    return new_lat, new_lon


def print_header(title: str, width: int = 60) -> None:
    print("=" * width)
    print(f" {title} ".center(width, "="))
    print("=" * width)


def print_menu(options: list) -> None:
    for i, option in enumerate(options, 1):
        print(f"  {i}. {option}")
    print()


def get_valid_integer(prompt: str, min_val: int, max_val: Optional[int] = None) -> int:
    while True:
        try:
            value = int(input(prompt))
            if value < min_val:
                print(f"请输入大于等于 {min_val} 的数字")
                continue
            if max_val is not None and value > max_val:
                print(f"请输入小于等于 {max_val} 的数字")
                continue
            return value
        except ValueError:
            print("请输入有效的数字")


def get_valid_float(prompt: str, min_val: float = 0.0) -> float:
    while True:
        try:
            value = float(input(prompt))
            if value < min_val:
                print(f"请输入大于等于 {min_val} 的数字")
                continue
            return value
        except ValueError:
            print("请输入有效的数字")


def confirm_action(prompt: str) -> bool:
    while True:
        response = input(f"{prompt} (y/n): ").strip().lower()
        if response in ['y', 'yes', '是']:
            return True
        elif response in ['n', 'no', '否']:
            return False
        print("请输入 y 或 n")
