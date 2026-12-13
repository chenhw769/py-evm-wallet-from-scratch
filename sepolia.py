import os
from pathlib import Path

from dotenv import load_dotenv
from web3 import Web3

SEPOLIA_CHAIN_ID = 11155111
DEFAULT_RPC_URL = "https://ethereum-sepolia-rpc.publicnode.com"


def load_project_env():
    load_dotenv(Path(__file__).with_name(".env"))


def connect_sepolia():
    url = os.environ.get("SEPOLIA_RPC_URL", DEFAULT_RPC_URL).strip()
    if not url:
        raise SystemExit("请在 .env 中填写 SEPOLIA_RPC_URL。")
    w3 = Web3(Web3.HTTPProvider(url))
    chain_id = w3.eth.chain_id
    if chain_id != SEPOLIA_CHAIN_ID:
        raise SystemExit(f"节点返回链 ID {chain_id}，请将 SEPOLIA_RPC_URL 指向 Sepolia（{SEPOLIA_CHAIN_ID}）。")
    return w3
