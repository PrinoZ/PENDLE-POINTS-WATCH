# 使用说明

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境

#### 2.1 复制配置文件

```bash
cp config/config.yaml.example config/config.yaml
cp .env.example .env
```

#### 2.2 配置主钱包私钥

编辑 `.env` 文件，设置你的主钱包私钥：

```
MASTER_PRIVATE_KEY=your_master_wallet_private_key_here
```

**⚠️ 重要安全提示：**
- 不要将私钥提交到版本控制系统
- 使用环境变量而不是配置文件存储私钥
- 确保 `.env` 文件在 `.gitignore` 中

#### 2.3 配置网络和Pendle参数

编辑 `config/config.yaml`：

```yaml
network:
  name: "ethereum"  # 或 "arbitrum", "optimism", "base" 等
  rpc_url: "https://eth.llamarpc.com"  # 你的RPC节点
  chain_id: 1

pendle:
  router_address: "0x00000000005BBB0EF59571E58418F9a4357b68A0"  # 根据网络更新

assets:
  yt_token_address: "0x..."  # YT代币地址
  underlying_token_address: "0x..."  # 底层资产地址
  min_purchase_amount: "0.001"
  max_purchase_amount: "0.01"
```

#### 2.4 配置项目信息

在 `config/config.yaml` 的 `projects` 部分配置要监控的项目：

```yaml
projects:
  - name: "project1"
    yt_address: "0x..."  # YT代币地址
    market_address: "0x..."  # 市场地址（用于购买）
    snapshot_type: "daily"  # daily 或 weekly
    snapshot_time: "00:00"  # UTC时间
    point_contract_address: "0x..."  # 积分合约地址（可选）
```

### 3. 获取Pendle市场地址

你需要找到对应的Pendle市场地址。可以通过以下方式：

1. 访问 [Pendle官网](https://www.pendle.finance/)
2. 找到你要交易的YT代币
3. 查看市场地址
4. 或者在配置中使用Pendle SDK查询

### 4. 运行机器人

#### 首次运行（生成钱包并分发资产）

```bash
python main.py
```

首次运行时会：
- 生成24个子钱包（或配置的数量）
- 询问是否分发资产到子钱包

#### 正常运行

```bash
python main.py
```

机器人会：
- 加载已生成的钱包
- 按照配置的时间表执行购买任务
- 在快照时间记录持仓
- 定期检查积分

## 功能说明

### 钱包管理

- 支持主钱包和多个子钱包
- 子钱包私钥加密存储
- 自动生成或加载钱包

### 资产分发

- 从主钱包自动分发底层资产到子钱包
- 自动分发ETH作为gas费
- 支持一键分发所有子钱包

### YT购买

- 使用Pendle官方路由接口
- 支持使用底层资产购买YT
- 自动处理代币授权
- 支持滑点保护

### 积分检测

- 记录YT持仓快照
- 检测积分变化
- 分析哪个钱包获得积分
- 支持每日/每周快照

### 任务调度

- 24小时分批购买
- 自动快照
- 定期积分检查
- 支持灵活的时间配置

## 日志和监控

### 查看日志

日志文件保存在 `logs/bot.log`：

```bash
tail -f logs/bot.log
```

### 查看数据

- 钱包信息：`data/wallets.json`（加密）
- 交易历史：`data/transactions.csv`
- 积分历史：`data/points.csv`
- YT快照：`data/yt_snapshots.csv`

### 分析快照结果

可以使用Python脚本分析快照数据：

```python
from src.point_detector import PointDetector
# ... 加载配置和初始化
result = point_detector.analyze_snapshot_results("project1", "2024-01-01")
print(result)
```

## 安全建议

1. **私钥安全**
   - 使用环境变量存储主钱包私钥
   - 不要将私钥提交到Git
   - 定期备份钱包文件（加密）

2. **资金管理**
   - 只在子钱包中放置必要的资金
   - 定期检查钱包余额
   - 设置合理的购买金额限制

3. **网络安全**
   - 使用可靠的RPC节点
   - 考虑使用私有节点
   - 监控gas价格

4. **测试**
   - 先在测试网测试
   - 小额测试后再扩大规模
   - 监控交易执行情况

## 故障排除

### 连接问题

如果无法连接到RPC节点：
- 检查网络配置
- 尝试其他RPC节点
- 检查防火墙设置

### 交易失败

如果交易失败：
- 检查钱包余额
- 检查gas设置
- 查看详细错误日志

### 购买失败

如果YT购买失败：
- 检查市场地址是否正确
- 检查代币授权
- 检查余额是否充足
- 检查滑点设置

## 高级配置

### 自定义购买时间

在 `config/config.yaml` 中修改 `purchase_strategy.purchase_times`：

```yaml
purchase_strategy:
  purchase_times:
    - "00:00"
    - "06:00"
    - "12:00"
    - "18:00"
```

### 自定义钱包分配

可以指定每个时间点分配多少个钱包：

```yaml
purchase_strategy:
  wallets_per_time: [2, 2, 2, 2]  # 每个时间点2个钱包
```

### 调整购买金额

```yaml
assets:
  min_purchase_amount: "0.0001"  # 最小购买金额
  max_purchase_amount: "0.005"   # 最大购买金额
```

## 支持

如有问题，请查看：
- 日志文件
- 配置文件
- 项目文档

## 免责声明

本工具仅供学习和研究使用。使用本工具进行交易的风险由使用者自行承担。请确保遵守相关法律法规。

