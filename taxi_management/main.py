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
        
        if assigned_driver_id:
            driver = self.dispatch_system.drivers[assigned_driver_id]
            print(f"\n已匹配司机: {driver.name}")
            print(f"车牌号码: {driver.license_plate}")
            print(f"车型: {driver.car_model}")
            print(f"当前评分: {driver.rating:.2f}星")
            print(f"订单号: {order_id}")
            print("\n请等待司机接单...")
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
        
        status_text = {
            DriverStatus.OFFLINE: "离线",
            DriverStatus.IDLE: "空闲",
            DriverStatus.BUSY: "忙碌",
            DriverStatus.ON_TRIP: "行程中"
        }.get(driver.status, "未知")
        
        active_emergency = self.emergency_system.get_active_alert_for_driver(self.current_user)
        
        print(f"当前用户: {driver.name} (司机) | 状态: {status_text}")
        if active_emergency:
            print(f"🚨 紧急求助中: {active_emergency.emergency_type.value}")
        print()
        print("司机功能菜单：")
        print()
        
        menu_options = []
        
        if driver.status == DriverStatus.OFFLINE:
            menu_options.append("上线")
        else:
            menu_options.append("下线")
        
        if active_emergency:
            menu_options.append("🚨 查看紧急求助状态")
        else:
            menu_options.append("🚨 紧急求助")
        
        pending_orders = self.dispatch_system.get_pending_orders_for_driver(self.current_user)
        if pending_orders:
            menu_options.append(f"查看待接订单 ({len(pending_orders)}个)")
        
        if driver.status == DriverStatus.ON_TRIP:
            menu_options.append("完成当前行程")
        
        menu_options.extend([
            "查看热力图推荐",
            "管理紧急联系人",
            "查看我的订单历史",
            "查看我的统计信息",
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
            self._driver_trigger_emergency()
        elif selected_option == "🚨 查看紧急求助状态":
            self._driver_view_emergency_status()
        elif selected_option == "查看热力图推荐":
            self._driver_view_heatmap_recommendation()
        elif selected_option == "管理紧急联系人":
            self._driver_manage_emergency_contacts()
        elif selected_option.startswith("查看待接订单"):
            self._driver_view_pending_orders()
        elif selected_option == "完成当前行程":
            self._driver_complete_trip()
        elif selected_option == "查看我的订单历史":
            self._driver_view_order_history()
        elif selected_option == "查看我的统计信息":
            self._driver_view_statistics()
        elif selected_option == "更新当前位置":
            self._driver_update_location()
        elif selected_option == "退出登录":
            self.current_user = None
            self.user_type = None
    
    def _driver_go_online(self):
        driver = self.dispatch_system.drivers[self.current_user]
        driver.go_online()
        self.dispatch_system.add_driver_to_queue(self.current_user)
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
        print(f"\n{driver.name} 已下线。")
        input("按回车继续...")
    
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
            
            print(f"\n{'='*50}")
            print(f"订单 {i}: {order.order_id}")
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
            
            if self.dispatch_system.driver_accept_order(self.current_user, order.order_id):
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
        
        self.pricing_system.update_order_with_fare(
            order=current_order,
            track=track,
            additional_surcharges=additional_surcharges
        )
        
        current_order.status = OrderStatus.COMPLETED
        current_order.dropped_off_at = datetime.now()
        current_order.distance = track.calculate_distance()
        current_order.duration = track.get_duration()
        
        driver.complete_trip(current_order.total_fare)
        
        if current_order.passenger_id in self.passengers:
            self.passengers[current_order.passenger_id].add_ride(current_order.total_fare)
        
        print(f"\n{'='*50}")
        print("行程已完成！")
        print(f"订单号: {current_order.order_id}")
        print(f"行驶距离: {current_order.distance:.2f}公里")
        print(f"行驶时间: {current_order.duration:.2f}分钟")
        print(f"\n费用明细:")
        print(f"  起步价: {format_currency(current_order.base_fare)}")
        print(f"  里程费: {format_currency(current_order.distance_fare)}")
        print(f"  时长费: {format_currency(current_order.time_fare)}")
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
        
        print(f"\n位置已更新: 纬度 {new_lat:.4f}, 经度 {new_lon:.4f}")
        input("按回车继续...")
    
    def _show_admin_menu(self):
        active_emergencies = self.emergency_system.get_active_alerts()
        
        print("当前用户: 管理员")
        if active_emergencies:
            print(f"🚨 活跃紧急求助: {len(active_emergencies)}起")
        print()
        print("管理员功能菜单：")
        print()
        
        menu_items = [
            "查看紧急求助",
            "查看所有司机",
            "查看所有订单",
            "查看所有评价",
            "处理投诉",
            "查看拼车统计",
            "查看动态调价",
            "生成结算单",
            "查看结算单",
            "查看定价配置",
            "修改定价配置",
            "退出登录"
        ]
        
        print_menu(menu_items)
        
        choice = get_valid_integer("请选择: ", 1, len(menu_items))
        
        if choice == 1:
            self._admin_view_emergency_alerts()
        elif choice == 2:
            self._admin_view_all_drivers()
        elif choice == 3:
            self._admin_view_all_orders()
        elif choice == 4:
            self._admin_view_all_reviews()
        elif choice == 5:
            self._admin_handle_complaints()
        elif choice == 6:
            self._admin_view_carpool_statistics()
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
    
    def _admin_view_all_drivers(self):
        print("\n--- 所有司机 ---")
        
        drivers = self.dispatch_system.get_all_drivers()
        
        if not drivers:
            print("\n没有注册的司机")
        else:
            print(f"\n共 {len(drivers)} 名司机")
            for d in drivers:
                print(f"\n{'='*50}")
                print(f"司机ID: {d['driver_id']}")
                print(f"姓名: {d['name']}")
                print(f"电话: {d['phone']}")
                print(f"车牌: {d['license_plate']}")
                print(f"车型: {d['car_model']}")
                print(f"评分: {d['rating']}星")
                print(f"状态: {d['status']}")
                print(f"在线时长: {d['online_time']}")
                print(f"今日订单: {d['daily_orders']}单")
                print(f"今日营收: {format_currency(d['daily_revenue'])}")
                if d['under_review']:
                    print(f"⚠  审核中: {d['review_reason']}")
        
        input("\n按回车继续...")
    
    def _admin_view_all_orders(self):
        print("\n--- 所有订单 ---")
        
        orders = self.dispatch_system.get_all_orders()
        
        if not orders:
            print("\n没有订单")
        else:
            orders.sort(key=lambda o: o['created_at'] if o['created_at'] else '', reverse=True)
            
            print(f"\n共 {len(orders)} 个订单")
            for o in orders[:20]:
                print(f"\n{'='*50}")
                print(f"订单号: {o['order_id']}")
                print(f"乘客ID: {o['passenger_id']}")
                print(f"司机ID: {o['driver_id'] or '未分配'}")
                print(f"状态: {o['status']}")
                print(f"创建时间: {o['created_at']}")
                
                if o['status'] == 'completed':
                    print(f"距离: {o['distance']}公里")
                    print(f"时长: {o['duration']}分钟")
                    print(f"总费用: {format_currency(o['fare']['total'])}")
                    print(f"平台抽成: {format_currency(o['fare']['platform_fee'])}")
                    print(f"司机收入: {format_currency(o['fare']['driver_earnings'])}")
        
        input("\n按回车继续...")
    
    def _admin_view_all_reviews(self):
        print("\n--- 所有评价 ---")
        
        reviews = self.review_system.get_all_reviews()
        
        if not reviews:
            print("\n没有评价")
        else:
            reviews.sort(key=lambda r: r['created_at'], reverse=True)
            
            print(f"\n共 {len(reviews)} 条评价")
            for r in reviews:
                stars = "★" * r['rating'] + "☆" * (5 - r['rating'])
                print(f"\n{'='*50}")
                print(f"评价ID: {r['review_id']}")
                print(f"订单号: {r['order_id']}")
                print(f"乘客ID: {r['passenger_id']}")
                print(f"司机ID: {r['driver_id']}")
                print(f"评分: {stars} ({r['rating']}星)")
                if r['comment']:
                    print(f"评价: {r['comment']}")
                print(f"时间: {r['created_at']}")
                if r['is_negative']:
                    print("⚠  差评")
        
        input("\n按回车继续...")
    
    def _admin_handle_complaints(self):
        print("\n--- 处理投诉 ---")
        
        pending_complaints = self.review_system.get_pending_complaints()
        
        if not pending_complaints:
            print("\n没有待处理的投诉")
            input("按回车继续...")
            return
        
        print(f"\n共 {len(pending_complaints)} 条待处理投诉")
        
        for i, complaint in enumerate(pending_complaints, 1):
            print(f"\n{'='*50}")
            print(f"投诉 {i}: {complaint.complaint_id}")
            print(f"订单号: {complaint.order_id}")
            print(f"乘客ID: {complaint.passenger_id}")
            print(f"司机ID: {complaint.driver_id}")
            print(f"投诉原因: {complaint.reason}")
            if complaint.details:
                print(f"详细描述: {complaint.details}")
            print(f"投诉时间: {complaint.created_at.strftime('%Y-%m-%d %H:%M:%S')}")
        
        print("\n操作选项：")
        print_menu(["处理投诉", "返回"])
        
        action = get_valid_integer("请选择: ", 1, 2)
        
        if action == 2:
            return
        
        complaint_idx = get_valid_integer("请选择要处理的投诉编号: ", 1, len(pending_complaints)) - 1
        complaint = pending_complaints[complaint_idx]
        
        print("\n处理选项：")
        print_menu([
            "判定投诉成立",
            "驳回投诉"
        ])
        
        result = get_valid_integer("请选择: ", 1, 2)
        
        reviewer_note = input("请输入处理备注: ").strip()
        
        if result == 1:
            action_taken = input("请输入采取的措施 (如: 警告、罚款等): ").strip()
            self.review_system.resolve_complaint(
                complaint.complaint_id,
                reviewer_note,
                action_taken
            )
            print("\n投诉已处理（判定成立）")
        else:
            self.review_system.dismiss_complaint(
                complaint.complaint_id,
                reviewer_note
            )
            print("\n投诉已驳回")
        
        input("按回车继续...")
    
    def _admin_generate_settlement(self):
        print("\n--- 生成结算单 ---")
        
        print("\n请选择结算周期：")
        print_menu([
            "日结",
            "周结",
            "月结"
        ])
        
        period_choice = get_valid_integer("请选择 (输入0返回): ", 0, 3)
        
        if period_choice == 0:
            return
        
        periods = [SettlementPeriod.DAILY, SettlementPeriod.WEEKLY, SettlementPeriod.MONTHLY]
        period = periods[period_choice - 1]
        
        period_names = ["日结", "周结", "月结"]
        print(f"\n正在生成{period_names[period_choice - 1]}结算单...")
        
        settlements_created = []
        
        for driver_id in self.dispatch_system.drivers:
            settlement = self.settlement_system.create_settlement(
                driver_id=driver_id,
                period=period,
                orders=list(self.dispatch_system.orders.values()),
                drivers=self.dispatch_system.drivers
            )
            
            if settlement:
                settlements_created.append(settlement)
        
        if settlements_created:
            print(f"\n成功生成 {len(settlements_created)} 份结算单")
            
            for s in settlements_created:
                print(f"\n{'='*50}")
                print(f"结算单号: {s.settlement_id}")
                print(f"司机ID: {s.driver_id}")
                print(f"周期: {s.period.value}")
                print(f"日期: {s.start_date} 至 {s.end_date}")
                print(f"订单数: {s.total_orders}")
                print(f"在线时长: {s.total_online_hours:.2f}小时")
                print(f"总营收: {format_currency(s.total_revenue)}")
                print(f"平台抽成: {format_currency(s.total_platform_fees)}")
                print(f"司机收入: {format_currency(s.driver_earnings)}")
                print(f"状态: {s.status}")
        else:
            print("\n没有需要结算的订单")
        
        input("\n按回车继续...")
    
    def _admin_view_settlements(self):
        print("\n--- 结算单列表 ---")
        
        settlements = self.settlement_system.get_all_settlements()
        
        if not settlements:
            print("\n没有结算单")
        else:
            settlements.sort(key=lambda s: s['created_at'], reverse=True)
            
            print(f"\n共 {len(settlements)} 份结算单")
            for s in settlements:
                print(f"\n{'='*50}")
                print(f"结算单号: {s['settlement_id']}")
                print(f"司机ID: {s['driver_id']}")
                print(f"周期: {s['period']}")
                print(f"日期: {s['start_date']} 至 {s['end_date']}")
                print(f"订单数: {s['total_orders']}")
                print(f"在线时长: {s['total_online_hours']}小时")
                print(f"司机收入: {format_currency(s['driver_earnings'])}")
                print(f"状态: {s['status']}")
                if s['status'] == 'paid':
                    print(f"已支付: {format_currency(s['paid_amount'])}")
                    print(f"支付时间: {s['paid_at']}")
        
        input("\n按回车继续...")
    
    def _admin_view_pricing_config(self):
        print("\n--- 定价配置 ---")
        
        config = self.pricing_system.get_pricing_config()
        
        print(f"\n基础定价:")
        print(f"  起步价: {format_currency(config['base_rate'])}")
        print(f"  里程费: {format_currency(config['per_km_rate'])}/公里")
        print(f"  时长费: {format_currency(config['per_min_rate'])}/分钟")
        print(f"  平台抽成: {config['platform_fee_percent']}%")
        
        print(f"\n夜间附加费:")
        print(f"  时段: {config['night_surcharge']['start_hour']}:00 - {config['night_surcharge']['end_hour']}:00")
        print(f"  倍率: {config['night_surcharge']['multiplier']}倍")
        
        print(f"\n高峰时段附加费:")
        print(f"  时段: {', '.join(map(str, config['peak_hours']['hours']))}点")
        print(f"  倍率: {config['peak_hours']['multiplier']}倍")
        
        input("\n按回车继续...")
    
    def _admin_update_pricing_config(self):
        print("\n--- 修改定价配置 ---")
        
        print("\n当前配置:")
        config = self.pricing_system.get_pricing_config()
        print(f"  起步价: {format_currency(config['base_rate'])}")
        print(f"  里程费: {format_currency(config['per_km_rate'])}/公里")
        print(f"  时长费: {format_currency(config['per_min_rate'])}/分钟")
        print(f"  平台抽成: {config['platform_fee_percent']}%")
        
        print("\n请输入新的配置（直接回车保持原值）:")
        
        base_rate_input = input(f"新起步价 (当前: {config['base_rate']}): ").strip()
        per_km_input = input(f"新里程费 (当前: {config['per_km_rate']}): ").strip()
        per_min_input = input(f"新时长费 (当前: {config['per_min_rate']}): ").strip()
        platform_fee_input = input(f"新平台抽成百分比 (当前: {config['platform_fee_percent']}): ").strip()
        
        try:
            base_rate = float(base_rate_input) if base_rate_input else None
        except ValueError:
            base_rate = None
        
        try:
            per_km_rate = float(per_km_input) if per_km_input else None
        except ValueError:
            per_km_rate = None
        
        try:
            per_min_rate = float(per_min_input) if per_min_input else None
        except ValueError:
            per_min_rate = None
        
        try:
            platform_fee_percent = float(platform_fee_input) if platform_fee_input else None
        except ValueError:
            platform_fee_percent = None
        
        self.pricing_system.update_pricing_config(
            base_rate=base_rate,
            per_km_rate=per_km_rate,
            per_min_rate=per_min_rate,
            platform_fee_percent=platform_fee_percent
        )
        
        print("\n定价配置已更新！")
        input("按回车继续...")
    
    def _passenger_request_carpool(self):
        passenger = self.passengers[self.current_user]
        
        existing_carpool = self.carpool_system.get_carpool_by_passenger(self.current_user)
        if existing_carpool:
            print(f"\n您已有一个拼车请求，状态: {existing_carpool.status.value}")
            input("按回车继续...")
            return
        
        print("\n--- 发起拼车请求 ---")
        
        print(f"\n当前位置: 纬度 {passenger.latitude:.4f}, 经度 {passenger.longitude:.4f}")
        print("\n请输入目的地坐标:")
        
        try:
            dest_lat = get_valid_float("目的地纬度 (39.9左右): ", 39.0, 41.0)
            dest_lon = get_valid_float("目的地经度 (116.4左右): ", 115.0, 118.0)
        except KeyboardInterrupt:
            return
        
        seats = get_valid_integer("请选择拼车座位数 (1-3): ", 1, 3)
        
        print("\n您可以设置最大绕路容忍度（公里）:")
        print("  1. 2公里 (推荐)")
        print("  2. 3公里")
        print("  3. 5公里")
        
        detour_choice = get_valid_integer("请选择: ", 1, 3)
        detour_tolerance_km = [2.0, 3.0, 5.0][detour_choice - 1]
        
        print("\n正在搜索可匹配的拼车...")
        
        carpool, is_new = self.carpool_system.request_carpool(
            passenger_id=self.current_user,
            pickup_lat=passenger.latitude,
            pickup_lon=passenger.longitude,
            dropoff_lat=dest_lat,
            dropoff_lon=dest_lon,
            seats=seats,
            detour_tolerance_km=detour_tolerance_km
        )
        
        if is_new:
            print(f"\n✓ 已创建新的拼车请求 (ID: {carpool.carpool_id})")
            print("正在等待其他乘客加入...")
        else:
            print(f"\n✓ 已加入拼车 (ID: {carpool.carpool_id})")
            print(f"当前拼车人数: {carpool.get_passenger_count()}人")
        
        input("按回车继续...")
    
    def _passenger_view_carpool(self):
        carpool = self.carpool_system.get_carpool_by_passenger(self.current_user)
        
        if not carpool:
            print("\n您没有进行中的拼车请求")
            input("按回车继续...")
            return
        
        print("\n--- 我的拼车状态 ---")
        print(f"\n拼车ID: {carpool.carpool_id}")
        print(f"状态: {carpool.status.value}")
        print(f"当前乘客数: {carpool.get_passenger_count()}/{carpool.max_capacity}人")
        
        if carpool.assigned_driver_id:
            print(f"分配司机: {carpool.assigned_driver_id}")
        
        if carpool.estimated_total_fare:
            print(f"预估总费用: {format_currency(carpool.estimated_total_fare)}")
        
        print(f"\n乘客列表:")
        for info in carpool.passengers:
            status_text = {
                PassengerCarpoolStatus.WAITING: "等待中",
                PassengerCarpoolStatus.MATCHED: "已匹配",
                PassengerCarpoolStatus.PICKED_UP: "已接驾",
                PassengerCarpoolStatus.DROPPED_OFF: "已送达",
                PassengerCarpoolStatus.CANCELLED: "已取消"
            }.get(info.status, "未知")
            
            is_me = " (您)" if info.passenger_id == self.current_user else ""
            print(f"  - {info.passenger_id}{is_me}: {status_text}")
            if info.estimated_share:
                print(f"      预估分摊费用: {format_currency(info.estimated_share)}")
        
        input("按回车继续...")
    
    def _passenger_cancel_carpool(self):
        carpool = self.carpool_system.get_carpool_by_passenger(self.current_user)
        
        if not carpool:
            print("\n您没有进行中的拼车请求")
            input("按回车继续...")
            return
        
        print(f"\n当前拼车状态: {carpool.status.value}")
        
        if carpool.status in [CarpoolStatus.IN_PROGRESS, CarpoolStatus.COMPLETED]:
            print("行程已开始，无法取消拼车")
            input("按回车继续...")
            return
        
        if confirm_action("确认取消您的拼车请求？"):
            if carpool.get_passenger_count() <= 1:
                self.carpool_system.cancel_carpool(carpool.carpool_id, "乘客取消")
                print("\n✓ 拼车已取消")
            else:
                self.carpool_system.remove_passenger(carpool.carpool_id, self.current_user)
                print("\n✓ 已退出拼车")
        
        input("按回车继续...")
    
    def _driver_trigger_emergency(self):
        driver = self.dispatch_system.drivers[self.current_user]
        
        active_alert = self.emergency_system.get_active_alert_for_driver(self.current_user)
        if active_alert:
            print(f"\n您已有一个活跃的紧急求助 (ID: {active_alert.alert_id})")
            input("按回车继续...")
            return
        
        print("\n" + "="*50)
        print("🚨 紧急求助 - 请选择求助类型")
        print("="*50)
        print()
        print("1. 交通事故")
        print("2. 医疗紧急")
        print("3. 乘客骚扰")
        print("4. 安全威胁")
        print("5. 其他紧急情况")
        print("0. 取消")
        
        choice = get_valid_integer("\n请选择: ", 0, 5)
        
        if choice == 0:
            return
        
        emergency_types = [
            EmergencyType.ACCIDENT,
            EmergencyType.MEDICAL,
            EmergencyType.HARASSMENT,
            EmergencyType.SECURITY,
            EmergencyType.OTHER
        ]
        emergency_type = emergency_types[choice - 1]
        
        print(f"\n🚨 正在上报紧急求助: {emergency_type.value}")
        print(f"位置: 纬度 {driver.latitude:.4f}, 经度 {driver.longitude:.4f}")
        
        alert = self.emergency_system.trigger_emergency(
            driver_id=self.current_user,
            emergency_type=emergency_type,
            latitude=driver.latitude,
            longitude=driver.longitude
        )
        
        if alert:
            print(f"\n✓ 紧急求助已发送！求助ID: {alert.alert_id}")
            print("平台和您的紧急联系人已收到通知")
            print("请保持电话畅通，平台客服将立即联系您")
        else:
            print("\n✗ 发送失败，请重试")
        
        input("按回车继续...")
    
    def _driver_view_emergency_status(self):
        alert = self.emergency_system.get_active_alert_for_driver(self.current_user)
        
        if not alert:
            print("\n您没有活跃的紧急求助")
            input("按回车继续...")
            return
        
        print("\n--- 紧急求助状态 ---")
        print(f"\n求助ID: {alert.alert_id}")
        print(f"类型: {alert.emergency_type.value}")
        print(f"状态: {alert.status.value}")
        print(f"触发时间: {alert.triggered_at.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"当前位置: 纬度 {alert.latest_latitude:.4f}, 经度 {alert.latest_longitude:.4f}")
        
        if alert.status == EmergencyStatus.RESOLVED:
            print(f"解决时间: {alert.resolved_at.strftime('%Y-%m-%d %H:%M:%S')}")
        
        if alert.notes:
            print(f"备注: {alert.notes}")
        
        print(f"\n通知状态:")
        print(f"  平台通知: {'✓ 已发送' if alert.platform_notified else '未发送'}")
        print(f"  紧急联系人: {'✓ 已通知' if alert.emergency_contacts_notified else '未通知'}")
        
        input("按回车继续...")
    
    def _driver_view_heatmap_recommendation(self):
        driver = self.dispatch_system.drivers[self.current_user]
        
        print("\n--- 热力图推荐 ---")
        
        self._refresh_heatmap()
        
        recommendation = self.heatmap_system.get_driver_recommendation(
            driver_lat=driver.latitude,
            driver_lon=driver.longitude,
            max_distance_km=5.0
        )
        
        if not recommendation:
            print("\n当前没有特别推荐的区域")
            input("按回车继续...")
            return
        
        print(f"\n当前位置: 纬度 {driver.latitude:.4f}, 经度 {driver.longitude:.4f}")
        
        print(f"\n推荐待客区域 (按优先级排序):")
        for i, (grid, dist, demand) in enumerate(recommendation[:5], 1):
            density_level = "低"
            if grid.density_score >= 7.0:
                density_level = "高"
            elif grid.density_score >= 4.0:
                density_level = "中"
            
            print(f"\n{i}. 网格 {grid.grid_id} (距离您 {dist:.1f}公里)")
            print(f"   订单密度: {density_level} ({grid.density_score:.1f}/10)")
            print(f"   网格范围: 纬度 {grid.center_lat:.4f}, 经度 {grid.center_lon:.4f}")
            
            if grid.order_count > 0:
                print(f"   活跃订单: {grid.order_count}个")
            if grid.idle_driver_count > 0:
                print(f"   空闲司机: {grid.idle_driver_count}人")
            
            if demand:
                ratio = demand.demand_supply_ratio
                if ratio > 2.0:
                    print(f"   ⚠ 供需紧张: {ratio:.1f}订单/司机")
        
        hot_areas = self.heatmap_system.get_hot_areas(min_density_score=5.0)
        if hot_areas:
            print(f"\n\n热门区域汇总:")
            for area in hot_areas[:3]:
                print(f"  - {area['grid_id']}: {area['density_level']}密度 ({area['order_count']}订单)")
        
        input("按回车继续...")
    
    def _driver_manage_emergency_contacts(self):
        contacts = self.emergency_system.get_emergency_contacts(self.current_user)
        
        print("\n--- 紧急联系人管理 ---")
        
        if contacts:
            print(f"\n已设置 {len(contacts)} 个紧急联系人:")
            for i, contact in enumerate(contacts, 1):
                print(f"\n{i}. {contact.name}")
                print(f"   电话: {contact.phone}")
                print(f"   关系: {contact.relation}")
        else:
            print("\n您还没有设置紧急联系人")
        
        print("\n操作选项:")
        print("1. 添加紧急联系人")
        if contacts:
            print("2. 删除紧急联系人")
        print("0. 返回")
        
        max_choice = 2 if contacts else 1
        choice = get_valid_integer("请选择: ", 0, max_choice)
        
        if choice == 0:
            return
        
        if choice == 1:
            print("\n--- 添加紧急联系人 ---")
            name = input("姓名: ").strip()
            if not name:
                print("姓名不能为空")
                input("按回车继续...")
                return
            
            phone = input("电话: ").strip()
            if not phone:
                print("电话不能为空")
                input("按回车继续...")
                return
            
            relation = input("关系 (如: 配偶、父母、朋友): ").strip() or "其他"
            
            if len(contacts) >= 3:
                print("\n最多只能添加3个紧急联系人")
                input("按回车继续...")
                return
            
            self.emergency_system.add_emergency_contact(
                driver_id=self.current_user,
                name=name,
                phone=phone,
                relation=relation
            )
            print("\n✓ 紧急联系人已添加")
        
        elif choice == 2 and contacts:
            if len(contacts) == 1:
                if confirm_action(f"确定删除联系人 {contacts[0].name}？"):
                    self.emergency_system.remove_emergency_contact(contacts[0].contact_id)
                    print("\n✓ 联系人已删除")
            else:
                idx = get_valid_integer("请选择要删除的联系人编号: ", 1, len(contacts)) - 1
                contact = contacts[idx]
                if confirm_action(f"确定删除联系人 {contact.name}？"):
                    self.emergency_system.remove_emergency_contact(contact.contact_id)
                    print("\n✓ 联系人已删除")
        
        input("按回车继续...")
    
    def _admin_view_emergency_alerts(self):
        print("\n--- 紧急求助管理 ---")
        
        active_alerts = self.emergency_system.get_active_alerts()
        all_alerts = self.emergency_system.get_all_alerts()
        
        print(f"\n活跃求助: {len(active_alerts)}起")
        print(f"历史求助: {len(all_alerts) - len(active_alerts)}起")
        
        if active_alerts:
            print(f"\n{'='*50}")
            print("🚨 活跃求助列表:")
            for alert in active_alerts:
                print(f"\n{'='*50}")
                print(f"求助ID: {alert.alert_id}")
                print(f"司机ID: {alert.driver_id}")
                print(f"类型: {alert.emergency_type.value}")
                print(f"状态: {alert.status.value}")
                print(f"触发时间: {alert.triggered_at.strftime('%Y-%m-%d %H:%M:%S')}")
                print(f"当前位置: 纬度 {alert.latest_latitude:.4f}, 经度 {alert.latest_longitude:.4f}")
                
                print("\n操作选项:")
                if alert.status == EmergencyStatus.ACTIVE:
                    print("1. 标记为已响应")
                elif alert.status == EmergencyStatus.RESPONDING:
                    print("1. 标记为已解决")
                    print("2. 标记为误报")
                print("0. 跳过")
                
                action = get_valid_integer("请选择: ", 0, 2)
                
                if action == 1:
                    if alert.status == EmergencyStatus.ACTIVE:
                        self.emergency_system.start_response(alert.alert_id)
                        print("✓ 已标记为响应中")
                    elif alert.status == EmergencyStatus.RESPONDING:
                        note = input("请输入解决备注: ").strip()
                        self.emergency_system.resolve_alert(alert.alert_id, note)
                        print("✓ 已标记为已解决")
                elif action == 2 and alert.status == EmergencyStatus.RESPONDING:
                    note = input("请输入误报说明: ").strip()
                    self.emergency_system.mark_false_alarm(alert.alert_id, note)
                    print("✓ 已标记为误报")
        
        if all_alerts and not active_alerts:
            print(f"\n最近的历史求助:")
            for alert in all_alerts[-5:]:
                print(f"\n  求助ID: {alert.alert_id}")
                print(f"  司机ID: {alert.driver_id}")
                print(f"  类型: {alert.emergency_type.value}")
                print(f"  状态: {alert.status.value}")
                print(f"  时间: {alert.triggered_at.strftime('%Y-%m-%d %H:%M:%S')}")
        
        input("按回车继续...")
    
    def _admin_view_carpool_statistics(self):
        print("\n--- 拼车统计 ---")
        
        carpool_stats = self.carpool_system.get_statistics()
        
        print(f"\n拼车概览:")
        print(f"  总拼车数: {carpool_stats['total_carpools']}")
        print(f"  进行中: {carpool_stats['active_carpools']}")
        print(f"  已完成: {carpool_stats['completed_carpools']}")
        print(f"  已取消: {carpool_stats['cancelled_carpools']}")
        print(f"  总乘客数: {carpool_stats['total_passengers']}")
        print(f"  平均每车人数: {carpool_stats['avg_passengers_per_carpool']:.1f}")
        
        active_carpools = self.carpool_system.get_all_carpools()
        if active_carpools:
            print(f"\n{'='*50}")
            print("进行中的拼车:")
            for carpool in active_carpools[:10]:
                print(f"\n  拼车ID: {carpool.carpool_id}")
                print(f"  状态: {carpool.status.value}")
                print(f"  乘客数: {carpool.get_passenger_count()}/{carpool.max_capacity}")
                if carpool.assigned_driver_id:
                    print(f"  分配司机: {carpool.assigned_driver_id}")
        
        input("按回车继续...")
    
    def _admin_view_dynamic_pricing(self):
        print("\n--- 动态调价管理 ---")
        
        self._refresh_heatmap()
        
        print("\n当前区域供需情况 (热力图网格):")
        
        grids = self.heatmap_system.get_all_grids()
        if grids:
            grids_with_demand = []
            for grid in grids:
                if grid.order_count > 0 or grid.idle_driver_count > 0:
                    demand = DemandMetrics(
                        total_orders=grid.order_count,
                        idle_drivers=grid.idle_driver_count if grid.idle_driver_count > 0 else 1,
                        center_lat=grid.center_lat,
                        center_lon=grid.center_lon,
                        radius_km=0.5
                    )
                    grids_with_demand.append((grid, demand))
            
            if grids_with_demand:
                grids_with_demand.sort(key=lambda x: x[1].demand_supply_ratio, reverse=True)
                
                for grid, demand in grids_with_demand[:10]:
                    multiplier = self.dynamic_pricing_system.get_surge_multiplier_for_region(
                        lat=grid.center_lat,
                        lon=grid.center_lon
                    )
                    
                    ratio = demand.demand_supply_ratio
                    status = "正常"
                    if multiplier > 1.5:
                        status = "特高峰"
                    elif multiplier > 1.2:
                        status = "高峰"
                    elif multiplier < 1.0:
                        status = "低谷"
                    
                    print(f"\n网格 {grid.grid_id}:")
                    print(f"  供需比: {ratio:.1f}订单/司机")
                    print(f"  加价倍数: {multiplier}x")
                    print(f"  状态: {status}")
                    print(f"  订单数: {grid.order_count}, 空闲司机: {grid.idle_driver_count}")
            else:
                print("\n当前没有活跃的订单或司机数据")
        else:
            print("\n暂无热力图数据")
        
        surge_zones = self.dynamic_pricing_system.get_all_surge_zones()
        if surge_zones:
            print(f"\n{'='*50}")
            print("已设置的高峰加价区域:")
            for zone in surge_zones:
                level_text = {
                    SurgeLevel.LOW: "低峰 (降价)",
                    SurgeLevel.NORMAL: "正常",
                    SurgeLevel.MEDIUM: "中高峰",
                    SurgeLevel.HIGH: "高峰",
                    SurgeLevel.VERY_HIGH: "特高峰",
                    SurgeLevel.EXTREME: "极高峰"
                }.get(zone.current_level, "未知")
                
                print(f"\n  区域ID: {zone.zone_id}")
                print(f"  范围: 纬度 {zone.center_lat:.4f}, 经度 {zone.center_lon:.4f}, 半径 {zone.radius_km}公里")
                print(f"  当前等级: {level_text}")
                print(f"  加价倍数: {zone.multiplier}x")
        
        print("\n操作选项:")
        print("1. 手动设置高峰加价区域")
        print("0. 返回")
        
        choice = get_valid_integer("请选择: ", 0, 1)
        
        if choice == 1:
            print("\n--- 设置高峰加价区域 ---")
            
            try:
                lat = get_valid_float("中心纬度: ", 39.0, 41.0)
                lon = get_valid_float("中心经度: ", 115.0, 118.0)
                radius = get_valid_float("半径 (公里, 默认2): ", 0.5, 10.0, default=2.0)
            except KeyboardInterrupt:
                return
            
            print("\n选择高峰等级:")
            print("1. 低峰 (0.9x)")
            print("2. 正常 (1.0x)")
            print("3. 中高峰 (1.3x)")
            print("4. 高峰 (1.6x)")
            print("5. 特高峰 (2.0x)")
            print("6. 极高峰 (2.5x)")
            
            level_choice = get_valid_integer("请选择: ", 1, 6)
            levels = [
                SurgeLevel.LOW,
                SurgeLevel.NORMAL,
                SurgeLevel.MEDIUM,
                SurgeLevel.HIGH,
                SurgeLevel.VERY_HIGH,
                SurgeLevel.EXTREME
            ]
            level = levels[level_choice - 1]
            
            reason = input("设置原因 (可选): ").strip()
            
            self.dynamic_pricing_system.create_surge_zone(
                center_lat=lat,
                center_lon=lon,
                radius_km=radius,
                surge_level=level,
                reason=reason or "管理员设置"
            )
            print("\n✓ 高峰加价区域已设置")
            input("按回车继续...")


def main():
    try:
        app = TaxiManagementSystem()
        app.run()
    except KeyboardInterrupt:
        print("\n\n系统已退出。")
        sys.exit(0)
    except Exception as e:
        print(f"\n系统错误: {e}")
        import traceback
        traceback.print_exc()
        input("按回车退出...")
        sys.exit(1)


if __name__ == "__main__":
    main()
