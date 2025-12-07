"""
钱包管理模块
负责创建、管理和操作多个钱包
"""
import json
import logging
import os
from pathlib import Path
from typing import List, Dict, Optional
from eth_account import Account
from eth_account.signers.local import LocalAccount
from cryptography.fernet import Fernet
import secrets


class WalletManager:
    """钱包管理器"""
    
    def __init__(self, config: Dict):
        """
        初始化钱包管理器
        
        Args:
            config: 配置字典，包含钱包相关配置
        """
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.wallet_config = config.get("wallet", {})
        self.data_config = config.get("data", {})
        
        # 钱包数量
        self.wallet_count = self.wallet_config.get("wallet_count", 24)
        
        # 钱包文件路径
        wallet_file = self.data_config.get("wallet_file", "data/wallets.json")
        self.wallet_file_path = Path(wallet_file)
        
        # 确保数据目录存在
        self.wallet_file_path.parent.mkdir(parents=True, exist_ok=True)
        
        # 主钱包私钥（从环境变量或配置获取）
        self.master_private_key = self._get_master_private_key()
        
        # 钱包列表
        self.wallets: List[LocalAccount] = []
        self.wallet_info: List[Dict] = []
        
        # 加密密钥
        self.encryption_key = self._get_or_create_encryption_key()
        
    def _get_master_private_key(self) -> Optional[str]:
        """获取主钱包私钥"""
        from dotenv import load_dotenv
        
        load_dotenv()
        
        # 优先从环境变量获取
        private_key = os.getenv("MASTER_PRIVATE_KEY")
        if private_key:
            return private_key
        
        # 从配置文件获取
        config_key = self.wallet_config.get("master_private_key", "")
        if config_key:
            return config_key
        
        return None
    
    def _get_or_create_encryption_key(self) -> bytes:
        """获取或创建加密密钥"""
        key_file = Path("data/.encryption_key")
        
        if key_file.exists():
            with open(key_file, "rb") as f:
                return f.read()
        else:
            key = Fernet.generate_key()
            key_file.parent.mkdir(parents=True, exist_ok=True)
            with open(key_file, "wb") as f:
                f.write(key)
            # 设置文件权限（Unix系统）
            if hasattr(os, 'chmod'):
                os.chmod(key_file, 0o600)
            return key
    
    def _encrypt_private_key(self, private_key: str) -> str:
        """加密私钥"""
        fernet = Fernet(self.encryption_key)
        return fernet.encrypt(private_key.encode()).decode()
    
    def _decrypt_private_key(self, encrypted_key: str) -> str:
        """解密私钥"""
        fernet = Fernet(self.encryption_key)
        return fernet.decrypt(encrypted_key.encode()).decode()
    
    def generate_wallets(self) -> List[LocalAccount]:
        """
        生成所有子钱包
        
        Returns:
            钱包账户列表
        """
        if self.wallet_file_path.exists():
            self.logger.info("检测到已存在的钱包文件，正在加载...")
            return self.load_wallets()
        
        self.logger.info(f"正在生成 {self.wallet_count} 个子钱包...")
        
        wallets = []
        wallet_info = []
        
        # 如果有主钱包私钥，使用确定性派生
        if self.master_private_key:
            wallets.append(Account.from_key(self.master_private_key))
            wallet_info.append({
                "index": 0,
                "address": wallets[0].address,
                "is_master": True
            })
            
            # 从主钱包派生子钱包（简化版本，实际应该使用BIP44）
            master_account = Account.from_key(self.master_private_key)
            for i in range(1, self.wallet_count + 1):
                # 注意：这里使用简化的派生方式，生产环境应使用BIP44标准
                # 为了安全，我们使用随机生成的方式
                private_key = secrets.token_hex(32)
                account = Account.from_key(private_key)
                wallets.append(account)
                wallet_info.append({
                    "index": i,
                    "address": account.address,
                    "is_master": False,
                    "encrypted_private_key": self._encrypt_private_key(private_key)
                })
        else:
            # 完全随机生成钱包
            for i in range(self.wallet_count):
                private_key = secrets.token_hex(32)
                account = Account.from_key(private_key)
                wallets.append(account)
                wallet_info.append({
                    "index": i,
                    "address": account.address,
                    "is_master": False,
                    "encrypted_private_key": self._encrypt_private_key(private_key)
                })
        
        # 保存钱包信息
        self._save_wallets(wallet_info)
        
        self.wallets = wallets
        self.wallet_info = wallet_info
        
        self.logger.info(f"成功生成 {len(wallets)} 个钱包")
        return wallets
    
    def load_wallets(self) -> List[LocalAccount]:
        """
        从文件加载钱包
        
        Returns:
            钱包账户列表
        """
        if not self.wallet_file_path.exists():
            raise FileNotFoundError("钱包文件不存在，请先生成钱包")
        
        with open(self.wallet_file_path, "r", encoding="utf-8") as f:
            wallet_data = json.load(f)
        
        wallets = []
        wallet_info = []
        
        for wallet_item in wallet_data.get("wallets", []):
            if wallet_item.get("is_master", False):
                if self.master_private_key:
                    account = Account.from_key(self.master_private_key)
                else:
                    continue  # 跳过主钱包如果没有私钥
            else:
                encrypted_key = wallet_item.get("encrypted_private_key")
                if not encrypted_key:
                    continue
                private_key = self._decrypt_private_key(encrypted_key)
                account = Account.from_key(private_key)
            
            wallets.append(account)
            wallet_info.append(wallet_item)
        
        self.wallets = wallets
        self.wallet_info = wallet_info
        
        self.logger.info(f"成功加载 {len(wallets)} 个钱包")
        return wallets
    
    def _save_wallets(self, wallet_info: List[Dict]):
        """保存钱包信息到文件"""
        data = {
            "version": "1.0",
            "wallet_count": len(wallet_info),
            "wallets": wallet_info
        }
        
        with open(self.wallet_file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        
        # 设置文件权限（Unix系统）
        if hasattr(os, 'chmod'):
            os.chmod(self.wallet_file_path, 0o600)
    
    def get_wallet_by_index(self, index: int) -> Optional[LocalAccount]:
        """根据索引获取钱包"""
        if 0 <= index < len(self.wallets):
            return self.wallets[index]
        return None
    
    def get_wallet_by_address(self, address: str) -> Optional[LocalAccount]:
        """根据地址获取钱包"""
        for wallet in self.wallets:
            if wallet.address.lower() == address.lower():
                return wallet
        return None
    
    def get_master_wallet(self) -> Optional[LocalAccount]:
        """获取主钱包"""
        if self.master_private_key:
            return Account.from_key(self.master_private_key)
        return None
    
    def get_sub_wallets(self) -> List[LocalAccount]:
        """获取所有子钱包"""
        if self.master_private_key and self.wallets:
            return self.wallets[1:]  # 排除主钱包
        return self.wallets
    
    def get_all_wallet_addresses(self) -> List[str]:
        """获取所有钱包地址"""
        return [wallet.address for wallet in self.wallets]
    
    def get_wallet_info(self) -> List[Dict]:
        """获取所有钱包信息"""
        return self.wallet_info

