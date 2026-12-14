import argparse
import os

from eth_account import Account
from eth_utils import ValidationError, keccak, to_checksum_address
from web3 import Web3

from sepolia import SEPOLIA_CHAIN_ID, connect_sepolia, load_project_env

# Circle 官方部署在 Ethereum Sepolia 的原生 USDC 智能合约（6 位小数精度）
SEPOLIA_USDC = to_checksum_address("0x1c7D4B196Cb0C7B01d743Fbc6116a902379C7238")
USDC_DECIMALS = 6
TRANSFER_UNITS = 1 * (10 ** USDC_DECIMALS)  # 1.000000 USDC = 整数 1_000_000
DEMO_RECIPIENT = "0x1cbc9a99Bbd7514Eb7Ae06A551BA57B83AD12D87"


def encode_balance_of(account: str) -> bytes:
    """手拼 36 字节 calldata: balanceOf(address) -> 4B selector (0x70a08231) + 32B address"""
    selector = bytes(keccak(text="balanceOf(address)"))[:4]
    assert selector == bytes.fromhex("70a08231")
    addr_20 = bytes.fromhex(to_checksum_address(account)[2:])
    payload = selector + addr_20.rjust(32, b"\x00")
    assert len(payload) == 36
    return payload


def encode_erc20_transfer(recipient: str, amount_units: int) -> bytes:
    """手拼 68 字节 calldata: transfer(address,uint256) -> 4B selector (0xa9059cbb) + 32B to + 32B amount"""
    selector = bytes(keccak(text="transfer(address,uint256)"))[:4]
    assert selector == bytes.fromhex("a9059cbb")
    addr_20 = bytes.fromhex(to_checksum_address(recipient)[2:])
    padded_to = addr_20.rjust(32, b"\x00")
    padded_amount = amount_units.to_bytes(32, byteorder="big")
    payload = selector + padded_to + padded_amount
    assert len(payload) == 68
    return payload


def read_usdc_balance(w3: Web3, account: str) -> int:
    """通过 eth_call 发送 36 字节原始机器码只读查合约字典（不改状态、0 Gas、无需签名）"""
    raw_res = w3.eth.call({"to": SEPOLIA_USDC, "data": "0x" + encode_balance_of(account).hex()})
    return int.from_bytes(raw_res, byteorder="big")


def format_usdc(units: int) -> str:
    return f"{units / (10 ** USDC_DECIMALS):.6f} USDC ({units} units)"


def main(argv=None):
    parser = argparse.ArgumentParser(description="手拼 68 字节 ABI Calldata 调用 Sepolia USDC 合约", allow_abbrev=False)
    parser.add_argument("--broadcast", action="store_true", help="签名并广播真实 ERC-20 代币转账")
    args = parser.parse_args(argv)

    # 1. 纯离线白盒拆解 68 字节 Calldata
    preview_calldata = encode_erc20_transfer(DEMO_RECIPIENT, TRANSFER_UNITS)
    print("=== 68-Byte ERC-20 transfer(address,uint256) Calldata 解剖 ===")
    print(f"[0..4]   4B 函数选择器 : 0x{preview_calldata[:4].hex()}")
    print(f"[4..36]  32B 收款地址  : 0x{preview_calldata[4:36].hex()}")
    print(f"[36..68] 32B 转账整数  : 0x{preview_calldata[36:68].hex()}")

    if not args.broadcast:
        print("\n当前为离线编码预览。领完测试 USDC 后，加 --broadcast 执行真实合约调用。")
        return

    # 2. 连接 Sepolia 并先用 36 字节 eth_call 免费核验 USDC 余额
    load_project_env()
    mnemonic = os.environ.get("MNEMONIC", "").strip()
    if not mnemonic:
        parser.exit(2, "请在本地 .env 中填写 Sepolia 测试钱包的 MNEMONIC。\n")

    Account.enable_unaudited_hdwallet_features()
    try:
        sender = Account.from_mnemonic(mnemonic, account_path="m/44'/60'/0'/0/0")
        recipient = Account.from_mnemonic(mnemonic, account_path="m/44'/60'/0'/0/1")
    except ValidationError:
        raise SystemExit("MNEMONIC 格式无效，请检查本地 .env。") from None

    w3 = connect_sepolia()
    sender_before = read_usdc_balance(w3, sender.address)
    print(f"\n转账前 0 号地址余额: {format_usdc(sender_before)}")
    if sender_before < TRANSFER_UNITS:
        raise SystemExit("USDC 余额不足 1.0！请先去 https://faucet.circle.com/ (选 Ethereum Sepolia) 免费领取。")

    # 3. 构造合约调用交易：注意 to 是 USDC 合约地址，value 必须是 0！
    calldata = encode_erc20_transfer(recipient.address, TRANSFER_UNITS)
    base_fee = w3.eth.get_block("latest")["baseFeePerGas"]
    priority_fee = Web3.to_wei(1.5, "gwei")
    tx = {
        "chainId": SEPOLIA_CHAIN_ID,
        "type": 2,
        "nonce": w3.eth.get_transaction_count(sender.address, "pending"),
        "to": SEPOLIA_USDC,
        "value": 0,
        "maxFeePerGas": 2 * base_fee + priority_fee,
        "maxPriorityFeePerGas": priority_fee,
        "data": "0x" + calldata.hex(),
    }
    tx["gas"] = int(w3.eth.estimate_gas({**tx, "from": sender.address}) * 1.15)

    signed_tx = sender.sign_transaction(tx)
    tx_hash = w3.eth.send_raw_transaction(signed_tx.raw_transaction)
    print(f"已向 USDC 合约广播交易: {Web3.to_hex(tx_hash)}", flush=True)

    receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
    if receipt["status"] != 1:
        raise SystemExit(f"合约执行回滚 (Revert)，区块高度: {receipt['blockNumber']}")

    sender_after = read_usdc_balance(w3, sender.address)
    recipient_after = read_usdc_balance(w3, recipient.address)
    print(f"合约执行成功！区块: {receipt['blockNumber']} | 消耗 Gas: {receipt['gasUsed']}")
    print(f"转账后 0 号地址余额: {format_usdc(sender_after)}")
    print(f"转账后 1 号地址余额: {format_usdc(recipient_after)}")


if __name__ == "__main__":
    main()