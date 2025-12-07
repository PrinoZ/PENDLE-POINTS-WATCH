"""
Pendle YT 自动交易机器人 - 主程序
"""
import os
import sys
import logging
import signal
import random
import time
from pathlib import Path
from web3 import Web3
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# 添加src目录到路径
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.utils import load_config, setup_logging, ensure_directory
from src.wallet_manager import WalletManager
from src.asset_distributor import AssetDistributor
from src.pendle_client import PendleClient
from src.point_detector import PointDetector
from src.scheduler import TaskScheduler


class PendleYTBot:
    """Pendle YT 交易机器人主类"""
    
    def __init__(self, config_path: str = "config/config.yaml"):
        """初始化机器人"""
        # 加载配置
        self.config = load_config(config_path)
        
        # 设置日志
        self.logger = setup_logging(self.config)
        self.logger.info("=" * 50)
        self.logger.info("Pendle YT 自动交易机器人启动")
        self.logger.info("=" * 50)
        
        # 确保目录存在
        data_path = self.config.get("data", {}).get("base_path", "data")
        ensure_directory(data_path)
        ensure_directory("logs")
        
        # 初始化Web3
        network_config = self.config.get("network", {})
        rpc_url = network_config.get("rpc_url")
        if not rpc_url:
            raise ValueError("RPC URL未配置")
        
        self.w3 = Web3(Web3.HTTPProvider(rpc_url))
        if not self.w3.is_connected():
            raise ConnectionError(f"无法连接到RPC节点: {rpc_url}")
        
        chain_id = network_config.get("chain_id")
        if chain_id and self.w3.eth.chain_id != chain_id:
            self.logger.warning(f"链ID不匹配: 配置={chain_id}, 实际={self.w3.eth.chain_id}")
        
        self.logger.info(f"已连接到网络: {network_config.get('name', 'unknown')}")
        
        # 初始化各个模块
        self.wallet_manager = WalletManager(self.config)
        self.asset_distributor = AssetDistributor(self.w3, self.config, self.wallet_manager)
        self.pendle_client = PendleClient(self.w3, self.config)
        self.point_detector = PointDetector(self.w3, self.config, self.pendle_client, self.wallet_manager)
        self.scheduler = TaskScheduler(self.config)
        
        # 设置调度器回调
        self.scheduler.set_purchase_callback(self._purchase_yt)
        self.scheduler.set_snapshot_callback(self._take_snapshot)
        self.scheduler.set_point_check_callback(self._check_points)
        
        # 运行标志
        self.running = False
        
        # 注册信号处理
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def initialize(self):
        """初始化机器人"""
        self.logger.info("开始初始化机器人...")
        
        # 生成或加载钱包
        try:
            wallets = self.wallet_manager.generate_wallets()
            self.logger.info(f"钱包数量: {len(wallets)}")
            
            # 显示钱包地址
            for i, wallet in enumerate(wallets[:5]):  # 只显示前5个
                self.logger.info(f"钱包 {i}: {wallet.address}")
            if len(wallets) > 5:
                self.logger.info(f"... 还有 {len(wallets) - 5} 个钱包")
                
        except Exception as e:
            self.logger.error(f"初始化钱包失败: {e}")
            raise
        
        self.logger.info("机器人初始化完成")
    
    def distribute_assets(self):
        """分发资产到子钱包"""
        self.logger.info("开始分发资产...")
        
        try:
            results = self.asset_distributor.distribute_initial_assets()
            success_count = sum(1 for v in results.values() if v)
            self.logger.info(f"资产分发完成: {success_count}/{len(results)} 成功")
            
            # 检查钱包余额
            self.logger.info("检查钱包余额...")
            sub_wallets = self.wallet_manager.get_sub_wallets()
            for wallet in sub_wallets[:3]:  # 检查前3个
                balance = self.asset_distributor.check_wallet_balance(wallet.address)
                self.logger.info(f"钱包 {wallet.address}: ETH={balance.get('eth', 0):.6f}, Token={balance.get('token', 0):.6f}")
                
        except Exception as e:
            self.logger.error(f"分发资产失败: {e}")
            raise
    
    def setup_scheduler(self):
        """设置调度器任务"""
        self.logger.info("设置任务调度...")
        
        # 获取子钱包索引
        sub_wallets = self.wallet_manager.get_sub_wallets()
        wallet_indices = list(range(len(sub_wallets)))
        
        # 随机打乱钱包分配，避免模式化
        random.shuffle(wallet_indices)
        
        # 调度购买任务
        self.scheduler.schedule_purchase_tasks(wallet_indices, len(sub_wallets))
        
        # 调度快照任务
        self.scheduler.schedule_snapshot_tasks()
        
        # 调度积分检查任务
        self.scheduler.schedule_point_check_tasks()
        
        # 显示下一个运行时间
        next_runs = self.scheduler.get_next_run_times()
        self.logger.info("下一个任务运行时间:")
        for job_name, next_run in list(next_runs.items())[:5]:
            self.logger.info(f"  {job_name}: {next_run}")
    
    def _purchase_yt(self, wallet_index: int):
        """购买YT回调函数"""
        try:
            wallet = self.wallet_manager.get_sub_wallets()[wallet_index]
            self.logger.info(f"钱包 {wallet_index} ({wallet.address}) 开始购买YT...")
            
            # 获取购买金额（随机在最小和最大之间）
            asset_config = self.config.get("assets", {})
            min_amount = float(asset_config.get("min_purchase_amount", "0.001"))
            max_amount = float(asset_config.get("max_purchase_amount", "0.01"))
            purchase_amount = random.uniform(min_amount, max_amount)
            
            # 获取市场地址（需要从配置或查询获取）
            # 这里简化处理，实际应该从配置或动态查询
            projects = self.config.get("projects", [])
            if not projects:
                self.logger.warning("未配置项目信息，无法购买YT")
                return
            
            project = projects[0]  # 使用第一个项目
            market_address = project.get("market_address")  # 需要在配置中添加
            
            if not market_address:
                self.logger.warning("未配置市场地址，无法购买YT")
                return
            
            # 购买YT
            tx_hash = self.pendle_client.buy_yt_with_token(
                wallet=wallet,
                amount=purchase_amount,
                market_address=market_address
            )
            
            if tx_hash:
                self.logger.info(f"钱包 {wallet_index} 购买YT成功: {tx_hash}")
            else:
                self.logger.warning(f"钱包 {wallet_index} 购买YT失败")
                
        except Exception as e:
            self.logger.error(f"购买YT时出错 (钱包 {wallet_index}): {e}")
    
    def _take_snapshot(self, project_name: str):
        """快照回调函数"""
        try:
            self.logger.info(f"执行快照: {project_name}")
            self.point_detector.take_snapshot(project_name)
        except Exception as e:
            self.logger.error(f"执行快照时出错: {e}")
    
    def _check_points(self):
        """积分检查回调函数"""
        try:
            self.logger.debug("执行积分检查...")
            results = self.point_detector.check_all_wallets_points()
            
            # 记录有积分的钱包
            for wallet_address, projects in results.items():
                for project_name, point_data in projects.items():
                    if point_data and point_data.get("points"):
                        self.logger.info(
                            f"钱包 {wallet_address[:10]}... 项目 {project_name} "
                            f"积分: {point_data.get('points')}"
                        )
        except Exception as e:
            self.logger.error(f"积分检查时出错: {e}")
    
    def _signal_handler(self, signum, frame):
        """信号处理函数"""
        self.logger.info(f"收到信号 {signum}，正在关闭...")
        self.stop()
        sys.exit(0)
    
    def run(self):
        """运行机器人"""
        if self.running:
            self.logger.warning("机器人已在运行")
            return
        
        self.running = True
        
        try:
            # 初始化
            self.initialize()
            
            # 询问是否分发资产（首次运行）
            response = input("是否分发资产到子钱包？(y/n): ").strip().lower()
            if response == 'y':
                self.distribute_assets()
            
            # 设置调度器
            self.setup_scheduler()
            
            # 启动调度器
            self.scheduler.start()
            
            self.logger.info("=" * 50)
            self.logger.info("机器人运行中，按 Ctrl+C 停止...")
            self.logger.info("=" * 50)
            
            # 主循环
            while self.running:
                # 可以在这里添加其他监控逻辑
                time.sleep(60)  # 每分钟检查一次
                
        except KeyboardInterrupt:
            self.logger.info("收到中断信号...")
        except Exception as e:
            self.logger.error(f"运行时出错: {e}", exc_info=True)
        finally:
            self.stop()
    
    def stop(self):
        """停止机器人"""
        if not self.running:
            return
        
        self.running = False
        self.logger.info("正在停止机器人...")
        
        # 停止调度器
        self.scheduler.stop()
        
        self.logger.info("机器人已停止")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Pendle YT 自动交易机器人")
    parser.add_argument(
        "--config",
        type=str,
        default="config/config.yaml",
        help="配置文件路径 (默认: config/config.yaml)"
    )
    
    args = parser.parse_args()
    
    try:
        bot = PendleYTBot(config_path=args.config)
        bot.run()
    except Exception as e:
        logging.error(f"启动失败: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()

