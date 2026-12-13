from eth_keys import keys
from eth_utils import keccak

# 原图中的公开测试私钥（32 字节 = 64 个十六进制字符）
TEST_PRIV_HEX = "0c28fca386c7a227600b2fe50b7cae11ec86d3bf1fbe471be89827e19d72aa1d"
EXPECTED_ADDRESS = "0x29717bf51d8afca452459936d395668a576bce66"


def test_private_key_to_address():
    print("=== 1. 复现原图：私钥 -> 公钥 -> Keccak-256 -> 地址 ===")

    # [Step 1] 32 字节私钥
    priv_bytes = bytes.fromhex(TEST_PRIV_HEX)
    assert len(priv_bytes) == 32
    print(f"[私钥 32B] : {priv_bytes.hex()}")

    # [Step 2] 椭圆曲线撞点 -> 64 字节公钥 (x 坐标 32B + y 坐标 32B)
    priv_key = keys.PrivateKey(priv_bytes)
    pub_bytes = priv_key.public_key.to_bytes()  # 纯 64 字节，不含 0x04 前缀
    assert len(pub_bytes) == 64

    x_hex = pub_bytes[:32].hex()
    y_hex = pub_bytes[32:].hex()
    print(f"[公钥 X 32B]: {x_hex}")
    print(f"[公钥 Y 32B]: {y_hex}")

    # 自动核对原图中的绿色公钥坐标
    assert x_hex == "d0de0aaeaefad02b8bdc8a01a1b8b11c696bd3d66a2c5f10780d95b7df42645c"
    assert y_hex == "d85228a6fb29940e858e7e55842ae2bd115d1ed7cc0e82d934e929c97648cb0a"

    # [Step 3] Keccak-256 海绵搅拌 -> 挤出 32 字节哈希
    hash_32 = keccak(pub_bytes)
    assert len(hash_32) == 32
    print(f"[哈希 32B] : {hash_32.hex()}")

    # [Step 4] 剪掉前 12 字节，保留后 20 字节作为地址
    dropped_12 = hash_32[:12]
    addr_20 = hash_32[12:]
    assert len(dropped_12) == 12 and len(addr_20) == 20

    derived_address = "0x" + addr_20.hex()
    print(f"[剪掉前12B]: {dropped_12.hex()}")
    print(f"[保留后20B]: {derived_address}\n")

    assert derived_address == EXPECTED_ADDRESS


def test_sign_and_recover():
    print("=== 2. 验证签名闭环：交易哈希 + 65字节签名 (r, s, v) -> 恢复地址 ===")

    priv_key = keys.PrivateKey(bytes.fromhex(TEST_PRIV_HEX))

    # 模拟一笔交易内容，先算出 32 字节交易哈希
    tx_hash = keccak(b"Transfer 1 ETH to Bob")
    assert len(tx_hash) == 32

    # 钱包后台生成一次性私钥撞出 r，并结合真私钥与交易哈希算出 s 和方向 v
    signature = priv_key.sign_msg_hash(tx_hash)
    sig_bytes = signature.to_bytes()  # 固定 65 字节: r(32B) + s(32B) + v(1B)
    assert len(sig_bytes) == 65

    print(f"[交易哈希 32B]: {tx_hash.hex()}")
    print(f"[签名 r  32B]: {sig_bytes[:32].hex()}")
    print(f"[签名 s  32B]: {sig_bytes[32:64].hex()}")
    print(f"[签名 v   1B]: {signature.v} (注: Solidity 合约 ecrecover 中习惯加上 27 变成 {signature.v + 27})")

    # --- 模拟链上节点验签（全程不知道私钥，也不拿原地址当输入原料） ---
    incoming_sig = keys.Signature(signature_bytes=sig_bytes)
    recovered_pub = incoming_sig.recover_public_key_from_msg_hash(tx_hash)
    recovered_pub_bytes = recovered_pub.to_bytes()  # 恢复出 64 字节公钥
    assert len(recovered_pub_bytes) == 64

    # 拿着恢复出的 64 字节公钥，正向再走一遍 Keccak-256 + 截后 20 字节
    recovered_address = "0x" + keccak(recovered_pub_bytes)[12:].hex()
    print(f"[节点算出的地址]: {recovered_address}")
    assert recovered_address == EXPECTED_ADDRESS

    # --- 模拟黑客篡改测试：把金额改成 100 ETH，套用刚才那份 65 字节签名 ---
    tampered_hash = keccak(b"Transfer 100 ETH to Hacker")
    wrong_pub = incoming_sig.recover_public_key_from_msg_hash(tampered_hash)
    wrong_address = "0x" + keccak(wrong_pub.to_bytes())[12:].hex()
    print(f"[篡改后算出地址]: {wrong_address} (完全变成陌生空地址，验签拦截成功！)")
    assert wrong_address != EXPECTED_ADDRESS


if __name__ == "__main__":
    test_private_key_to_address()
    test_sign_and_recover()
    print("\n✅ 全部断言校验通过！")