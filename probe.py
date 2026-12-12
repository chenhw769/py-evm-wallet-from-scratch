from web3 import Web3

# 连上 Sepolia 公共区块链节点（如果网络超时，可换成 https://1rpc.io/sepolia）
w3 = Web3(Web3.HTTPProvider("https://ethereum-sepolia-rpc.publicnode.com"))

my_addr = "0x484b829213579E1842485ae8464d047880286741"
tx_hash = "0xeafac72f40e13f2e5877d3d340077e429877d17e5ee66ddc21451dc4161ec78d"

# 1. 直接向链上全局字典查询你的余额（底层单位是整数 Wei）与当前 Nonce
balance_wei = w3.eth.get_balance(my_addr)
my_nonce = w3.eth.get_transaction_count(my_addr)

print(f"连接状态: {w3.is_connected()} | 当前最新区块高度: {w3.eth.block_number}")
print(f"我的余额: {balance_wei} Wei ({Web3.from_wei(balance_wei, 'ether')} ETH)")
print(f"我的 Nonce: {my_nonce}")

# 2. 直接拉取刚才水龙头给你的那笔原始交易字典
tx = w3.eth.get_transaction(tx_hash)
print(f"水龙头交易 Nonce: {tx['nonce']} | Input Data: {Web3.to_hex(tx['input'])}")