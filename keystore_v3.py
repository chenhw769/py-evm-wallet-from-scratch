import json
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from eth_account import Account

load_dotenv()
Account.enable_unaudited_hdwallet_features()

KEYSTORE_PATH = Path("account_0.keystore.json")
TEST_PASSWORD = "Strong-Local-Passphrase-2026!"

# 1. 从助记词取出 0 号账户私钥（仅在内存中流转，绝不打印明文）
mnemonic = os.environ["MNEMONIC"].strip()
acct_0 = Account.from_mnemonic(mnemonic, account_path="m/44'/60'/0'/0/0")

# 2. 使用 scrypt + aes-128-ctr 加密生成 Keystore V3 文件并计时
t0 = time.perf_counter()
keystore_dict = Account.encrypt(bytes(acct_0.key), password=TEST_PASSWORD, kdf="scrypt")
encrypt_ms = (time.perf_counter() - t0) * 1000
KEYSTORE_PATH.write_text(json.dumps(keystore_dict, indent=2), encoding="utf-8")

crypto_info = keystore_dict["crypto"]
print(f"1. Keystore V3 已加密落盘 -> {KEYSTORE_PATH.name} (scrypt 耗时: {encrypt_ms:.1f} ms)")
print(f"   - KDF 算法与参数: {crypto_info['kdf']} (n={crypto_info['kdfparams']['n']})")
print(f"   - 对称加密算法 : {crypto_info['cipher']}")
print(f"   - 密文 ciphertext: 0x{crypto_info['ciphertext'][:24]}... (无任何明文私钥)")
print(f"   - 校验码 mac    : 0x{crypto_info['mac'][:24]}...")

# 3. 反向拦截实验：模拟黑客用错误密码尝试解密，触发底层 MAC 校验失败
saved_json = KEYSTORE_PATH.read_text(encoding="utf-8")
try:
    Account.decrypt(saved_json, password="wrong-password-123")
    raise AssertionError("错误密码竟然解密成功了，存在严重安全漏洞！")
except ValueError as err:
    print(f"2. 错误密码拦截成功 -> 底层抛出 ValueError: {err}")

# 4. 正向闭环验证：用正确密码从磁盘解密还原账户，彻底摆脱对明文 .env 的依赖
decrypted_priv_bytes = Account.decrypt(saved_json, password=TEST_PASSWORD)
reloaded_acct = Account.from_key(decrypted_priv_bytes)
print(f"3. 正确密码解密还原地址: {reloaded_acct.address}")

assert reloaded_acct.address == acct_0.address, "解密还原地址不一致！"
print("✅ Assertion passed! Keystore V3 工业级加密落盘与 MAC 校验闭环通过！")