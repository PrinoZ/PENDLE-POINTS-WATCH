"""
积分检测模块
负责检测钱包获得的积分，记录快照时间
"""
import logging
import csv
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from pathlib import Path
from web3 import Web3
from src.utils import get_current_time_str, ensure_directory
import json


class PointDetector:
    """积分检测器"""
    
    def __init__(self, w3: Web3, config: Dict, pendle_client, wallet_manager):
        """
        初始化积分检测器
        
        Args:
            w3: Web3实例
            config: 配置字典
            pendle_client: Pendle客户端实例
            wallet_manager: 钱包管理器实例
        """
        self.w3 = w3
        self.config = config
        self.pendle_client = pendle_client
        self.wallet_manager = wallet_manager
        self.logger = logging.getLogger(__name__)
        
        self.projects = config.get("projects", [])
        self.data_config = config.get("data", {})
        self.point_config = config.get("point_detection", {})
        
        # 数据存储路径
        base_path = self.data_config.get("base_path", "data")
        self.point_history_file = Path(base_path) / self.data_config.get("point_history", "points.csv")
        self.yt_snapshot_file = Path(base_path) / "yt_snapshots.csv"
        
        ensure_directory(base_path)
        
        # 初始化CSV文件
        self._init_csv_files()
        
        # 积分历史记录
        self.point_history: Dict[str, List[Dict]] = {}
        
    def _init_csv_files(self):
        """初始化CSV文件"""
        # 积分历史文件
        if not self.point_history_file.exists():
            with open(self.point_history_file, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow([
                    "timestamp", "project_name", "wallet_address", 
                    "yt_balance", "points", "snapshot_time"
                ])
        
        # YT快照文件
        if not self.yt_snapshot_file.exists():
            with open(self.yt_snapshot_file, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow([
                    "timestamp", "project_name", "wallet_address",
                    "yt_balance", "snapshot_type"
                ])
    
    def check_all_wallets_points(self, project_name: Optional[str] = None) -> Dict[str, Dict]:
        """
        检查所有钱包的积分
        
        Args:
            project_name: 项目名称（None表示检查所有项目）
        
        Returns:
            积分记录字典 {wallet_address: {project: points, ...}}
        """
        self.logger.info("开始检查所有钱包的积分...")
        
        wallets = self.wallet_manager.get_all_wallet_addresses()
        results = {}
        
        # 获取要检查的项目
        projects_to_check = self.projects
        if project_name:
            projects_to_check = [p for p in self.projects if p.get("name") == project_name]
        
        for wallet_address in wallets:
            results[wallet_address] = {}
            
            for project in projects_to_check:
                try:
                    points = self.check_wallet_points(wallet_address, project)
                    results[wallet_address][project["name"]] = points
                except Exception as e:
                    self.logger.error(f"检查钱包 {wallet_address} 项目 {project['name']} 积分时出错: {e}")
                    results[wallet_address][project["name"]] = None
        
        return results
    
    def check_wallet_points(self, wallet_address: str, project: Dict) -> Optional[Dict]:
        """
        检查单个钱包在某个项目的积分
        
        Args:
            wallet_address: 钱包地址
            project: 项目配置字典
        
        Returns:
            积分信息字典，包含YT余额、积分等
        """
        try:
            project_name = project.get("name", "unknown")
            yt_address = project.get("yt_address", self.pendle_client.yt_address)
            
            if not yt_address:
                self.logger.warning(f"项目 {project_name} 未配置YT地址")
                return None
            
            # 获取YT余额
            yt_balance = self._get_yt_balance(wallet_address, yt_address)
            
            # 获取积分（如果有积分合约）
            points = self._get_points_from_contract(wallet_address, project)
            
            result = {
                "wallet_address": wallet_address,
                "project_name": project_name,
                "yt_balance": yt_balance,
                "points": points,
                "timestamp": get_current_time_str(),
                "snapshot_time": None  # 快照时间需要从项目方获取或推断
            }
            
            # 记录到文件
            self._record_point_data(result)
            
            return result
            
        except Exception as e:
            self.logger.error(f"检查钱包积分时出错: {e}")
            return None
    
    def _get_yt_balance(self, address: str, yt_address: str) -> float:
        """获取YT余额"""
        try:
            erc20_abi = [
                {
                    "constant": True,
                    "inputs": [{"name": "_owner", "type": "address"}],
                    "name": "balanceOf",
                    "outputs": [{"name": "balance", "type": "uint256"}],
                    "type": "function"
                },
                {
                    "constant": True,
                    "inputs": [],
                    "name": "decimals",
                    "outputs": [{"name": "", "type": "uint8"}],
                    "type": "function"
                }
            ]
            
            yt_contract = self.w3.eth.contract(
                address=Web3.to_checksum_address(yt_address),
                abi=erc20_abi
            )
            
            balance = yt_contract.functions.balanceOf(address).call()
            decimals = yt_contract.functions.decimals().call()
            
            return balance / (10 ** decimals)
            
        except Exception as e:
            self.logger.error(f"获取YT余额时出错: {e}")
            return 0.0
    
    def _get_points_from_contract(self, wallet_address: str, project: Dict) -> Optional[float]:
        """
        从积分合约获取积分
        
        Args:
            wallet_address: 钱包地址
            project: 项目配置
        
        Returns:
            积分数量
        """
        point_contract_address = project.get("point_contract_address")
        if not point_contract_address:
            return None
        
        try:
            # 尝试加载积分合约ABI
            point_abi_path = project.get("point_abi_path")
            if point_abi_path and Path(point_abi_path).exists():
                with open(point_abi_path, "r") as f:
                    point_abi = json.load(f)
            else:
                # 使用标准积分查询ABI（需要根据实际合约调整）
                point_abi = [
                    {
                        "constant": True,
                        "inputs": [{"name": "user", "type": "address"}],
                        "name": "balanceOf",
                        "outputs": [{"name": "", "type": "uint256"}],
                        "type": "function"
                    }
                ]
            
            point_contract = self.w3.eth.contract(
                address=Web3.to_checksum_address(point_contract_address),
                abi=point_abi
            )
            
            # 调用balanceOf或类似函数获取积分
            points = point_contract.functions.balanceOf(wallet_address).call()
            return points / 1e18  # 根据实际精度调整
            
        except Exception as e:
            self.logger.warning(f"从积分合约获取积分失败: {e}")
            return None
    
    def take_snapshot(self, project_name: Optional[str] = None):
        """
        对所有钱包进行快照（记录YT持仓）
        
        Args:
            project_name: 项目名称（None表示所有项目）
        """
        self.logger.info(f"开始快照: {project_name or '所有项目'}")
        
        wallets = self.wallet_manager.get_all_wallet_addresses()
        
        projects_to_snapshot = self.projects
        if project_name:
            projects_to_snapshot = [p for p in self.projects if p.get("name") == project_name]
        
        timestamp = get_current_time_str()
        
        for project in projects_to_snapshot:
            project_name = project.get("name", "unknown")
            yt_address = project.get("yt_address", self.pendle_client.yt_address)
            snapshot_type = project.get("snapshot_type", "daily")
            
            if not yt_address:
                continue
            
            for wallet_address in wallets:
                try:
                    yt_balance = self._get_yt_balance(wallet_address, yt_address)
                    
                    # 记录快照
                    with open(self.yt_snapshot_file, "a", newline="", encoding="utf-8") as f:
                        writer = csv.writer(f)
                        writer.writerow([
                            timestamp,
                            project_name,
                            wallet_address,
                            yt_balance,
                            snapshot_type
                        ])
                    
                except Exception as e:
                    self.logger.error(f"快照钱包 {wallet_address} 时出错: {e}")
        
        self.logger.info("快照完成")
    
    def _record_point_data(self, point_data: Dict):
        """记录积分数据到CSV文件"""
        try:
            with open(self.point_history_file, "a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow([
                    point_data.get("timestamp", get_current_time_str()),
                    point_data.get("project_name", ""),
                    point_data.get("wallet_address", ""),
                    point_data.get("yt_balance", 0),
                    point_data.get("points", ""),
                    point_data.get("snapshot_time", "")
                ])
        except Exception as e:
            self.logger.error(f"记录积分数据时出错: {e}")
    
    def analyze_snapshot_results(self, project_name: str, snapshot_date: str) -> Dict:
        """
        分析快照结果，找出获得积分的钱包
        
        Args:
            project_name: 项目名称
            snapshot_date: 快照日期（YYYY-MM-DD格式）
        
        Returns:
            分析结果字典
        """
        try:
            # 从快照文件中读取数据
            snapshot_data = []
            with open(self.yt_snapshot_file, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    if row.get("project_name") == project_name and row.get("timestamp", "").startswith(snapshot_date):
                        snapshot_data.append(row)
            
            # 找出有YT余额的钱包
            wallets_with_yt = []
            for row in snapshot_data:
                yt_balance = float(row.get("yt_balance", 0))
                if yt_balance > 0:
                    wallets_with_yt.append({
                        "wallet": row.get("wallet_address"),
                        "yt_balance": yt_balance,
                        "timestamp": row.get("timestamp")
                    })
            
            # 按YT余额排序
            wallets_with_yt.sort(key=lambda x: x["yt_balance"], reverse=True)
            
            return {
                "project_name": project_name,
                "snapshot_date": snapshot_date,
                "total_wallets": len(snapshot_data),
                "wallets_with_yt": len(wallets_with_yt),
                "top_wallets": wallets_with_yt[:10],  # 前10个
                "analysis_time": get_current_time_str()
            }
            
        except Exception as e:
            self.logger.error(f"分析快照结果时出错: {e}")
            return {}

