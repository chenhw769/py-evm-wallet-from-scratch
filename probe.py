from web3 import Web3

from sepolia import connect_sepolia, load_project_env

ADDRESS = "0x484b829213579E1842485ae8464d047880286741"
FAUCET_TX = "0xeafac72f40e13f2e5877d3d340077e429877d17e5ee66ddc21451dc4161ec78d"


def main():
    load_project_env()
    w3 = connect_sepolia()
    balance_wei = w3.eth.get_balance(ADDRESS)
    nonce = w3.eth.get_transaction_count(ADDRESS)
    print(f"Sepolia 最新区块高度: {w3.eth.block_number}")
    print(f"{ADDRESS} 的余额: {balance_wei} Wei ({Web3.from_wei(balance_wei, 'ether')} ETH)")
    print(f"Nonce: {nonce}")

    tx = w3.eth.get_transaction(FAUCET_TX)
    print(f"水龙头交易 Nonce: {tx['nonce']} | Input Data: {Web3.to_hex(tx['input'])}")


if __name__ == "__main__":
    main()
