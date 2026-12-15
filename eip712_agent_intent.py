import os

from eth_account import Account
from eth_account.messages import encode_typed_data
from eth_keys import keys
from eth_utils import ValidationError, keccak, to_checksum_address

from sepolia import SEPOLIA_CHAIN_ID, load_project_env

MAINNET_CHAIN_ID = 1
SEPOLIA_USDC = to_checksum_address("0x1c7D4B196Cb0C7B01d743Fbc6116a902379C7238")
USDC_DECIMALS = 6
AGENT_ALLOWANCE_UNITS = 5 * (10 ** USDC_DECIMALS)  # 5.000000 USDC = 5_000_000 units
PERMISSION_DEADLINE = 1893456000  # 2030-01-01 00:00:00 UTC


def pad_address(addr: str) -> bytes:
    """ABI 32B 静态槽位：20 字节地址左侧补 12 个 0x00"""
    raw_20 = bytes.fromhex(to_checksum_address(addr)[2:])
    return raw_20.rjust(32, b"\x00")


def pad_uint256(value: int) -> bytes:
    """ABI 32B 静态槽位：无符号整数大端序占满 32 字节"""
    return value.to_bytes(32, byteorder="big")


def compute_domain_separator(domain: dict) -> bytes:
    """白盒手算 EIP-712 domainSeparator (5 x 32B = 160B -> 32B Keccak-256)"""
    # 注意：类型签名字符串中逗号后严禁有空格；动态类型 string 必须先各自 keccak 成 32B
    type_hash = bytes(
        keccak(text="EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)")
    )
    encoded = (
        type_hash
        + bytes(keccak(text=domain["name"]))
        + bytes(keccak(text=domain["version"]))
        + pad_uint256(domain["chainId"])
        + pad_address(domain["verifyingContract"])
    )
    assert len(encoded) == 160
    return bytes(keccak(encoded))


def compute_spend_permission_hash(permission: dict) -> bytes:
    """白盒手算 SpendPermission structHash (6 x 32B = 192B -> 32B Keccak-256)"""
    type_hash = bytes(
        keccak(text="SpendPermission(address agent,address token,uint256 allowance,uint256 nonce,uint256 deadline)")
    )
    encoded = (
        type_hash
        + pad_address(permission["agent"])
        + pad_address(permission["token"])
        + pad_uint256(permission["allowance"])
        + pad_uint256(permission["nonce"])
        + pad_uint256(permission["deadline"])
    )
    assert len(encoded) == 192
    return bytes(keccak(encoded))


def compute_eip712_digest(domain_separator: bytes, struct_hash: bytes) -> bytes:
    """按 EIP-191/EIP-712 规范拼接 66 字节 (0x1901 || domainSeparator || structHash) 并哈希"""
    payload = b"\x19\x01" + domain_separator + struct_hash
    assert len(payload) == 66
    return bytes(keccak(payload))


def whitebox_ecrecover(digest: bytes, v: int, r: int, s: int) -> str:
    """模拟 EVM 0x01 号预编译合约 ecrecover(hash, v, r, s) 从 27/28 恢复签名者地址"""
    assert v in (27, 28), f"EVM ecrecover 要求 v 为 27 或 28，实际收到: {v}"
    y_parity = v - 27  # 转换回底层 secp256k1 曲线恢复标识 0 或 1
    sig = keys.Signature(vrs=(y_parity, r, s))
    pub_key = sig.recover_public_key_from_msg_hash(digest)
    return to_checksum_address(bytes(keccak(pub_key.to_bytes()))[-20:])


def main():
    load_project_env()
    mnemonic = os.environ.get("MNEMONIC", "").strip()
    if not mnemonic:
        raise SystemExit("请在本地 .env 中配置测试钱包 MNEMONIC。")

    Account.enable_unaudited_hdwallet_features()
    try:
        owner = Account.from_mnemonic(mnemonic, account_path="m/44'/60'/0'/0/0")
        agent = Account.from_mnemonic(mnemonic, account_path="m/44'/60'/0'/0/1")
    except ValidationError:
        raise SystemExit("MNEMONIC 格式无效，请检查本地 .env。") from None

    # 假设未来部署在 Sepolia 的智能合约钱包地址（此处先用 Owner 地址占位绑定）
    domain_data = {
        "name": "AgentRiskWallet",
        "version": "1",
        "chainId": SEPOLIA_CHAIN_ID,
        "verifyingContract": owner.address,
    }
    message_types = {
        "SpendPermission": [
            {"name": "agent", "type": "address"},
            {"name": "token", "type": "address"},
            {"name": "allowance", "type": "uint256"},
            {"name": "nonce", "type": "uint256"},
            {"name": "deadline", "type": "uint256"},
        ]
    }
    permission_data = {
        "agent": agent.address,
        "token": SEPOLIA_USDC,
        "allowance": AGENT_ALLOWANCE_UNITS,
        "nonce": 1,
        "deadline": PERMISSION_DEADLINE,
    }

    # 1. 白盒手算三大核心哈希，并与 eth_account 官方黑盒逐项比对
    domain_sep = compute_domain_separator(domain_data)
    struct_hash = compute_spend_permission_hash(permission_data)
    digest = compute_eip712_digest(domain_sep, struct_hash)

    signable = encode_typed_data(
        domain_data=domain_data,
        message_types=message_types,
        message_data=permission_data,
    )
    assert signable.version == b"\x01"
    assert domain_sep == signable.header, "domainSeparator 与官方实现不一致！"
    assert struct_hash == signable.body, "structHash 与官方实现不一致！"

    # 2. Owner 离线零 Gas 签署限额授权（Agent 全程接触不到 Owner 私钥）
    signed = Account.sign_message(signable, owner.key)
    assert digest == bytes(signed.message_hash), "最终 0x1901 digest 与官方实现不一致！"

    print("=== 1. EIP-712 结构化限额授权白盒解剖 ===")
    print(f"Owner (主权签名方)     : {owner.address}")
    print(f"Agent (被授权执行方)   : {agent.address}")
    print(f"授权额度               : 5.000000 USDC ({AGENT_ALLOWANCE_UNITS} units) | nonce=1")
    print(f"domainSeparator (32B)  : 0x{domain_sep.hex()}")
    print(f"structHash      (32B)  : 0x{struct_hash.hex()}")
    print(f"0x1901 Digest   (32B)  : 0x{digest.hex()}")
    print(f"ECDSA Signature (65B)  : v={signed.v} (y_parity={signed.v - 27}), len={len(signed.signature)}B")

    # 3. 模拟 Sepolia 链上钱包合约调用 ecrecover 验签
    recovered_owner = whitebox_ecrecover(digest, signed.v, signed.r, signed.s)
    print(f"\n=== 2. Sepolia (chainId={SEPOLIA_CHAIN_ID}) 合约验签 ===")
    print(f"ecrecover 还原地址     : {recovered_owner}")
    assert recovered_owner == owner.address, "正常验签未能还原出 Owner 地址！"

    # 4. 模拟跨链重放攻击：黑客把同一份签名原封不动搬到 Ethereum Mainnet (chainId=1) 同地址合约
    mainnet_domain = {**domain_data, "chainId": MAINNET_CHAIN_ID}
    mainnet_digest = compute_eip712_digest(
        compute_domain_separator(mainnet_domain),
        struct_hash,  # 业务参数与 (v, r, s) 100% 未变！
    )
    phantom_signer = whitebox_ecrecover(mainnet_digest, signed.v, signed.r, signed.s)
    print(f"\n=== 3. Mainnet (chainId={MAINNET_CHAIN_ID}) 跨链重放攻击拦截 ===")
    print(f"重放推演出的幽灵地址   : {phantom_signer}")
    assert phantom_signer != owner.address, "严重漏洞：跨链重放竟然还原出了真实 Owner！"
    print("\n✅ All assertions passed! EIP-712 白盒哈希对齐、v=27/28 恢复与跨链重放防御全部验证通过！")


if __name__ == "__main__":
    main()