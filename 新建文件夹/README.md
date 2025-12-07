# Pendle YT 自动交易机器人

这是一个用于检测 Pendle YT 协议积分快照时间的自动化交易机器人。通过控制多个钱包在不同时间点购买同一个 YT 代币，来检测项目的积分快照时间和计算方式。

## 功能特性

- 🔐 多钱包管理（支持24+个子钱包）
- 💰 资产分发系统（从主钱包自动分发资产和gas）
- 📈 Pendle YT 购买（使用官方路由接口）
- 📊 积分检测系统（检测项目快照时间和积分计算）
- ⏰ 定时任务调度（24小时分批购买）
- 🎯 支持每日/每周快照检测
- 🔒 私钥加密存储
- 📝 完整的日志和数据记录

## 项目结构

```
pendle-yt-bot/
├── config/
│   ├── config.yaml          # 主配置文件
│   └── wallets.json         # 钱包配置（加密存储）
├── src/
│   ├── wallet_manager.py    # 钱包管理系统
│   ├── asset_distributor.py # 资产分发器
│   ├── pendle_client.py     # Pendle协议交互
│   ├── point_detector.py    # 积分检测系统
│   ├── scheduler.py         # 任务调度器
│   └── utils.py             # 工具函数
├── logs/                    # 日志文件
├── data/                    # 数据存储
├── requirements.txt         # 依赖包
└── main.py                  # 主程序入口
```

## 安装

```bash
pip install -r requirements.txt
```

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境

```bash
# 复制配置文件
cp config/config.yaml.example config/config.yaml
cp .env.example .env

# 编辑 .env 文件，添加主钱包私钥
# 编辑 config/config.yaml，配置网络、YT地址等信息
```

### 3. 运行

```bash
python main.py
```

详细使用说明请查看：
- [快速开始指南](QUICKSTART.md) - 5分钟快速上手
- [使用说明](USAGE.md) - 详细功能说明
- [项目结构](PROJECT_STRUCTURE.md) - 代码架构说明

## 核心功能

### 多钱包管理
- 自动生成24+个子钱包
- 私钥加密存储
- 支持主钱包和子钱包管理

### 资产分发
- 一键从主钱包分发资产到所有子钱包
- 自动分发ETH作为gas费
- 支持ERC20代币分发

### YT购买
- 使用Pendle官方路由接口
- 24小时分批小额购买
- 自动处理代币授权和交易确认

### 积分检测
- 自动记录YT持仓快照
- 检测积分变化
- 分析哪个钱包获得积分
- 支持每日/每周快照

## 配置说明

主要配置项：

- **网络配置**：RPC节点、链ID
- **Pendle配置**：Router地址、市场地址
- **资产配置**：YT地址、底层资产地址
- **项目配置**：快照时间、积分合约
- **购买策略**：购买时间点、钱包分配

详细配置说明请查看 [USAGE.md](USAGE.md)

## 安全提醒

⚠️ **重要安全提示**：

1. **私钥安全**
   - 主钱包私钥存储在 `.env` 文件中，不要提交到Git
   - 子钱包私钥加密存储在 `data/wallets.json`
   - 妥善保管 `.env` 和钱包文件

2. **资金安全**
   - 建议先在测试网测试
   - 从小额开始，逐步增加
   - 定期检查钱包余额

3. **网络安全**
   - 使用可靠的RPC节点
   - 监控gas价格
   - 注意交易确认时间

## 项目结构

```
pendle-yt-bot/
├── config/              # 配置文件
├── src/                 # 源代码
├── abis/                # 合约ABI
├── data/                # 数据存储
├── logs/                # 日志文件
└── main.py              # 主程序
```

详细结构说明请查看 [PROJECT_STRUCTURE.md](PROJECT_STRUCTURE.md)

## 工作流程

1. **初始化**：生成/加载钱包，配置各个模块
2. **分发资产**：从主钱包分发资产到子钱包
3. **设置任务**：配置购买时间表和快照任务
4. **运行循环**：
   - 按时间表分批购买YT
   - 在快照时间记录持仓
   - 定期检查积分变化
   - 分析哪个钱包获得积分

## 注意事项

1. 需要配置正确的Pendle市场地址
2. 确保主钱包有足够的资金
3. 注意网络gas费用
4. 快照时间需要根据项目实际情况调整
5. 积分检测可能需要项目方提供积分合约地址

## 常见问题

- **如何找到Pendle市场地址？** 查看 [QUICKSTART.md](QUICKSTART.md)
- **需要多少资金？** 查看 [USAGE.md](USAGE.md) 的资金配置部分
- **如何查看日志？** 日志保存在 `logs/bot.log`

## 许可证

MIT License

## 免责声明

本工具仅供学习和研究使用。使用本工具进行交易的风险由使用者自行承担。请确保遵守相关法律法规。

