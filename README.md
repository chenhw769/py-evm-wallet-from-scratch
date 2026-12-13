# py-evm-wallet-from-scratch

用 Python 学习以太坊地址推导、ECDSA 签名恢复，以及 Sepolia 测试网上一笔 EIP-1559 交易从构造到确认的过程。

## 安装与离线测试

在 VS Code 中打开含有本 README 和 `requirements.txt` 的目录。从这里运行以下命令。项目已在 Python 3.14 上验证。

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
```

`tests/test_crypto_pipeline.py` 用公开测试向量验证从私钥到地址的推导、签名恢复和消息篡改。想逐步查看中间结果，可以运行 `python -m pytest -s tests/test_crypto_pipeline.py`。离线测试和下面的预览均可在没有钱包、没有 RPC 连接的情况下运行。

## 只读查链

```sh
python probe.py
```

脚本默认连接公开的 Sepolia RPC，查询示例地址的余额、Nonce、最新区块高度和一笔水龙头交易。需要自定义节点时，将 `.env.example` 复制为项目根目录的 `.env`，填写 `SEPOLIA_RPC_URL`。如果已有 `.env`，直接在原文件中添加或修改该项。终端中已设置的同名环境变量优先。

## 预览与广播交易

```sh
python send_first_tx.py
```

默认只显示交易计划。从同一助记词的子账户 0 向子账户 1 转账 **0.001 Sepolia ETH**，附言为 `Hello Web3 from Python!`。

需要实际发送时，在本地 `.env` 填入专用于 Sepolia 的 `MNEMONIC`，并为子账户 0（`m/44'/60'/0'/0/0`）准备转账金额和 Gas。明确要发出交易后运行：

```sh
python send_first_tx.py --broadcast
```

脚本核对节点的链 ID，在本地签名，将已签名交易广播到 Sepolia，并打印交易哈希和回执结果。每次运行广播命令都会尝试发送一笔新交易。`.env` 已由 Git 忽略。

## 链上示例

早期版本完成的一笔带 UTF-8 附言的 EIP-1559 交易可在 [Sepolia Etherscan 查看](https://sepolia.etherscan.io/tx/0x20365ccc53baac9712a7b40c59a0233a9d45743014dd4615bb6bbc8f9bb62a00)。
