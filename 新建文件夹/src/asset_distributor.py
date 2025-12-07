"""
资产分发模块
负责从主钱包分发资产和gas到子钱包
"""
import logging
from typing import List, Dict, Optional
from web3 import Web3
from web3.contract import Contract
from eth_account.signers.local import LocalAccount
from src.utils import eth_to_wei, wei_to_eth, validate_address


class AssetDistributor:
    """资产分发器"""
    
    def __init__(self, w3: Web3, config: Dict, wallet_manager):
        """
        初始化资产分发器
        
        Args:
            w3: Web3实例
            config: 配置字典
            wallet_manager: 钱包管理器实例
        """
        self.w3 = w3
        self.config = config
        self.wallet_manager = wallet_manager
        self.logger = logging.getLogger(__name__)
        
        self.distribution_config = config.get("distribution", {})
        self.asset_config = config.get("assets", {})
        
        # 获取主钱包
        self.master_wallet = wallet_manager.get_master_wallet()
        if not self.master_wallet:
            raise ValueError("主钱包未配置，无法进行资产分发")
        
    def distribute_initial_assets(self) -> Dict[str, bool]:
        """
        初始化分发资产到所有子钱包
        
        Returns:
            分发结果字典 {address: success}
        """
        self.logger.info("开始初始化资产分发...")
        
        sub_wallets = self.wallet_manager.get_sub_wallets()
        results = {}
        
        underlying_amount = float(self.distribution_config.get("initial_underlying_amount", "0.1"))
        gas_amount = float(self.distribution_config.get("initial_gas_amount", "0.01"))
        
        for wallet in sub_wallets:
            try:
                # 分发底层资产
                if self.asset_config.get("underlying_token_address"):
                    underlying_success = self._distribute_token(
                        wallet.address,
                        self.asset_config["underlying_token_address"],
                        underlying_amount
                    )
                else:
                    underlying_success = True  # 如果没有配置底层资产，跳过
                
                # 分发ETH作为gas费
                gas_success = self._distribute_eth(wallet.address, gas_amount)
                
                results[wallet.address] = underlying_success and gas_success
                
                if results[wallet.address]:
                    self.logger.info(f"成功分发资产到 {wallet.address}")
                else:
                    self.logger.warning(f"分发资产到 {wallet.address} 失败")
                    
            except Exception as e:
                self.logger.error(f"分发资产到 {wallet.address} 时出错: {e}")
                results[wallet.address] = False
        
        success_count = sum(1 for v in results.values() if v)
        self.logger.info(f"资产分发完成: {success_count}/{len(results)} 成功")
        
        return results
    
    def distribute_to_wallet(self, address: str, underlying_amount: Optional[float] = None, 
                            gas_amount: Optional[float] = None) -> bool:
        """
        分发资产到指定钱包
        
        Args:
            address: 目标钱包地址
            underlying_amount: 底层资产数量（None则使用默认值）
            gas_amount: ETH数量（None则使用默认值）
        
        Returns:
            是否成功
        """
        if not validate_address(address):
            self.logger.error(f"无效的钱包地址: {address}")
            return False
        
        try:
            success = True
            
            # 分发底层资产
            if underlying_amount is not None or self.asset_config.get("underlying_token_address"):
                amount = underlying_amount or float(self.distribution_config.get("initial_underlying_amount", "0.1"))
                if self.asset_config.get("underlying_token_address"):
                    token_success = self._distribute_token(
                        address,
                        self.asset_config["underlying_token_address"],
                        amount
                    )
                    success = success and token_success
            
            # 分发ETH
            if gas_amount is not None:
                eth_success = self._distribute_eth(address, gas_amount)
                success = success and eth_success
            
            return success
            
        except Exception as e:
            self.logger.error(f"分发资产到 {address} 时出错: {e}")
            return False
    
    def _distribute_eth(self, to_address: str, amount_eth: float) -> bool:
        """
        分发ETH到指定地址
        
        Args:
            to_address: 接收地址
            amount_eth: ETH数量
        
        Returns:
            是否成功
        """
        try:
            amount_wei = eth_to_wei(amount_eth)
            
            # 检查主钱包余额
            master_balance = self.w3.eth.get_balance(self.master_wallet.address)
            if master_balance < amount_wei:
                self.logger.error(f"主钱包余额不足: {wei_to_eth(master_balance)} ETH < {amount_eth} ETH")
                return False
            
            # 构建交易
            nonce = self.w3.eth.get_transaction_count(self.master_wallet.address)
            gas_price = self.w3.eth.gas_price
            
            transaction = {
                'to': to_address,
                'value': amount_wei,
                'gas': 21000,
                'gasPrice': gas_price,
                'nonce': nonce,
                'chainId': self.w3.eth.chain_id
            }
            
            # 估算gas（如果可能）
            try:
                estimated_gas = self.w3.eth.estimate_gas(transaction)
                transaction['gas'] = estimated_gas
            except Exception as e:
                self.logger.debug(f"Gas估算失败，使用默认值: {e}")
            
            # 签名交易
            signed_txn = self.master_wallet.sign_transaction(transaction)
            
            # 发送交易
            tx_hash = self.w3.eth.send_raw_transaction(signed_txn.rawTransaction)
            
            self.logger.info(f"ETH分发交易已发送: {tx_hash.hex()}")
            
            # 等待交易确认
            receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash, timeout=300)
            
            if receipt.status == 1:
                self.logger.info(f"ETH分发成功: {tx_hash.hex()}")
                return True
            else:
                self.logger.error(f"ETH分发交易失败: {tx_hash.hex()}")
                return False
                
        except Exception as e:
            self.logger.error(f"分发ETH时出错: {e}")
            return False
    
    def _distribute_token(self, to_address: str, token_address: str, amount: float) -> bool:
        """
        分发ERC20代币到指定地址
        
        Args:
            to_address: 接收地址
            token_address: 代币合约地址
            amount: 代币数量
        
        Returns:
            是否成功
        """
        try:
            # ERC20标准转账ABI（简化版，只包含transfer函数）
            erc20_abi = [
                {
                    "constant": False,
                    "inputs": [
                        {"name": "_to", "type": "address"},
                        {"name": "_value", "type": "uint256"}
                    ],
                    "name": "transfer",
                    "outputs": [{"name": "", "type": "bool"}],
                    "type": "function"
                },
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
            
            token_contract = self.w3.eth.contract(
                address=Web3.to_checksum_address(token_address),
                abi=erc20_abi
            )
            
            # 获取代币精度
            decimals = token_contract.functions.decimals().call()
            amount_wei = int(amount * (10 ** decimals))
            
            # 检查主钱包余额
            master_balance = token_contract.functions.balanceOf(self.master_wallet.address).call()
            if master_balance < amount_wei:
                self.logger.error(f"主钱包代币余额不足")
                return False
            
            # 构建交易
            nonce = self.w3.eth.get_transaction_count(self.master_wallet.address)
            gas_price = self.w3.eth.gas_price
            
            transaction = token_contract.functions.transfer(
                Web3.to_checksum_address(to_address),
                amount_wei
            ).build_transaction({
                'from': self.master_wallet.address,
                'gas': self.distribution_config.get("gas_limit", 100000),
                'gasPrice': gas_price,
                'nonce': nonce,
                'chainId': self.w3.eth.chain_id
            })
            
            # 估算gas
            try:
                estimated_gas = self.w3.eth.estimate_gas(transaction)
                transaction['gas'] = estimated_gas
            except Exception as e:
                self.logger.warning(f"Gas估算失败，使用默认值: {e}")
            
            # 签名交易
            signed_txn = self.master_wallet.sign_transaction(transaction)
            
            # 发送交易
            tx_hash = self.w3.eth.send_raw_transaction(signed_txn.rawTransaction)
            
            self.logger.info(f"代币分发交易已发送: {tx_hash.hex()}")
            
            # 等待交易确认
            receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash, timeout=300)
            
            if receipt.status == 1:
                self.logger.info(f"代币分发成功: {tx_hash.hex()}")
                return True
            else:
                self.logger.error(f"代币分发交易失败: {tx_hash.hex()}")
                return False
                
        except Exception as e:
            self.logger.error(f"分发代币时出错: {e}")
            return False
    
    def check_wallet_balance(self, address: str) -> Dict[str, float]:
        """
        检查钱包余额
        
        Args:
            address: 钱包地址
        
        Returns:
            余额字典 {"eth": ..., "token": ...}
        """
        try:
            # ETH余额
            eth_balance = self.w3.eth.get_balance(address)
            eth_balance_float = wei_to_eth(eth_balance)
            
            result = {"eth": eth_balance_float}
            
            # 代币余额（如果有配置）
            if self.asset_config.get("underlying_token_address"):
                token_address = self.asset_config["underlying_token_address"]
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
                
                token_contract = self.w3.eth.contract(
                    address=Web3.to_checksum_address(token_address),
                    abi=erc20_abi
                )
                
                token_balance = token_contract.functions.balanceOf(address).call()
                decimals = token_contract.functions.decimals().call()
                token_balance_float = token_balance / (10 ** decimals)
                
                result["token"] = token_balance_float
            
            return result
            
        except Exception as e:
            self.logger.error(f"检查钱包余额时出错: {e}")
            return {"eth": 0.0, "token": 0.0}

