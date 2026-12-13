import argparse
import os

from eth_account import Account
from eth_utils import ValidationError
from web3 import Web3

from sepolia import SEPOLIA_CHAIN_ID, connect_sepolia, load_project_env

AMOUNT_ETH = "0.001"
MESSAGE = "Hello Web3 from Python!"


def main(argv=None):
    parser = argparse.ArgumentParser(description="预览或发送一笔 Sepolia EIP-1559 测试交易。", allow_abbrev=False)
    parser.add_argument("--broadcast", action="store_true", help="用本地测试钱包签名并向 Sepolia 广播")
    args = parser.parse_args(argv)
    print(f"交易计划: Sepolia | 子账户 0 → 子账户 1 | {AMOUNT_ETH} ETH | 附言: {MESSAGE}")
    if not args.broadcast:
        print("当前为离线预览。加 --broadcast 才会签名并广播。")
        return

    load_project_env()
    mnemonic = os.environ.get("MNEMONIC", "").strip()
    if not mnemonic:
        parser.exit(2, "请在本地 .env 中填写 Sepolia 测试钱包的 MNEMONIC。\n")
    w3 = connect_sepolia()

    Account.enable_unaudited_hdwallet_features()
    try:
        sender = Account.from_mnemonic(mnemonic, account_path="m/44'/60'/0'/0/0")
        recipient = Account.from_mnemonic(mnemonic, account_path="m/44'/60'/0'/0/1")
    except ValidationError:
        raise SystemExit("MNEMONIC 格式无效，请在本地检查测试钱包的助记词。") from None
    print(f"发送地址: {sender.address}\n接收地址: {recipient.address}")

    base_fee = w3.eth.get_block("latest")["baseFeePerGas"]
    priority_fee = Web3.to_wei(1.5, "gwei")
    tx = {
        "chainId": SEPOLIA_CHAIN_ID,
        "type": 2,
        "nonce": w3.eth.get_transaction_count(sender.address, "pending"),
        "to": recipient.address,
        "value": Web3.to_wei(AMOUNT_ETH, "ether"),
        "maxFeePerGas": 2 * base_fee + priority_fee,
        "maxPriorityFeePerGas": priority_fee,
        "data": Web3.to_hex(text=MESSAGE),
    }
    tx["gas"] = w3.eth.estimate_gas({**tx, "from": sender.address})
    signed_tx = sender.sign_transaction(tx)
    tx_hash = w3.eth.send_raw_transaction(signed_tx.raw_transaction)
    print(f"已广播交易: {Web3.to_hex(tx_hash)}", flush=True)

    receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
    if receipt["status"] != 1:
        raise SystemExit(f"交易执行失败，区块高度: {receipt['blockNumber']}")
    print(f"交易成功，区块高度: {receipt['blockNumber']} | 实际消耗 Gas: {receipt['gasUsed']}")
    print(f"发送地址最新 Nonce: {w3.eth.get_transaction_count(sender.address)}")


if __name__ == "__main__":
    main()
