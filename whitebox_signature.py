import os
from dotenv import load_dotenv
from eth_account import Account
from eth_keys import keys
from eth_utils import keccak, to_checksum_address

load_dotenv()
Account.enable_unaudited_hdwallet_features()

# 1. 加载 0 号账户私钥（仅驻留内存，绝不打印）
mnemonic = os.environ["MNEMONIC"].strip()
acct_0 = Account.from_mnemonic(mnemonic, account_path="m/44'/60'/0'/0/0")
priv_key = keys.PrivateKey(bytes(acct_0.key))

# 2. 构造一笔模拟转账意图并计算 32 字节 Keccak-256 摘要
intent_bytes = b"Transfer 0.001 ETH to 0x1cbc9a99Bbd7514Eb7Ae06A551BA57B83AD12D87 | nonce=1"
msg_hash = bytes(keccak(intent_bytes))
print(f"1. 原始意图哈希 (32B): 0x{msg_hash.hex()}")

# 3. 用私钥对 32 字节摘要执行离线 ECDSA 签名，拆解 65 字节 (r, s, v)
signature = priv_key.sign_msg_hash(msg_hash)
print(f"2. 签名总长度: {len(signature.to_bytes())} bytes")
print(f"   - r (32B): {hex(signature.r)[:18]}...")
print(f"   - s (32B): {hex(signature.s)[:18]}...")
print(f"   - v (1B 恢复标识): {signature.v}")

# 4. 模拟区块链节点验签（零私钥、零 from 字段）：从 (msg_hash + signature) 反推 64B 公钥与地址
recovered_pub = signature.recover_public_key_from_msg_hash(msg_hash)
recovered_addr = to_checksum_address(bytes(keccak(recovered_pub.to_bytes()))[-20:])
print(f"3. 节点反推发送方地址: {recovered_addr}")
assert recovered_addr == acct_0.address, "签名恢复地址不匹配！"

# 5. 黑客篡改实验：偷走你的 signature，但把金额从 0.001 ETH 偷偷改成 9.000 ETH
tampered_bytes = b"Transfer 9.000 ETH to 0x1cbc9a99Bbd7514Eb7Ae06A551BA57B83AD12D87 | nonce=1"
tampered_hash = bytes(keccak(tampered_bytes))
phantom_pub = signature.recover_public_key_from_msg_hash(tampered_hash)
phantom_addr = to_checksum_address(bytes(keccak(phantom_pub.to_bytes()))[-20:])
print(f"4. 篡改金额后反推出的幽灵地址: {phantom_addr}")
assert phantom_addr != acct_0.address, "篡改应当导致恢复出完全不同的地址！"
print("✅ Assertion passed! ECDSA 签名反推与防篡改白盒验证通过！")