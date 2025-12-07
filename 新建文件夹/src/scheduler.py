"""
任务调度模块
负责调度购买任务、快照任务等
"""
import logging
import schedule
import time
import random
from datetime import datetime, timedelta
from typing import List, Dict, Callable, Optional
from threading import Thread
from src.utils import parse_time, get_current_time_str


class TaskScheduler:
    """任务调度器"""
    
    def __init__(self, config: Dict):
        """
        初始化任务调度器
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        self.purchase_strategy = config.get("purchase_strategy", {})
        self.projects = config.get("projects", [])
        self.point_config = config.get("point_detection", {})
        
        self.running = False
        self.scheduler_thread = None
        
        # 购买时间点
        self.purchase_times = self.purchase_strategy.get("purchase_times", [])
        
        # 回调函数
        self.purchase_callback: Optional[Callable] = None
        self.snapshot_callback: Optional[Callable] = None
        self.point_check_callback: Optional[Callable] = None
        
    def set_purchase_callback(self, callback: Callable):
        """设置购买回调函数"""
        self.purchase_callback = callback
    
    def set_snapshot_callback(self, callback: Callable):
        """设置快照回调函数"""
        self.snapshot_callback = callback
    
    def set_point_check_callback(self, callback: Callable):
        """设置积分检查回调函数"""
        self.point_check_callback = callback
    
    def schedule_purchase_tasks(self, wallet_indices: List[int], wallet_count: int):
        """
        调度购买任务
        
        Args:
            wallet_indices: 要分配的钱包索引列表
            wallet_count: 总钱包数量
        """
        if not self.purchase_callback:
            self.logger.warning("购买回调函数未设置，无法调度购买任务")
            return
        
        # 计算每个时间点分配的钱包数量
        wallets_per_time = self.purchase_strategy.get("wallets_per_time")
        
        if wallets_per_time is None:
            # 平均分配
            wallets_per_time = len(wallet_indices) // len(self.purchase_times) if self.purchase_times else []
        
        # 为每个购买时间点分配钱包
        time_index = 0
        for purchase_time_str in self.purchase_times:
            try:
                purchase_time = parse_time(purchase_time_str)
                
                # 计算这个时间点分配多少个钱包
                if isinstance(wallets_per_time, list):
                    count = wallets_per_time[time_index] if time_index < len(wallets_per_time) else 1
                else:
                    count = wallets_per_time
                
                # 选择钱包
                assigned_wallets = wallet_indices[:count]
                wallet_indices = wallet_indices[count:]
                
                if assigned_wallets:
                    # 调度任务
                    schedule.every().day.at(purchase_time_str).do(
                        self._execute_purchase_task,
                        assigned_wallets,
                        purchase_time_str
                    )
                    
                    self.logger.info(f"已调度购买任务: {purchase_time_str}, 钱包数量: {len(assigned_wallets)}")
                
                time_index += 1
                
            except Exception as e:
                self.logger.error(f"调度购买任务 {purchase_time_str} 时出错: {e}")
    
    def schedule_snapshot_tasks(self):
        """调度快照任务"""
        if not self.snapshot_callback:
            self.logger.warning("快照回调函数未设置，无法调度快照任务")
            return
        
        for project in self.projects:
            snapshot_type = project.get("snapshot_type", "daily")
            snapshot_time = project.get("snapshot_time", "00:00")
            project_name = project.get("name", "unknown")
            
            try:
                if snapshot_type == "daily":
                    schedule.every().day.at(snapshot_time).do(
                        self._execute_snapshot_task,
                        project_name
                    )
                    self.logger.info(f"已调度每日快照任务: {project_name} at {snapshot_time}")
                    
                elif snapshot_type == "weekly":
                    # 每周任务需要指定星期几，这里简化处理为每天检查
                    schedule.every().day.at(snapshot_time).do(
                        self._execute_snapshot_task,
                        project_name
                    )
                    self.logger.info(f"已调度每周快照任务: {project_name} at {snapshot_time}")
                    
            except Exception as e:
                self.logger.error(f"调度快照任务 {project_name} 时出错: {e}")
    
    def schedule_point_check_tasks(self):
        """调度积分检查任务"""
        if not self.point_check_callback:
            self.logger.warning("积分检查回调函数未设置，无法调度检查任务")
            return
        
        check_interval = self.point_config.get("check_interval", 3600)  # 默认1小时
        
        if self.point_config.get("enable_real_time_monitoring", True):
            schedule.every(check_interval).seconds.do(
                self._execute_point_check_task
            )
            self.logger.info(f"已调度积分检查任务: 每{check_interval}秒")
    
    def _execute_purchase_task(self, wallet_indices: List[int], purchase_time: str):
        """执行购买任务"""
        self.logger.info(f"执行购买任务: {purchase_time}, 钱包数量: {len(wallet_indices)}")
        
        if self.purchase_callback:
            try:
                for wallet_index in wallet_indices:
                    # 添加随机延迟，避免同时交易
                    delay = random.uniform(1, 10)
                    time.sleep(delay)
                    
                    self.purchase_callback(wallet_index)
            except Exception as e:
                self.logger.error(f"执行购买任务时出错: {e}")
        else:
            self.logger.warning("购买回调函数未设置")
    
    def _execute_snapshot_task(self, project_name: str):
        """执行快照任务"""
        self.logger.info(f"执行快照任务: {project_name}")
        
        if self.snapshot_callback:
            try:
                self.snapshot_callback(project_name)
            except Exception as e:
                self.logger.error(f"执行快照任务时出错: {e}")
        else:
            self.logger.warning("快照回调函数未设置")
    
    def _execute_point_check_task(self):
        """执行积分检查任务"""
        self.logger.debug("执行积分检查任务")
        
        if self.point_check_callback:
            try:
                self.point_check_callback()
            except Exception as e:
                self.logger.error(f"执行积分检查任务时出错: {e}")
        else:
            self.logger.warning("积分检查回调函数未设置")
    
    def start(self):
        """启动调度器"""
        if self.running:
            self.logger.warning("调度器已在运行")
            return
        
        self.running = True
        self.scheduler_thread = Thread(target=self._run_scheduler, daemon=True)
        self.scheduler_thread.start()
        self.logger.info("任务调度器已启动")
    
    def stop(self):
        """停止调度器"""
        self.running = False
        if self.scheduler_thread:
            self.scheduler_thread.join(timeout=5)
        schedule.clear()
        self.logger.info("任务调度器已停止")
    
    def _run_scheduler(self):
        """运行调度器循环"""
        while self.running:
            schedule.run_pending()
            time.sleep(1)
    
    def get_next_run_times(self) -> Dict[str, str]:
        """获取下一个运行时间"""
        jobs = schedule.get_jobs()
        next_runs = {}
        
        for job in jobs:
            job_name = str(job.job_func)
            next_run = job.next_run
            
            if next_run:
                next_runs[job_name] = next_run.strftime("%Y-%m-%d %H:%M:%S")
        
        return next_runs

