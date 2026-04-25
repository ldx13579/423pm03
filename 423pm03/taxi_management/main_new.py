import sys
import os
from typing import Dict, List, Optional
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from .models import (
    Driver, DriverStatus, Passenger, Order, OrderStatus,
    Review, Complaint, GPSPoint, GPSTrack,
    Carpool, CarpoolStatus, PassengerCarpoolInfo, PassengerCarpoolStatus,
    EmergencyAlert, EmergencyContact, EmergencyType, EmergencyStatus,
    Heatmap, HeatmapGrid, SurgeZone, SurgeLevel, PricingAdjustment, DemandMetrics
)
from .modules import (
    DispatchSystem, DispatchMode, PricingSystem,
    ReviewSystem, SettlementSystem, SettlementPeriod,
    CarpoolSystem, HeatmapSystem, EmergencySystem, DynamicPricingSystem
)
from .utils.helpers import (
    generate_id, format_currency, format_duration,
    print_header, print_menu, get_valid_integer,
    get_valid_float, confirm_action, generate_location
)


class TaxiManagementSystem:
    def __init__(self):
        self.dispatch_system = DispatchSystem(mode=DispatchMode.NEAREST)
        self.pricing_system = PricingSystem()
        self.review_system = ReviewSystem()
        self.settlement_system = SettlementSystem()
        
        self.carpool_system = CarpoolSystem()
        self.heatmap_system = HeatmapSystem()
        self.emergency_system = EmergencySystem()
        self.dynamic_pricing_system = DynamicPricingSystem()
        
        self.passengers: Dict[str, Passenger] = {}
        self.current_user: Optional[str] = None
        self.user_type: Optional[str] = None
        
        self._initialize_sample_data()
    
    def _initialize_sample_data(self):
        sample_drivers = [
            ("张师傅", "13800138001", "京A12345", "大众帕萨特"),
            ("李师傅", "13800138002", "京A23456", "丰田凯美瑞"),
            ("王师傅", "13800138003", "京A34567", "本田雅阁"),
            ("赵师傅", "13800138004", "京A45678", "奔驰E级"),
            ("刘师傅", "13800138005", "京A56789", "宝马5系"),
        ]
        
        base_lat = 39.9042
        base_lon = 116.4074
        
        for i, (name, phone, plate, model) in enumerate(sample_drivers):
            driver_id = f"DRV{i+1:04d}"
            lat, lon = generate_location(base_lat, base_lon, 3.0)
            driver = Driver(
                driver_id=driver_id,
                name=name,
                phone=phone,
                license_plate=plate,
                car_model=model,
                latitude=lat,
                longitude=lon
            )
            self.dispatch_system.register_driver(driver)
            
            if i == 0:
                self.emergency_system.add_emergency_contact(
                    driver_id=driver_id,
                    name="张太太",
                    phone="13900139001",
                    relation="配偶"
                )
        
        sample_passengers = [
            ("乘客小明", "13900139001"),
            ("乘客小红", "13900139002"),
            ("乘客小华", "13900139003"),
        ]
        
        for i, (name, phone) in enumerate(sample_passengers):
            passenger_id = f"PSG{i+1:04d}"
            lat, lon = generate_location(base_lat, base_lon, 5.0)
            passenger = Passenger(
                passenger_id=passenger_id,
                name=name,
                phone=phone,
                latitude=lat,
                longitude=lon
            )
            self.passengers[passenger_id] = passenger
        
        self._refresh_heatmap()
    
    def _refresh_heatmap(self):
        self.heatmap_system.refresh_from_drivers_and_orders(
            drivers=self.dispatch_system.drivers,
            orders=self.dispatch_system.orders
        )
    
    def run(self):
        while True:
            os.system('cls' if os.name == 'nt' else 'clear')
            print_header("出租车管理系统")
            print()
            
            if self.current_user is None:
                self._show_login_menu()
            else:
                if self.user_type == 'passenger':
                    self._show_passenger_menu()
                elif self.user_type == 'driver':
                    self._show_driver_menu()
                elif self.user_type == 'admin':
                    self._show_admin_menu()
    
    def _show_login_menu(self):
        print("请选择登录类型：")
        print()
        print_menu(["乘客登录", "司机登录", "管理员登录", "退出系统"])
        
        choice = get_valid_integer("请选择: ", 1, 4)
        
        if choice == 1:
            self._passenger_login()
        elif choice == 2:
            self._driver_login()
        elif choice == 3:
            self._admin_login()
        elif choice == 4:
            print("感谢使用，再见！")
            sys.exit(0)
    
    def _passenger_login(self):
        print("\n--- 乘客登录 ---")
        print("\n可用乘客账号：")
        for psg_id, psg in self.passengers.items():
            print(f"  ID: {psg_id}, 姓名: {psg.name}, 电话: {psg.phone}")
        
        print()
        passenger_id = input("请输入乘客ID登录: ").strip().upper()
        
        if passenger_id in self.passengers:
            self.current_user = passenger_id
            self.user_type = 'passenger'
            print(f"\n登录成功！欢迎 {self.passengers[passenger_id].name}")
            input("按回车继续...")
        else:
            print("乘客ID不存在！")
            input("按回车继续...")
    
    def _driver_login(self):
        print("\n--- 司机登录 ---")
        print("\n可用司机账号：")
        for drv in self.dispatch_system.drivers.values():
            status_text = {
                DriverStatus.OFFLINE: "离线",
                DriverStatus.IDLE: "空闲",
                DriverStatus.BUSY: "忙碌",
                DriverStatus.ON_TRIP: "行程中"
            }.get(drv.status, "未知")
            print(f"  ID: {drv.driver_id}, 姓名: {drv.name}, 车牌: {drv.license_plate}, 状态: {status_text}")
        
        print()
        driver_id = input("请输入司机ID登录: ").strip().upper()
        
        if driver_id in self.dispatch_system.drivers:
            self.current_user = driver_id
            self.user_type = 'driver'
            print(f"\n登录成功！欢迎 {self.dispatch_system.drivers[driver_id].name}")
            input("按回车继续...")
        else:
            print("司机ID不存在！")
            input("按回车继续...")
    
    def _admin_login(self):
        print("\n--- 管理员登录 ---")
        password = input("请输入管理员密码: ")
        
        if password == "admin123":
            self.current_user = "ADMIN"
            self.user_type = 'admin'
            print("\n登录成功！欢迎管理员")
            input("按回车继续...")
        else:
            print("密码错误！")
            input("按回车继续...")
    
    def _show_passenger_menu(self):
        passenger = self.passengers[self.current_user]
        
        existing_carpool = self.carpool_system.get_carpool_by_passenger(self.current_user)
        
        print(f"当前用户: {passenger.name} (乘客)")
        if existing_carpool:
            print(f"拼车状态: {existing_carpool.status.value} ({existing_carpool.get_passenger_count()}人拼车)")
        print()
        print("乘客功能菜单：")
        print()
        
        menu_items = [
            "叫车下单",
            "发起拼车请求",
            "查看我的拼车状态",
            "取消拼车请求",
            "查看我的订单",
            "对订单进行评价",
            "投诉订单",
            "查看我的账户信息",
            "切换派单模式",
            "退出登录"
        ]
        
        print_menu(menu_items)
        
        choice = get_valid_integer("请选择: ", 1, len(menu_items))
        
        if choice == 1:
            self._passenger_book_ride()
        elif choice == 2:
            self._passenger_request_carpool()
        elif choice == 3:
            self._passenger_view_carpool()
        elif choice == 4:
            self._passenger_cancel_carpool()
        elif choice == 5:
            self._passenger_view_orders()
        elif choice == 6:
            self._passenger_submit_review()
        elif choice == 7:
            self._passenger_submit_complaint()
        elif choice == 8:
            self._passenger_view_account()
        elif choice == 9:
            self._switch_dispatch_mode()
        elif choice == 10:
            self.current_user = None
            self.user_type = None
    
    def _passenger_request_carpool(self):
        print("\n--- 发起拼车请求 ---")
        
        passenger = self.passengers[self.current_user]
        
        existing_carpool = self.carpool_system.get_carpool_by_passenger(self.current_user)
        if existing_carpool:
            print(f"\n您已有拼车请求正在处理中: {existing_carpool.carpool_id}")
            print(f"当前状态: {existing_carpool.status.value}")
            input("按回车继续...")
            return
        
        print(f"\n您当前位置: 纬度 {passenger.latitude:.4f}, 经度 {passenger.longitude:.4f}")
        
        use_current = confirm_action("使用当前位置作为起点？")
        
        if use_current:
            pickup_lat = passenger.latitude
            pickup_lon = passenger.longitude
            pickup_addr = "当前位置"
        else:
            pickup_lat = get_valid_float("请输入起点纬度: ", -90.0, 90.0)
            pickup_lon = get_valid_float("请输入起点经度: ", -180.0, 180.0)
            pickup_addr = input("起点地址 (可选): ").strip()
        
        print("\n请输入目的地信息：")
        dropoff_lat = get_valid_float("终点纬度: ", -90.0, 90.0)
        dropoff_lon = get_valid_float("终点经度: ", -180.0, 180.0)
        dropoff_addr = input("终点地址 (可选): ").strip()
        
        seat_count = get_valid_integer("乘车人数: ", 1, 4)
        
        print(f"\n拼车规则说明：")
        print(f"  - 系统会自动匹配路线相近的乘客")
        print(f"  - 最多 {self.carpool_system.max_capacity} 人拼车")
        print(f"  - 每增加一名拼友，您可享受约 {self.carpool_system.discount_per_passenger*100:.0f}% 的折扣")
        print(f"  - 最大等待时间: {self.carpool_system.max_wait_minutes} 分钟")
        
        if not confirm_action("确认发起拼车请求？"):
            return
        
        passenger_info = self.carpool_system.request_carpool(
            passenger_id=self.current_user,
            pickup_lat=pickup_lat,
            pickup_lon=pickup_lon,
            pickup_addr=pickup_addr,
            dropoff_lat=dropoff_lat,
            dropoff_lon=dropoff_lon,
            dropoff_addr=dropoff_addr,
            seat_count=seat_count
        )
        
        carpool = self.carpool_system.get_carpool_by_passenger(self.current_user)
        
        if carpool:
            print(f"\n拼车请求已提交！")
            print(f"拼车ID: {carpool.carpool_id}")
            print(f"当前拼车人数: {carpool.get_passenger_count()}人")
            
            if carpool.status == CarpoolStatus.MATCHED:
                print(f"状态: 已匹配成功！")
                self._display_carpool_details(carpool)
            else:
                print(f"状态: 等待匹配中...")
                print(f"系统正在寻找路线相近的乘客...")
        else:
            print("\n拼车请求提交失败！")
        
        self.heatmap_system.record_order_request(pickup_lat, pickup_lon)
        input("\n按回车继续...")
    
    def _passenger_view_carpool(self):
        print("\n--- 我的拼车状态 ---")
        
        carpool = self.carpool_system.get_carpool_by_passenger(self.current_user)
        
        if not carpool:
            print("\n您当前没有拼车请求")
            input("按回车继续...")
            return
        
        self._display_carpool_details(carpool)
        input("\n按回车继续...")
    
    def _display_carpool_details(self, carpool: Carpool):
        print(f"\n{'='*50}")
        print(f"拼车ID: {carpool.carpool_id}")
        print(f"状态: {carpool.status.value}")
        print(f"乘客数量: {carpool.get_passenger_count()}/{carpool.max_capacity}")
        print(f"已使用座位: {carpool.get_used_seats()}/{carpool.max_capacity}")
        
        if carpool.driver_id:
            driver = self.dispatch_system.drivers.get(carpool.driver_id)
            if driver:
                print(f"司机: {driver.name} ({driver.license_plate})")
        
        print(f"\n乘客列表:")
        for i, p in enumerate(carpool.passengers, 1):
            passenger = self.passengers.get(p.passenger_id)
            name = passenger.name if passenger else p.passenger_id
            status_text = {
                PassengerCarpoolStatus.WAITING: "等待中",
                PassengerCarpoolStatus.MATCHED: "已匹配",
                PassengerCarpoolStatus.PICKED_UP: "已接驾",
                PassengerCarpoolStatus.DROPPED_OFF: "已送达",
                PassengerCarpoolStatus.CANCELLED: "已取消"
            }.get(p.status, "未知")
            
            print(f"  {i}. {name} - {status_text} ({p.seat_count}人)")
            
            if p.original_fare > 0:
                print(f"     原价: {format_currency(p.original_fare)}")
                print(f"     拼车价: {format_currency(p.shared_fare)}")
                print(f"     节省: {format_currency(p.original_fare - p.shared_fare)} ({p.discount_percent:.0f}%折扣)")
        
        if carpool.pickup_sequence:
            print(f"\n接驾顺序: {' -> '.join(carpool.pickup_sequence)}")
        if carpool.dropoff_sequence:
            print(f"送达顺序: {' -> '.join(carpool.dropoff_sequence)}")
        
        print(f"{'='*50}")
    
    def _passenger_cancel_carpool(self):
        print("\n--- 取消拼车请求 ---")
        
        carpool = self.carpool_system.get_carpool_by_passenger(self.current_user)
        
        if not carpool:
            print("\n您当前没有拼车请求")
            input("按回车继续...")
            return
        
        if carpool.status in [CarpoolStatus.IN_PROGRESS, CarpoolStatus.COMPLETED]:
            print("\n拼车已开始，无法取消")
            input("按回车继续...")
            return
        
        self._display_carpool_details(carpool)
        
        if not confirm_action("确定要取消拼车请求吗？"):
            return
        
        if self.carpool_system.cancel_carpool_request(self.current_user):
            print("\n拼车请求已取消")
        else:
            print("\n取消失败")
        
        input("按回车继续...")
    
    def _passenger_book_ride(self):
        print("\n--- 叫车下单 ---")
        
        passenger = self.passengers[self.current_user]
        
        print(f"\n您当前位置: 纬度 {passenger.latitude:.4f}, 经度 {passenger.longitude:.4f}")
        
        use_current = confirm_action("使用当前位置作为起点？")
        
        if use_current:
            pickup_lat = passenger.latitude
            pickup_lon = passenger.longitude
        else:
            pickup_lat = get_valid_float("请输入起点纬度: ", -90.0, 90.0)
            pickup_lon = get_valid_float("请输入起点经度: ", -180.0, 180.0)
        
        print("\n请输入目的地信息：")
        dropoff_lat = get_valid_float("终点纬度: ", -90.0, 90.0)
        dropoff_lon = get_valid_float("终点经度: ", -180.0, 180.0)
        
        pickup_addr = input("起点地址 (可选): ").strip()
        dropoff_addr = input("终点地址 (可选): ").strip()
        
        pending_orders = len([
            o for o in self.dispatch_system.orders.values()
            if o.status in [OrderStatus.PENDING, OrderStatus.IN_GRAB, OrderStatus.ASSIGNED]
        ])
        idle_drivers = len([
            d for d in self.dispatch_system.drivers.values()
            if d.status == DriverStatus.IDLE and not d.under_review
        ])
        
        fare_info = self.dynamic_pricing_system.calculate_fare_with_surge(
            distance_km=5.0,
            duration_minutes=15.0,
            pickup_lat=pickup_lat,
            pickup_lon=pickup_lon,
            pending_orders=pending_orders,
            available_drivers=idle_drivers
        )
        
        print(f"\n预估费用:")
        print(f"  基础价格: {format_currency(fare_info['original_fare']['total'])}")
        
        if fare_info['is_surge_pricing']:
            print(f"  高峰加价: {format_currency(fare_info['surge_breakdown']['amount'])}")
            print(f"  加价原因: {fare_info['surge_breakdown']['reason']}")
            print(f"  预估总价: {format_currency(fare_info['adjusted_fare']['total'])}")
        
        order_id = f"ORD{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        order = Order(
            order_id=order_id,
            passenger_id=self.current_user,
            pickup_latitude=pickup_lat,
            pickup_longitude=pickup_lon,
            dropoff_latitude=dropoff_lat,
            dropoff_longitude=dropoff_lon,
            pickup_address=pickup_addr,
            dropoff_address=dropoff_addr
        )
        
        print("\n正在为您匹配司机...")
        
        assigned_driver_id = self.dispatch_system.add_order(order)
        
        self.heatmap_system.record_order_request(pickup_lat, pickup_lon)
        self.heatmap_system.record_pending_order(pickup_lat, pickup_lon)
        self._refresh_heatmap()
        
        if assigned_driver_id and assigned_driver_id != "in_grab_pool":
            driver = self.dispatch_system.drivers[assigned_driver_id]
            print(f"\n已匹配司机: {driver.name}")
            print(f"车牌号码: {driver.license_plate}")
            print(f"车型: {driver.car_model}")
            print(f"当前评分: {driver.rating:.2f}星")
            print(f"订单号: {order_id}")
            print("\n请等待司机接单...")
        elif assigned_driver_id == "in_grab_pool":
            print(f"\n订单已加入抢单池 (抢单模式)")
            print(f"订单号: {order_id}")
            print(f"等待司机抢单中...")
        else:
            print("\n暂时没有空闲司机，订单已加入排队...")
        
        input("\n按回车继续...")
    
    def _passenger_view_orders(self):
        print("\n--- 我的订单 ---")
        
        my_orders = [
            o for o in self.dispatch_system.orders.values()
            if o.passenger_id == self.current_user
        ]
        
        if not my_orders:
            print("\n您还没有任何订单")
        else:
            my_orders.sort(key=lambda o: o.created_at, reverse=True)
            
            for order in my_orders:
                status_text = {
                    OrderStatus.PENDING: "待分配",
                    OrderStatus.IN_GRAB: "抢单中",
                    OrderStatus.ASSIGNED: "已分配",
                    OrderStatus.ACCEPTED: "已接单",
                    OrderStatus.PICKED_UP: "已接驾",
                    OrderStatus.IN_PROGRESS: "行程中",
                    OrderStatus.COMPLETED: "已完成",
                    OrderStatus.CANCELLED: "已取消",
                    OrderStatus.EXPIRED: "已过期"
                }.get(order.status, "未知")
                
                print(f"\n{'='*50}")
                print(f"订单号: {order.order_id}")
                print(f"状态: {status_text}")
                print(f"创建时间: {order.created_at.strftime('%Y-%m-%d %H:%M:%S')}")
                
                if order.driver_id:
                    driver = self.dispatch_system.drivers.get(order.driver_id)
                    if driver:
                        print(f"司机: {driver.name} ({driver.license_plate})")
                
                if order.status == OrderStatus.COMPLETED:
                    print(f"行程距离: {order.distance:.2f}公里")
                    print(f"行程时长: {order.duration:.2f}分钟")
                    print(f"总费用: {format_currency(order.total_fare)}")
                    print(f"已评价: {'是' if order.has_review else '否'}")
        
        input("\n按回车继续...")
    
    def _passenger_submit_review(self):
        print("\n--- 提交评价 ---")
        
        completed_orders = [
            o for o in self.dispatch_system.orders.values()
            if o.passenger_id == self.current_user 
            and o.status == OrderStatus.COMPLETED
            and not o.has_review
        ]
        
        if not completed_orders:
            print("\n没有待评价的订单")
            input("按回车继续...")
            return
        
        print("\n待评价的订单：")
        for i, order in enumerate(completed_orders, 1):
            driver = self.dispatch_system.drivers.get(order.driver_id)
            driver_name = driver.name if driver else "未知"
            print(f"  {i}. 订单 {order.order_id} - 司机: {driver_name}, 费用: {format_currency(order.total_fare)}")
        
        choice = get_valid_integer("请选择要评价的订单 (输入0返回): ", 0, len(completed_orders))
        
        if choice == 0:
            return
        
        order = completed_orders[choice - 1]
        driver = self.dispatch_system.drivers.get(order.driver_id)
        
        if not driver:
            print("无法获取司机信息")
            input("按回车继续...")
            return
        
        print(f"\n评价订单 {order.order_id}")
        print(f"司机: {driver.name}")
        
        rating = get_valid_integer("请给予星级评分 (1-5): ", 1, 5)
        comment = input("请输入评价内容 (可选): ").strip()
        
        review = self.review_system.create_review(
            order=order,
            passenger_id=self.current_user,
            driver=driver,
            rating=rating,
            comment=comment
        )
        
        if review:
            print(f"\n评价提交成功！")
            if review.is_negative():
                print("注意：您的差评已触发司机审核流程。")
        else:
            print("\n评价提交失败！")
        
        input("按回车继续...")
    
    def _passenger_submit_complaint(self):
        print("\n--- 提交投诉 ---")
        
        completed_orders = [
            o for o in self.dispatch_system.orders.values()
            if o.passenger_id == self.current_user 
            and o.status == OrderStatus.COMPLETED
        ]
        
        if not completed_orders:
            print("\n没有可投诉的订单")
            input("按回车继续...")
            return
        
        print("\n订单列表：")
        for i, order in enumerate(completed_orders, 1):
            driver = self.dispatch_system.drivers.get(order.driver_id)
            driver_name = driver.name if driver else "未知"
            print(f"  {i}. 订单 {order.order_id} - 司机: {driver_name}")
        
        choice = get_valid_integer("请选择要投诉的订单 (输入0返回): ", 0, len(completed_orders))
        
        if choice == 0:
            return
        
        order = completed_orders[choice - 1]
        
        print("\n请选择投诉原因：")
        print_menu([
            "服务态度差",
            "绕路",
            "不文明行为",
            "车内脏乱",
            "其他"
        ])
        
        reason_choice = get_valid_integer("请选择: ", 1, 5)
        reasons = ["服务态度差", "绕路", "不文明行为", "车内脏乱", "其他"]
        reason = reasons[reason_choice - 1]
        
        details = input("请详细描述投诉内容: ").strip()
        
        complaint = self.review_system.create_complaint(
            order=order,
            passenger_id=self.current_user,
            driver_id=order.driver_id,
            reason=reason,
            details=details
        )
        
        if complaint:
            print(f"\n投诉已提交！投诉编号: {complaint.complaint_id}")
            print("我们会尽快处理您的投诉。")
        else:
            print("\n投诉提交失败！")
        
        input("按回车继续...")
    
    def _passenger_view_account(self):
        print("\n--- 我的账户 ---")
        
        passenger = self.passengers[self.current_user]
        
        print(f"\n乘客ID: {passenger.passenger_id}")
        print(f"姓名: {passenger.name}")
        print(f"电话: {passenger.phone}")
        print(f"当前位置: 纬度 {passenger.latitude:.4f}, 经度 {passenger.longitude:.4f}")
        print(f"累计订单: {passenger.total_rides}单")
        print(f"累计消费: {format_currency(passenger.total_spent)}")
        
        carpool = self.carpool_system.get_carpool_by_passenger(self.current_user)
        if carpool:
            print(f"\n当前拼车: {carpool.carpool_id}")
            print(f"拼车状态: {carpool.status.value}")
        
        input("\n按回车继续...")
    
    def _switch_dispatch_mode(self):
        print("\n--- 切换派单模式 ---")
        print("\n当前派单模式:", end=" ")
        
        if self.dispatch_system.mode == DispatchMode.NEAREST:
            print("就近派单")
        elif self.dispatch_system.mode == DispatchMode.QUEUE:
            print("排队派单")
        elif self.dispatch_system.mode == DispatchMode.GRAB:
            print("抢单模式")
        
        print("\n请选择派单模式：")
        print_menu([
            "就近派单 (推荐)",
            "排队派单",
            "抢单模式"
        ])
        
        choice = get_valid_integer("请选择 (输入0返回): ", 0, 3)
        
        if choice == 0:
            return
        
        modes = [DispatchMode.NEAREST, DispatchMode.QUEUE, DispatchMode.GRAB]
        self.dispatch_system.mode = modes[choice - 1]
        
        mode_names = ["就近派单", "排队派单", "抢单模式"]
        print(f"\n已切换为: {mode_names[choice - 1]}")
        
        input("按回车继续...")
    
    def _show_driver_menu(self):
        driver = self.dispatch_system.drivers[self.current_user]
        
        active_alert = self.emergency_system.get_driver_active_alert(self.current_user)
        
        status_text = {
            DriverStatus.OFFLINE: "离线",
            DriverStatus.IDLE: "空闲",
            DriverStatus.BUSY: "忙碌",
            DriverStatus.ON_TRIP: "行程中"
        }.get(driver.status, "未知")
        
        print(f"当前用户: {driver.name} (司机) | 状态: {status_text}")
        
        if active_alert:
            print(f"⚠  紧急求助中! 状态: {active_alert.status.value}")
        
        print()
        print("司机功能菜单：")
        print()
        
        menu_options = []
        
        if driver.status == DriverStatus.OFFLINE:
            menu_options.append("上线")
        else:
            menu_options.append("下线")
        
        if active_alert:
            menu_options.append("查看紧急求助状态")
        else:
            menu_options.append("🚨 紧急求助")
        
        pending_orders = self.dispatch_system.get_pending_orders_for_driver(self.current_user)
        if pending_orders:
            menu_options.append(f"查看待接订单 ({len(pending_orders)}个)")
        
        if driver.status == DriverStatus.ON_TRIP:
            menu_options.append("完成当前行程")
        
        menu_options.extend([
            "查看热力图推荐",
            "查看我的订单历史",
            "查看我的统计信息",
            "管理紧急联系人",
            "更新当前位置",
            "退出登录"
        ])
        
        print_menu(menu_options)
        
        choice = get_valid_integer("请选择: ", 1, len(menu_options))
        
        selected_option = menu_options[choice - 1]
        
        if selected_option == "上线":
            self._driver_go_online()
        elif selected_option == "下线":
            self._driver_go_offline()
        elif selected_option == "🚨 紧急求助":
            self._driver_emergency_alert()
        elif selected_option == "查看紧急求助状态":
            self._driver_view_emergency_status()
        elif selected_option.startswith("查看待接订单"):
            self._driver_view_pending_orders()
        elif selected_option == "完成当前行程":
            self._driver_complete_trip()
        elif selected_option == "查看热力图推荐":
            self._driver_view_heatmap()
        elif selected_option == "查看我的订单历史":
            self._driver_view_order_history()
        elif selected_option == "查看我的统计信息":
            self._driver_view_statistics()
        elif selected_option == "管理紧急联系人":
            self._driver_manage_emergency_contacts()
        elif selected_option == "更新当前位置":
            self._driver_update_location()
        elif selected_option == "退出登录":
            self.current_user = None
            self.user_type = None
    
    def _driver_go_online(self):
        driver = self.dispatch_system.drivers[self.current_user]
        driver.go_online()
        self.dispatch_system.add_driver_to_queue(self.current_user)
        self.heatmap_system.update_driver_location(
            driver_id=self.current_user,
            lat=driver.latitude,
            lon=driver.longitude,
            is_idle=True
        )
        self._refresh_heatmap()
        print(f"\n{driver.name} 已上线！现在可以接单了。")
        input("按回车继续...")
    
    def _driver_go_offline(self):
        driver = self.dispatch_system.drivers[self.current_user]
        
        if driver.status == DriverStatus.ON_TRIP:
            print("\n您当前有正在进行的行程，请先完成行程再下线。")
            input("按回车继续...")
            return
        
        if driver.pending_orders:
            print(f"\n您还有 {len(driver.pending_orders)} 个待处理订单。")
            if not confirm_action("确定要下线吗？未处理的订单将被退回。"):
                return
        
        driver.go_offline()
        self.dispatch_system.remove_driver_from_queue(self.current_user)
        self.heatmap_system.update_driver_location(
            driver_id=self.current_user,
            lat=driver.latitude,
            lon=driver.longitude,
            is_idle=False
        )
        self._refresh_heatmap()
        print(f"\n{driver.name} 已下线。")
        input("按回车继续...")
    
    def _driver_emergency_alert(self):
        print("\n--- 紧急求助 ---")
        
        driver = self.dispatch_system.drivers[self.current_user]
        
        print("\n⚠  紧急求助将：")
        print("  1. 立即上报您的当前位置")
        print("  2. 通知平台监控中心")
        print("  3. 通知您的紧急联系人（如已设置）")
        print()
        
        if not confirm_action("确认触发紧急求助？"):
            return
        
        print("\n请选择紧急类型：")
        print_menu([
            "交通事故",
            "医疗紧急情况",
            "骚扰事件",
            "安全威胁",
            "其他紧急情况"
        ])
        
        type_choice = get_valid_integer("请选择: ", 1, 5)
        emergency_types = [
            EmergencyType.ACCIDENT,
            EmergencyType.MEDICAL,
            EmergencyType.HARASSMENT,
            EmergencyType.SECURITY,
            EmergencyType.OTHER
        ]
        
        description = input("请描述情况（可选）: ").strip()
        
        current_order = None
        for order in self.dispatch_system.orders.values():
            if (order.driver_id == self.current_user and 
                order.status in [OrderStatus.ACCEPTED, OrderStatus.IN_PROGRESS]):
                current_order = order
                break
        
        alert = self.emergency_system.trigger_emergency(
            driver_id=self.current_user,
            latitude=driver.latitude,
            longitude=driver.longitude,
            emergency_type=emergency_types[type_choice - 1],
            order_id=current_order.order_id if current_order else None,
            passenger_id=current_order.passenger_id if current_order else None,
            description=description
        )
        
        print(f"\n{'='*50}")
        print(f"⚠  紧急求助已触发！")
        print(f"求助编号: {alert.alert_id}")
        print(f"当前位置: 纬度 {alert.latitude:.4f}, 经度 {alert.longitude:.4f}")
        print(f"平台已收到通知: {'是' if alert.notified_platform else '否'}")
        print(f"已通知联系人: {len(alert.notified_contacts)}人")
        print(f"{'='*50}")
        print("\n请保持电话畅通，平台会尽快联系您。")
        
        input("\n按回车继续...")
    
    def _driver_view_emergency_status(self):
        print("\n--- 紧急求助状态 ---")
        
        alert = self.emergency_system.get_driver_active_alert(self.current_user)
        
        if not alert:
            print("\n当前没有活跃的紧急求助")
            input("按回车继续...")
            return
        
        type_display = self.emergency_system.get_emergency_type_display(alert.emergency_type)
        
        print(f"\n{'='*50}")
        print(f"求助编号: {alert.alert_id}")
        print(f"求助类型: {type_display}")
        print(f"状态: {alert.status.value}")
        print(f"创建时间: {alert.created_at.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"当前位置: 纬度 {alert.latitude:.4f}, 经度 {alert.longitude:.4f}")
        
        if alert.description:
            print(f"描述: {alert.description}")
        
        if alert.order_id:
            print(f"关联订单: {alert.order_id}")
        
        print(f"平台已响应: {'是' if alert.first_response_at else '否'}")
        
        if alert.status in [EmergencyStatus.ACTIVE, EmergencyStatus.RESPONDING]:
            print("\n操作选项：")
            print_menu([
                "更新位置",
                "标记为误报",
                "返回"
            ])
            
            choice = get_valid_integer("请选择: ", 1, 3)
            
            if choice == 1:
                new_lat = get_valid_float("当前纬度: ", -90.0, 90.0)
                new_lon = get_valid_float("当前经度: ", -180.0, 180.0)
                
                if self.emergency_system.update_alert_location(alert.alert_id, new_lat, new_lon):
                    print("\n位置已更新")
                else:
                    print("\n更新失败")
            
            elif choice == 2:
                if confirm_action("确认标记为误报？"):
                    notes = input("请输入说明: ").strip()
                    self.emergency_system.mark_false_alarm(alert.alert_id, notes)
                    print("\n已标记为误报")
        
        input("\n按回车继续...")
    
    def _driver_manage_emergency_contacts(self):
        print("\n--- 管理紧急联系人 ---")
        
        contacts = self.emergency_system.get_driver_contacts(self.current_user)
        
        if contacts:
            print(f"\n已设置 {len(contacts)} 个紧急联系人：")
            for i, contact in enumerate(contacts, 1):
                notify = "是" if contact.notify_on_emergency else "否"
                print(f"  {i}. {contact.name} ({contact.relation}) - {contact.phone}")
                print(f"     紧急时通知: {notify}")
        else:
            print("\n尚未设置紧急联系人")
        
        print("\n操作选项：")
        print_menu([
            "添加紧急联系人",
            "删除紧急联系人",
            "返回"
        ])
        
        choice = get_valid_integer("请选择: ", 1, 3)
        
        if choice == 1:
            name = input("姓名: ").strip()
            phone = input("电话: ").strip()
            relation = input("关系: ").strip()
            notify = confirm_action("紧急情况时通知此联系人？")
            
            contact = self.emergency_system.add_emergency_contact(
                driver_id=self.current_user,
                name=name,
                phone=phone,
                relation=relation,
                notify_on_emergency=notify
            )
            
            print(f"\n已添加紧急联系人: {contact.name}")
        
        elif choice == 2 and contacts:
            print("\n请选择要删除的联系人：")
            for i, contact in enumerate(contacts, 1):
                print(f"  {i}. {contact.name}")
            
            delete_choice = get_valid_integer("请选择 (输入0返回): ", 0, len(contacts))
            
            if delete_choice > 0:
                contact_to_delete = contacts[delete_choice - 1]
                if self.emergency_system.remove_emergency_contact(
                    self.current_user, contact_to_delete.contact_id
                ):
                    print(f"\n已删除联系人: {contact_to_delete.name}")
        
        input("按回车继续...")
    
    def _driver_view_heatmap(self):
        print("\n--- 热力图推荐 ---")
        
        driver = self.dispatch_system.drivers[self.current_user]
        
        self._refresh_heatmap()
        
        hot_areas = self.heatmap_system.get_hot_areas(min_score=1.0)
        
        recommendation = self.heatmap_system.get_driver_recommendation(
            driver_lat=driver.latitude,
            driver_lon=driver.longitude
        )
        
        print(f"\n您当前位置: 纬度 {driver.latitude:.4f}, 经度 {driver.longitude:.4f}")
        
        if recommendation:
            print(f"\n{'='*50}")
            print(f"🔥 推荐待客区域")
            print(f"{'='*50}")
            
            rec = recommendation['recommended_grid']
            print(f"中心位置: 纬度 {rec['center']['lat']:.4f}, 经度 {rec['center']['lon']:.4f}")
            print(f"距离您: {recommendation['distance_km']:.2f}公里")
            print(f"区域订单数: {rec['metrics']['order_count']}单")
            print(f"区域司机数: {rec['metrics']['driver_count']}人")
            print(f"供需比: {rec['metrics']['density_score']:.2f}")
            
            intensity = rec['metrics']['intensity_level']
            intensity_display = {
                'low': '低峰 (绿色)',
                'medium': '正常 (黄色)',
                'high': '高峰 (橙色)',
                'very_high': '特高峰 (红色)'
            }.get(intensity, '未知')
            print(f"热度等级: {intensity_display}")
            
            if recommendation.get('alternatives'):
                print(f"\n其他备选区域:")
                for i, alt in enumerate(recommendation['alternatives'], 1):
                    print(f"  {i}. 供需比 {alt['metrics']['density_score']:.2f}, 订单 {alt['metrics']['order_count']}单")
        
        if hot_areas:
            print(f"\n{'='*50}")
            print(f"🔥 当前热门区域 ({len(hot_areas)}个)")
            print(f"{'='*50}")
            
            for i, area in enumerate(hot_areas[:5], 1):
                intensity = area['metrics']['intensity_level']
                print(f"\n区域 {i}:")
                print(f"  中心: 纬度 {area['center']['lat']:.4f}, 经度 {area['center']['lon']:.4f}")
                print(f"  订单数: {area['metrics']['order_count']}, 司机数: {area['metrics']['driver_count']}")
                print(f"  供需比: {area['metrics']['density_score']:.2f}")
        else:
            print("\n当前没有明显的热门区域")
        
        stats = self.heatmap_system.get_stats()
        print(f"\n{'='*50}")
        print(f"热力图统计:")
        print(f"  覆盖网格数: {stats['total_grids']}")
        print(f"  热门区域数: {stats['hot_areas_count']}")
        print(f"{'='*50}")
        
        input("\n按回车继续...")
    
    def _driver_view_pending_orders(self):
        print("\n--- 待接订单 ---")
        
        pending_orders = self.dispatch_system.get_pending_orders_for_driver(self.current_user)
        
        if not pending_orders:
            print("\n暂时没有待接订单")
            input("按回车继续...")
            return
        
        driver = self.dispatch_system.drivers[self.current_user]
        
        for i, order in enumerate(pending_orders, 1):
            pickup_dist = self.pricing_system._calculate_segment_distance(
                driver.latitude, driver.longitude,
                order.pickup_latitude, order.pickup_longitude,
                1
            ) * 1
            
            dropoff_dist = self.pricing_system._calculate_segment_distance(
                order.pickup_latitude, order.pickup_longitude,
                order.dropoff_latitude, order.dropoff_longitude,
                1
            ) * 1
            
            status_display = {
                OrderStatus.PENDING: "待分配",
                OrderStatus.IN_GRAB: "抢单中",
                OrderStatus.ASSIGNED: "已分配"
            }.get(order.status, "未知")
            
            print(f"\n{'='*50}")
            print(f"订单 {i}: {order.order_id}")
            print(f"状态: {status_display}")
            print(f"接驾距离: {pickup_dist:.2f}公里")
            print(f"预计行程: {dropoff_dist:.2f}公里")
            
            if order.pickup_address:
                print(f"起点: {order.pickup_address}")
            if order.dropoff_address:
                print(f"终点: {order.dropoff_address}")
        
        print("\n操作选项：")
        print_menu(["接单", "拒单", "返回"])
        
        action = get_valid_integer("请选择: ", 1, 3)
        
        if action == 1:
            order_idx = get_valid_integer("请选择要接的订单编号: ", 1, len(pending_orders)) - 1
            order = pending_orders[order_idx]
            
            if self.dispatch_system.mode == DispatchMode.GRAB:
                success = self.dispatch_system.driver_grab_order(self.current_user, order.order_id)
            else:
                success = self.dispatch_system.driver_accept_order(self.current_user, order.order_id)
            
            if success:
                print(f"\n接单成功！订单号: {order.order_id}")
                print("请前往接驾地点。")
            else:
                print("\n接单失败！订单可能已被其他司机接走。")
            
            input("按回车继续...")
        
        elif action == 2:
            order_idx = get_valid_integer("请选择要拒的订单编号: ", 1, len(pending_orders)) - 1
            order = pending_orders[order_idx]
            
            self.dispatch_system.driver_reject_order(self.current_user, order.order_id)
            print(f"\n已拒接订单 {order.order_id}")
            input("按回车继续...")
    
    def _driver_complete_trip(self):
        print("\n--- 完成行程 ---")
        
        driver = self.dispatch_system.drivers[self.current_user]
        
        current_order = None
        for order in self.dispatch_system.orders.values():
            if (order.driver_id == self.current_user 
                and order.status in [OrderStatus.ACCEPTED, OrderStatus.IN_PROGRESS]):
                current_order = order
                break
        
        if not current_order:
            print("\n没有正在进行的订单")
            input("按回车继续...")
            return
        
        print(f"\n当前订单: {current_order.order_id}")
        
        print("\n请输入行程信息：")
        distance = get_valid_float("实际行驶距离 (公里): ", 0.0)
        duration = get_valid_float("实际行驶时间 (分钟): ", 0.0)
        
        print("\n附加费选项：")
        print_menu([
            "无附加费",
            "夜间附加费",
            "高速费",
            "停车费",
            "其他附加费"
        ])
        
        surcharge_choice = get_valid_integer("请选择: ", 1, 5)
        
        additional_surcharges = 0.0
        if surcharge_choice == 2:
            additional_surcharges = get_valid_float("请输入夜间附加费金额: ", 0.0)
        elif surcharge_choice == 3:
            additional_surcharges = get_valid_float("请输入高速费金额: ", 0.0)
        elif surcharge_choice == 4:
            additional_surcharges = get_valid_float("请输入停车费金额: ", 0.0)
        elif surcharge_choice == 5:
            additional_surcharges = get_valid_float("请输入其他附加费金额: ", 0.0)
        
        pending_orders = len([
            o for o in self.dispatch_system.orders.values()
            if o.status in [OrderStatus.PENDING, OrderStatus.IN_GRAB, OrderStatus.ASSIGNED]
        ])
        idle_drivers = len([
            d for d in self.dispatch_system.drivers.values()
            if d.status == DriverStatus.IDLE and not d.under_review
        ])
        
        fare_info = self.dynamic_pricing_system.calculate_fare_with_surge(
            distance_km=distance,
            duration_minutes=duration,
            pickup_lat=current_order.pickup_latitude,
            pickup_lon=current_order.pickup_longitude,
            pending_orders=pending_orders,
            available_drivers=idle_drivers,
            additional_surcharges=additional_surcharges
        )
        
        track = self.pricing_system.create_track(
            order_id=current_order.order_id,
            driver_id=self.current_user
        )
        
        points = self.pricing_system.simulate_track(
            start_lat=current_order.pickup_latitude,
            start_lon=current_order.pickup_longitude,
            end_lat=current_order.dropoff_latitude,
            end_lon=current_order.dropoff_longitude,
            num_points=int(distance * 2) + 1,
            avg_speed=40.0
        )
        
        for point in points:
            self.pricing_system.add_gps_point(
                track_id=track.track_id,
                latitude=point.latitude,
                longitude=point.longitude,
                speed=point.speed
            )
        
        current_order.status = OrderStatus.COMPLETED
        current_order.dropped_off_at = datetime.now()
        current_order.distance = distance
        current_order.duration = duration
        current_order.base_fare = fare_info['adjusted_fare']['base']
        current_order.distance_fare = fare_info['adjusted_fare']['distance']
        current_order.time_fare = fare_info['adjusted_fare']['time']
        current_order.surcharges = fare_info['adjusted_fare']['surcharges']
        current_order.total_fare = fare_info['adjusted_fare']['total']
        current_order.platform_fee = fare_info['adjusted_fare']['total'] * self.pricing_system.platform_fee_percent
        current_order.driver_earnings = current_order.total_fare - current_order.platform_fee
        
        driver.complete_trip(current_order.total_fare)
        
        if current_order.passenger_id in self.passengers:
            self.passengers[current_order.passenger_id].add_ride(current_order.total_fare)
        
        self.heatmap_system.remove_pending_order(
            current_order.pickup_latitude,
            current_order.pickup_longitude
        )
        self._refresh_heatmap()
        
        print(f"\n{'='*50}")
        print("行程已完成！")
        print(f"订单号: {current_order.order_id}")
        print(f"行驶距离: {current_order.distance:.2f}公里")
        print(f"行驶时间: {current_order.duration:.2f}分钟")
        print(f"\n费用明细:")
        print(f"  起步价: {format_currency(current_order.base_fare)}")
        print(f"  里程费: {format_currency(current_order.distance_fare)}")
        print(f"  时长费: {format_currency(current_order.time_fare)}")
        
        if fare_info['is_surge_pricing']:
            print(f"\n  🔥 高峰加价: {format_currency(fare_info['surge_breakdown']['amount'])}")
            print(f"     原因: {fare_info['surge_breakdown']['reason']}")
        
        if current_order.surcharges > 0:
            print(f"  附加费: {format_currency(current_order.surcharges)}")
        
        print(f"{'='*50}")
        print(f"乘客应付: {format_currency(current_order.total_fare)}")
        print(f"平台抽成: {format_currency(current_order.platform_fee)}")
        print(f"您的收入: {format_currency(current_order.driver_earnings)}")
        print(f"{'='*50}")
        
        input("\n按回车继续...")
    
    def _driver_view_order_history(self):
        print("\n--- 订单历史 ---")
        
        my_orders = [
            o for o in self.dispatch_system.orders.values()
            if o.driver_id == self.current_user
        ]
        
        if not my_orders:
            print("\n您还没有任何订单")
        else:
            my_orders.sort(key=lambda o: o.created_at, reverse=True)
            
            for order in my_orders:
                status_text = {
                    OrderStatus.PENDING: "待分配",
                    OrderStatus.IN_GRAB: "抢单中",
                    OrderStatus.ASSIGNED: "已分配",
                    OrderStatus.ACCEPTED: "已接单",
                    OrderStatus.PICKED_UP: "已接驾",
                    OrderStatus.IN_PROGRESS: "行程中",
                    OrderStatus.COMPLETED: "已完成",
                    OrderStatus.CANCELLED: "已取消",
                    OrderStatus.EXPIRED: "已过期"
                }.get(order.status, "未知")
                
                print(f"\n{'='*50}")
                print(f"订单号: {order.order_id}")
                print(f"状态: {status_text}")
                print(f"创建时间: {order.created_at.strftime('%Y-%m-%d %H:%M:%S')}")
                
                if order.status == OrderStatus.COMPLETED:
                    print(f"行程距离: {order.distance:.2f}公里")
                    print(f"行程时长: {order.duration:.2f}分钟")
                    print(f"总费用: {format_currency(order.total_fare)}")
                    print(f"您的收入: {format_currency(order.driver_earnings)}")
        
        input("\n按回车继续...")
    
    def _driver_view_statistics(self):
        print("\n--- 我的统计 ---")
        
        driver = self.dispatch_system.drivers[self.current_user]
        
        my_orders = [
            o for o in self.dispatch_system.orders.values()
            if o.driver_id == self.current_user and o.status == OrderStatus.COMPLETED
        ]
        
        total_revenue = sum(o.total_fare for o in my_orders)
        total_earnings = sum(o.driver_earnings for o in my_orders)
        total_distance = sum(o.distance for o in my_orders)
        
        avg_rating = self.review_system.get_driver_average_rating(self.current_user)
        rating_dist = self.review_system.get_driver_rating_distribution(self.current_user)
        
        online_time = driver.get_total_online_time()
        
        emergency_contacts = self.emergency_system.get_driver_contacts(self.current_user)
        
        print(f"\n司机信息:")
        print(f"  姓名: {driver.name}")
        print(f"  车牌: {driver.license_plate}")
        print(f"  车型: {driver.car_model}")
        print(f"  当前状态: {'在线' if driver.status != DriverStatus.OFFLINE else '离线'}")
        
        print(f"\n运营统计:")
        print(f"  累计订单: {driver.total_rides}单")
        print(f"  今日订单: {driver.daily_orders}单")
        print(f"  累计里程: {total_distance:.2f}公里")
        print(f"  累计营收: {format_currency(total_revenue)}")
        print(f"  今日营收: {format_currency(driver.daily_revenue)}")
        print(f"  累计收入: {format_currency(total_earnings)}")
        print(f"  在线时长: {format_duration(online_time.total_seconds())}")
        
        print(f"\n评分统计:")
        print(f"  平均评分: {avg_rating:.2f}星")
        print(f"  评分分布:")
        for stars in range(5, 0, -1):
            count = rating_dist[stars]
            if count > 0:
                print(f"    {stars}星: {count}次")
        
        print(f"\n紧急联系人: {len(emergency_contacts)}人")
        
        complaints = self.review_system.get_complaints_by_driver(self.current_user)
        if complaints:
            print(f"\n⚠  投诉记录: {len(complaints)}条")
        
        if driver.under_review:
            print(f"\n⚠  您当前处于审核状态")
            print(f"   原因: {driver.review_reason}")
        
        input("\n按回车继续...")
    
    def _driver_update_location(self):
        print("\n--- 更新位置 ---")
        
        driver = self.dispatch_system.drivers[self.current_user]
        
        print(f"当前位置: 纬度 {driver.latitude:.4f}, 经度 {driver.longitude:.4f}")
        
        use_random = confirm_action("随机生成新位置？")
        
        if use_random:
            new_lat, new_lon = generate_location(driver.latitude, driver.longitude, 1.0)
        else:
            new_lat = get_valid_float("请输入新纬度: ", -90.0, 90.0)
            new_lon = get_valid_float("请输入新经度: ", -180.0, 180.0)
        
        self.dispatch_system.update_driver_location(self.current_user, new_lat, new_lon)
        
        is_idle = driver.status == DriverStatus.IDLE and not driver.under_review
        self.heatmap_system.update_driver_location(
            driver_id=self.current_user,
            lat=new_lat,
            lon=new_lon,
            is_idle=is_idle
        )
        self._refresh_heatmap()
        
        print(f"\n位置已更新: 纬度 {new_lat:.4f}, 经度 {new_lon:.4f}")
        input("按回车继续...")
    
    def _show_admin_menu(self):
        print("当前用户: 管理员")
        print()
        print("管理员功能菜单：")
        print()
        print_menu([
            "查看所有司机",
            "查看所有订单",
            "查看所有评价",
            "处理投诉",
            "查看紧急求助",
            "查看拼车统计",
            "查看动态调价",
            "生成结算单",
            "查看结算单",
            "查看定价配置",
            "修改定价配置",
            "退出登录"
        ])
        
        choice = get_valid_integer("请选择: ", 1, 12)
        
        if choice == 1:
            self._admin_view_all_drivers()
        elif choice == 2:
            self._admin_view_all_orders()
        elif choice == 3:
            self._admin_view_all_reviews()
        elif choice == 4:
            self._admin_handle_complaints()
        elif choice == 5:
            self._admin_view_emergencies()
        elif choice == 6:
            self._admin_view_carpool_stats()
        elif choice == 7:
            self._admin_view_dynamic_pricing()
        elif choice == 8:
            self._admin_generate_settlement()
        elif choice == 9:
            self._admin_view_settlements()
        elif choice == 10:
            self._admin_view_pricing_config()
        elif choice == 11:
            self._admin_update_pricing_config()
        elif choice == 12:
            self.current_user = None
            self.user_type = None
    
    def _admin_view_emergencies(self):
        print("\n--- 紧急求助管理 ---")
        
        active_alerts = self.emergency_system.get_active_alerts()
        recent_alerts = self.emergency_system.get_recent_alerts(hours=24)
        
        stats = self.emergency_system.get_stats()
        
        print(f"\n{'='*50}")
        print(f"紧急求助统计:")
        print(f"  活跃求助: {stats['active_alerts']}起")
        print(f"  今日累计: {stats['total_alerts']}起")
        print(f"  已设置紧急联系人的司机: {stats['drivers_with_emergency_contacts']}人")
        print(f"{'='*50}")
        
        if active_alerts:
            print(f"\n⚠  活跃紧急求助 ({len(active_alerts)}起):")
            for alert in active_alerts:
                type_display = self.emergency_system.get_emergency_type_display(alert.emergency_type)
                print(f"\n  求助ID: {alert.alert_id}")
                print(f"  司机ID: {alert.driver_id}")
                print(f"  类型: {type_display}")
                print(f"  状态: {alert.status.value}")
                print(f"  位置: 纬度 {alert.latitude:.4f}, 经度 {alert.longitude:.4f}")
                print(f"  时间: {alert.created_at.strftime('%Y-%m-%d %H:%M:%S')}")
                
                print(f"\n  操作选项:")
                print_menu(["开始响应", "标记为误报", "跳过"])
                
                action = get_valid_integer("请选择: ", 1, 3)
                
                if action == 1:
                    if self.emergency_system.start_response(alert.alert_id):
                        print("\n已开始响应")
                elif action == 2:
                    notes = input("请输入说明: ").strip()
                    if self.emergency_system.mark_false_alarm(alert.alert_id, notes):
                        print("\n已标记为误报")
        
        if recent_alerts and not active_alerts:
            print(f"\n最近24小时的求助记录 ({len(recent_alerts)}起):")
            for alert in recent_alerts[:10]:
                type_display = self.emergency_system.get_emergency_type_display(alert.emergency_type)
                print(f"\n  {alert.alert_id}: {type_display} - {alert.status.value}")
                print(f"     司机: {alert.driver_id}, 时间: {alert.created_at.strftime('%H:%M:%S')}")
        
        input("\n按回车继续...")
    
    def _admin_view_carpool_stats(self):
        print("\n--- 拼车统计 ---")
        
        stats = self.carpool_system.get_stats()
        active_carpools = self.carpool_system.get_active_carpools()
        
        print(f"\n{'='*50}")
        print(f"拼车系统统计:")
        print(f"{'='*50}")
        print(f"  等待拼车的乘客: {stats['waiting_passengers']}人")
        print(f"  活跃拼车: {stats['active_carpools']}个")
        print(f"  已完成拼车: {stats['completed_carpools']}个")
        print(f"  累计拼车: {stats['total_carpools']}个")
        print(f"  累计节省费用: {format_currency(stats['total_shared_savings'])}")
        print(f"\n配置参数:")
        print(f"  最大拼车人数: {stats['config']['max_capacity']}人")
        print(f"  最大匹配距离: {stats['config']['max_match_distance_km']}公里")
        print(f"  最大绕路距离: {stats['config']['max_detour_km']}公里")
        print(f"  最大等待时间: {stats['config']['max_wait_minutes']}分钟")
        print(f"  每增加1人折扣: {stats['config']['discount_per_passenger']*100:.0f}%")
        print(f"{'='*50}")
        
        if active_carpools:
            print(f"\n当前活跃拼车 ({len(active_carpools)}个):")
            for carpool in active_carpools:
                print(f"\n  拼车ID: {carpool.carpool_id}")
                print(f"  状态: {carpool.status.value}")
                print(f"  乘客数: {carpool.get_passenger_count()}/{carpool.max_capacity}")
                if carpool.driver_id:
                    print(f"  司机ID: {carpool.driver_id}")
        
        input("\n按回车继续...")
    
    def _admin_view_dynamic_pricing(self):
        print("\n--- 动态调价 ---")
        
        stats = self.dynamic_pricing_system.get_stats()
        active_zones = self.dynamic_pricing_system.get_active_surge_zones()
        
        print(f"\n{'='*50}")
        print(f"动态调价系统统计:")
        print(f"{'='*50}")
        print(f"\n基础定价:")
        print(f"  起步价: {format_currency(stats['base_pricing']['base_rate'])}")
        print(f"  里程费: {format_currency(stats['base_pricing']['per_km_rate'])}/公里")
        print(f"  时长费: {format_currency(stats['base_pricing']['per_min_rate'])}/分钟")
        
        print(f"\n活跃高峰区域: {stats['active_surge_zones']}个")
        print(f"跟踪的区域: {stats['regions_tracked']}个")
        print(f"加价范围: {stats['multiplier_range']['min']}x - {stats['multiplier_range']['max']}x")
        
        if active_zones:
            print(f"\n🔥 当前高峰区域 ({len(active_zones)}个):")
            for zone in active_zones:
                print(f"\n  区域ID: {zone.zone_id}")
                print(f"  中心位置: 纬度 {zone.center_latitude:.4f}, 经度 {zone.center_longitude:.4f}")
                print(f"  覆盖半径: {zone.radius_km}公里")
                print(f"  加价倍数: {zone.surge_multiplier}x")
                print(f"  原因: {zone.reason}")
                if zone.effective_until:
                    print(f"  有效期至: {zone.effective_until.strftime('%Y-%m-%d %H:%M:%S')}")
        
        print(f"\n{'='*50}")
        print(f"操作选项:")
        print_menu([
            "创建高峰区域",
            "返回"
        ])
        
        choice = get_valid_integer("请选择: ", 1, 2)
        
        if choice == 1:
            print("\n创建高峰区域:")
            center_lat = get_valid_float("中心纬度: ", -90.0, 90.0)
            center_lon = get_valid_float("中心经度: ", -180.0, 180.0)
            radius = get_valid_float("覆盖半径 (公里): ", 0.1, 10.0)
            
            print("\n选择加价倍数:")
            print_menu([
                "1.3x (中高峰)",
                "1.6x (高峰)",
                "2.0x (特高峰)",
                "2.5x (极高峰)"
            ])
            
            mult_choice = get_valid_integer("请选择: ", 1, 4)
            multipliers = [1.3, 1.6, 2.0, 2.5]
            
            reason = input("加价原因: ").strip()
            duration = get_valid_integer("持续时间 (分钟): ", 15, 240)
            
            zone = self.dynamic_pricing_system.create_surge_zone(
                center_lat=center_lat,
                center_lon=center_lon,
                radius_km=radius,
                surge_multiplier=multipliers[mult_choice - 1],
                reason=reason or "动态调价",
                duration_minutes=duration
            )
            
            print(f"\n已创建高峰区域: {zone.zone_id}")
        
        input("\n按回车继续...")
    
    def _admin_view_all_drivers(self):
        print("\n--- 所有司机 ---")
        
        drivers = self.dispatch_system.get_all_drivers()
        
        if not drivers:
            print("\n没有注册的司机")
        else:
            print(f"\n共 {len(drivers)} 名司机")
            for