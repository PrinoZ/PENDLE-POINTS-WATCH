# 快速开始指南

## 前置要求

- Python 3.8+
- pip
- 一个以太坊钱包（作为主钱包）

## 5分钟快速开始

### 步骤1: 克隆/下载项目

```bash
# 如果从Git仓库克隆
git clone <repository-url>
cd pendle-yt-bot

# 或者直接下载并解压项目文件
```

### 步骤2: 安装依赖

```bash
pip install -r requirements.txt
```

### 步骤3: 配置主钱包

创建 `.env` 文件：

```bash
cp .env.example .env
```

编辑 `.env` 文件，添加你的主钱包私钥：

```
MASTER_PRIVATE_KEY=0x你的私钥
```

### 步骤4: 配置机器人

复制配置文件：

```bash
cp config/config.yaml.example config/config.yaml
```

编辑 `config/config.yaml`，至少需要配置：

1. **网络配置**（RPC节点）
2. **Pendle Router地址**（根据你的网络）
3. **YT代币地址**（你要购买的YT）
4. **底层资产地址**（用于购买YT的代币）

### 步骤5: 运行机器人

```bash
python main.py
```

首次运行时会：
1. 生成24个子钱包
2. 询问是否分发资产

输入 `y` 分发资产，然后机器人将开始运行。

## 配置示例

### 以太坊主网配置

```yaml
network:
  name: "ethereum"
  rpc_url: "https://eth.llamarpc.com"
  chain_id: 1

pendle:
  router_address: "0x00000000005BBB0EF59571E58418F9a4357b68A0"
```

### Arbitrum配置

```yaml
network:
  name: "arbitrum"
  rpc_url: "https://arb1.arbitrum.io/rpc"
  chain_id: 42161

pendle:
  router_address: "0x00000000005BBB0EF59571E58418F9a4357b68A0"  # 需要更新为Arbitrum的Router地址
```

## 常见问题

### Q: 如何找到Pendle市场地址？

A: 
1. 访问 [Pendle官网](https://www.pendle.finance/)
2. 找到你要交易的资产
3. 点击进入详情页
4. 查看市场地址（通常在URL或页面信息中）

### Q: 如何获取RPC节点？

A: 
- 免费公共节点：可以使用 [LlamaNodes](https://llamanodes.com/), [Alchemy](https://www.alchemy.com/), [Infura](https://www.infura.io/) 等
- 私有节点：如果你有运行自己的节点

### Q: 需要多少资金？

A: 
- 每个子钱包需要：
  - 底层资产：根据你的购买金额配置（默认0.1）
  - ETH作为gas：根据网络不同（以太坊需要更多，L2需要较少）
- 总资金 = (底层资产金额 + gas金额) × 钱包数量

例如：24个钱包，每个0.1 ETH + 0.01 ETH = 2.64 ETH

### Q: 如何查看日志？

A: 
```bash
# 实时查看
tail -f logs/bot.log

# 查看最后100行
tail -n 100 logs/bot.log
```

### Q: 如何停止机器人？

A: 按 `Ctrl+C` 即可安全停止

## 下一步

- 查看 [USAGE.md](USAGE.md) 了解详细功能
- 查看 [README.md](README.md) 了解项目架构
- 根据需要调整配置参数

## 安全提醒

⚠️ **重要**：
- 不要将 `.env` 文件提交到Git
- 私钥安全至关重要，请妥善保管
- 建议先在测试网测试
- 从小额开始，逐步增加

## 获取帮助

如果遇到问题：
1. 检查日志文件
2. 查看配置文件是否正确
3. 确认网络连接
4. 检查钱包余额

