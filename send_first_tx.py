import os
from dotenv import load_dotenv
from eth_account import Account
from web3 import Web3

load_dotenv()
Account.enable_unaudited_hdwallet_features()

# 1. 纯离线数学推导：同一个助记词按序号 0 和 1 派生出两个独立子账户
mnemonic = os.environ["MNEMONIC"].strip()
acct_0 = Account.from_mnemonic(mnemonic, account_path="m/44'/60'/0'/0/0")
acct_1 = Account.from_mnemonic(mnemonic, account_path="m/44'/60'/0'/0/1")

print(f"离线推导 0 号地址: {acct_0.address}")
print(f"离线推导 1 号地址: {acct_1.address}")

# 2. 连接节点，把一句话编码成十六进制塞进 Input Data（不再是空的 0x！）
w3 = Web3(Web3.HTTPProvider("https://ethereum-sepolia-rpc.publicnode.com"))
payload_hex = Web3.to_hex(text="Hello Web3 from Python!")

nonce = w3.eth.get_transaction_count(acct_0.address, "pending")
base_fee = w3.eth.get_block("latest")["baseFeePerGas"]
priority_fee = Web3.to_wei(1.5, "gwei")

tx = {
    "chainId": w3.eth.chain_id,
    "type": 2,
    "nonce": nonce,
    "to": acct_1.address,
    "value": Web3.to_wei(0.001, "ether"),
    "maxFeePerGas": 2 * base_fee + priority_fee,
    "maxPriorityFeePerGas": priority_fee,
    "data": payload_hex,
}
tx["gas"] = w3.eth.estimate_gas({**tx, "from": acct_0.address})

# 3. 本地用私钥离线签名，直接向区块链节点广播（全程无需 MetaMask 弹窗确认）
signed_tx = acct_0.sign_transaction(tx)
tx_hash = w3.eth.send_raw_transaction(signed_tx.raw_transaction)
print(f"已广播上链！交易哈希: {Web3.to_hex(tx_hash)} （等待区块打包约 15 秒...）")

receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
print(f"打包成功！区块高度: {receipt['blockNumber']} | 实际消耗 Gas: {receipt['gasUsed']}")
print(f"交易后 0 号地址最新 Nonce: {w3.eth.get_transaction_count(acct_0.address)}")