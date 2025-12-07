"""
Pendle协议客户端
负责与Pendle协议交互，购买YT代币
"""
import logging
from typing import Dict, Optional, Tuple
from web3 import Web3
from web3.contract import Contract
from eth_account.signers.local import LocalAccount
from src.utils import eth_to_wei, wei_to_eth, validate_address
import json
from pathlib import Path


class PendleClient:
    """Pendle协议客户端"""
    
    # Pendle Router标准ABI（简化版，关键函数）
    ROUTER_ABI = [
        {
            "inputs": [
                {"internalType": "address", "name": "receiver", "type": "address"},
                {"internalType": "address", "name": "market", "type": "address"},
                {"internalType": "uint256", "name": "exactSyIn", "type": "uint256"},
                {"internalType": "uint256", "name": "minYtOut", "type": "uint256"},
                {"internalType": "bytes", "name": "data", "type": "bytes"}
            ],
            "name": "swapExactSyForYt",
            "outputs": [
                {"internalType": "uint256", "name": "netYtOut", "type": "uint256"},
                {"internalType": "uint256", "name": "netSyFee", "type": "uint256"}
            ],
            "stateMutability": "nonpayable",
            "type": "function"
        },
        {
            "inputs": [
                {"internalType": "address", "name": "receiver", "type": "address"},
                {"internalType": "address", "name": "market", "type": "address"},
                {"internalType": "uint256", "name": "exactTokenIn", "type": "uint256"},
                {"internalType": "uint256", "name": "minYtOut", "type": "uint256"},
                {"internalType": "bytes", "name": "data", "type": "bytes"}
            ],
            "name": "swapExactTokenForYt",
            "outputs": [
                {"internalType": "uint256", "name": "netYtOut", "type": "uint256"},
                {"internalType": "uint256", "name": "netSyFee", "type": "uint256"}
            ],
            "stateMutability": "nonpayable",
            "type": "function"
        },
        {
            "inputs": [
                {"internalType": "address", "name": "receiver", "type": "address"},
                {"internalType": "address", "name": "market", "type": "address"},
                {"internalType": "uint256", "name": "exactSyIn", "type": "uint256"},
                {"internalType": "uint256", "name": "minPtOut", "type": "uint256"},
                {"internalType": "bytes", "name": "data", "type": "bytes"}
            ],
            "name": "swapExactSyForPt",
            "outputs": [
                {"internalType": "uint256", "name": "netPtOut", "type": "uint256"},
                {"internalType": "uint256", "name": "netSyFee", "type": "uint256"}
            ],
            "stateMutability": "nonpayable",
            "type": "function"
        }
    ]
    
    def __init__(self, w3: Web3, config: Dict):
        """
        初始化Pendle客户端
        
        Args:
            w3: Web3实例
            config: 配置字典
        """
        self.w3 = w3
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        pendle_config = config.get("pendle", {})
        asset_config = config.get("assets", {})
        
        # Router地址
        router_address = pendle_config.get("router_address", "")
        if not router_address or not validate_address(router_address):
            raise ValueError("Pendle Router地址未配置或无效")
        
        self.router_address = Web3.to_checksum_address(router_address)
        
        # 加载Router ABI
        router_abi_path = pendle_config.get("router_abi_path")
        if router_abi_path and Path(router_abi_path).exists():
            with open(router_abi_path, "r") as f:
                self.router_abi = json.load(f)
        else:
            self.router_abi = self.ROUTER_ABI
        
        # 初始化Router合约
        self.router_contract = self.w3.eth.contract(
            address=self.router_address,
            abi=self.router_abi
        )
        
        # YT代币地址
        self.yt_address = asset_config.get("yt_token_address", "")
        if self.yt_address:
            self.yt_address = Web3.to_checksum_address(self.yt_address)
        
        # 底层资产地址
        self.underlying_address = asset_config.get("underlying_token_address", "")
        if self.underlying_address:
            self.underlying_address = Web3.to_checksum_address(self.underlying_address)
        
        # 购买金额范围
        self.min_purchase = float(asset_config.get("min_purchase_amount", "0.001"))
        self.max_purchase = float(asset_config.get("max_purchase_amount", "0.01"))
        
    def buy_yt_with_token(self, wallet: LocalAccount, amount: float, 
                         market_address: Optional[str] = None,
                         min_yt_out: Optional[int] = None,
                         slippage: float = 0.05) -> Optional[str]:
        """
        使用底层资产购买YT
        
        Args:
            wallet: 购买者钱包
            amount: 底层资产数量
            market_address: 市场地址（可选，如果未提供则从配置获取）
            min_yt_out: 最小YT输出数量（可选，如果未提供则自动计算）
            slippage: 滑点容忍度（默认5%）
        
        Returns:
            交易哈希，如果失败则返回None
        """
        try:
            if not market_address:
                # 需要从配置或自动查找market地址
                # 这里简化处理，实际应该查询Pendle市场
                raise ValueError("市场地址未提供，需要配置market_address")
            
            market_address = Web3.to_checksum_address(market_address)
            
            # 获取底层资产合约信息
            if not self.underlying_address:
                raise ValueError("底层资产地址未配置")
            
            # 获取代币精度
            erc20_abi = [
                {
                    "constant": True,
                    "inputs": [],
                    "name": "decimals",
                    "outputs": [{"name": "", "type": "uint8"}],
                    "type": "function"
                },
                {
                    "constant": False,
                    "inputs": [
                        {"name": "_spender", "type": "address"},
                        {"name": "_value", "type": "uint256"}
                    ],
                    "name": "approve",
                    "outputs": [{"name": "", "type": "bool"}],
                    "type": "function"
                },
                {
                    "constant": True,
                    "inputs": [
                        {"name": "_owner", "type": "address"},
                        {"name": "_spender", "type": "address"}
                    ],
                    "name": "allowance",
                    "outputs": [{"name": "", "type": "uint256"}],
                    "type": "function"
                }
            ]
            
            token_contract = self.w3.eth.contract(
                address=self.underlying_address,
                abi=erc20_abi
            )
            
            decimals = token_contract.functions.decimals().call()
            amount_wei = int(amount * (10 ** decimals))
            
            # 检查余额
            balance = token_contract.functions.balanceOf(wallet.address).call()
            if balance < amount_wei:
                self.logger.error(f"钱包余额不足: {wallet.address}")
                return None
            
            # 检查授权
            allowance = token_contract.functions.allowance(
                wallet.address,
                self.router_address
            ).call()
            
            if allowance < amount_wei:
                # 需要授权
                self.logger.info(f"授权代币给Router: {wallet.address}")
                approve_tx = token_contract.functions.approve(
                    self.router_address,
                    2**256 - 1  # 最大授权
                ).build_transaction({
                    'from': wallet.address,
                    'gas': 100000,
                    'gasPrice': self.w3.eth.gas_price,
                    'nonce': self.w3.eth.get_transaction_count(wallet.address),
                    'chainId': self.w3.eth.chain_id
                })
                
                signed_approve = wallet.sign_transaction(approve_tx)
                approve_hash = self.w3.eth.send_raw_transaction(signed_approve.rawTransaction)
                self.w3.eth.wait_for_transaction_receipt(approve_hash, timeout=300)
                self.logger.info(f"授权交易成功: {approve_hash.hex()}")
            
            # 计算最小输出（如果未提供）
            if min_yt_out is None:
                # 这里应该查询当前汇率，简化处理使用估算值
                # 实际应该调用Pendle的查询接口
                min_yt_out = 0  # 临时值，实际应该计算
            
            # 构建购买交易
            nonce = self.w3.eth.get_transaction_count(wallet.address)
            gas_price = self.w3.eth.gas_price
            
            # 使用swapExactTokenForYt函数
            transaction = self.router_contract.functions.swapExactTokenForYt(
                wallet.address,  # receiver
                market_address,  # market
                amount_wei,  # exactTokenIn
                min_yt_out,  # minYtOut
                b''  # data
            ).build_transaction({
                'from': wallet.address,
                'gas': 500000,
                'gasPrice': gas_price,
                'nonce': nonce,
                'chainId': self.w3.eth.chain_id
            })
            
            # 估算gas
            try:
                estimated_gas = self.w3.eth.estimate_gas(transaction)
                transaction['gas'] = int(estimated_gas * 1.2)  # 增加20%缓冲
            except Exception as e:
                self.logger.warning(f"Gas估算失败: {e}")
            
            # 签名交易
            signed_txn = wallet.sign_transaction(transaction)
            
            # 发送交易
            tx_hash = self.w3.eth.send_raw_transaction(signed_txn.rawTransaction)
            
            self.logger.info(f"YT购买交易已发送: {tx_hash.hex()} from {wallet.address}")
            
            # 等待交易确认
            receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash, timeout=300)
            
            if receipt.status == 1:
                self.logger.info(f"YT购买成功: {tx_hash.hex()}")
                return tx_hash.hex()
            else:
                self.logger.error(f"YT购买交易失败: {tx_hash.hex()}")
                return None
                
        except Exception as e:
            self.logger.error(f"购买YT时出错: {e}")
            return None
    
    def get_yt_balance(self, address: str) -> float:
        """
        获取地址的YT余额
        
        Args:
            address: 钱包地址
        
        Returns:
            YT余额
        """
        try:
            if not self.yt_address:
                return 0.0
            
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
                address=self.yt_address,
                abi=erc20_abi
            )
            
            balance = yt_contract.functions.balanceOf(address).call()
            decimals = yt_contract.functions.decimals().call()
            
            return balance / (10 ** decimals)
            
        except Exception as e:
            self.logger.error(f"获取YT余额时出错: {e}")
            return 0.0
    
    def estimate_yt_output(self, token_amount: float, market_address: str) -> Optional[float]:
        """
        估算购买YT的输出数量
        
        Args:
            token_amount: 底层资产数量
            market_address: 市场地址
        
        Returns:
            估算的YT数量
        """
        # 这里应该调用Pendle的查询接口来估算
        # 简化处理，返回None表示需要手动查询
        self.logger.warning("YT输出估算功能未实现，需要使用Pendle SDK或API")
        return None

