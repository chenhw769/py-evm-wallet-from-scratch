from unittest.mock import Mock

import pytest
from eth_account import Account
from eth_account.typed_transactions import TypedTransaction
from web3 import Web3

import send_first_tx
import sepolia


def test_default_preview_is_offline(monkeypatch, capsys):
    monkeypatch.setattr(send_first_tx, "load_project_env", lambda: pytest.fail("preview read .env"))
    monkeypatch.setattr(send_first_tx, "connect_sepolia", lambda: pytest.fail("preview connected to RPC"))

    send_first_tx.main([])

    assert "0.001 ETH" in capsys.readouterr().out


def test_rpc_override_rejects_another_chain(monkeypatch):
    mock_web3 = Mock()
    mock_web3.return_value.eth.chain_id = 1
    monkeypatch.setattr(sepolia, "Web3", mock_web3)
    monkeypatch.setenv("SEPOLIA_RPC_URL", "http://localhost:8545")

    with pytest.raises(SystemExit, match="链 ID 1，"):
        sepolia.connect_sepolia()

    mock_web3.HTTPProvider.assert_called_once_with("http://localhost:8545")


def test_explicit_broadcast_submits_one_signed_sepolia_tx(monkeypatch):
    Account.enable_unaudited_hdwallet_features()
    sender, phrase = Account.create_with_mnemonic()
    recipient = Account.from_mnemonic(phrase, account_path="m/44'/60'/0'/0/1")
    monkeypatch.setenv("MNEMONIC", phrase)
    monkeypatch.setattr(send_first_tx, "load_project_env", lambda: None)

    rpc = Mock()
    rpc.eth.get_block.return_value = {"baseFeePerGas": 100}
    rpc.eth.get_transaction_count.return_value = 3
    rpc.eth.estimate_gas.return_value = 25_000
    tx_hash = bytes.fromhex("ab" * 32)
    rpc.eth.send_raw_transaction.return_value = tx_hash
    rpc.eth.wait_for_transaction_receipt.return_value = {"status": 1, "blockNumber": 9, "gasUsed": 22_000}
    monkeypatch.setattr(send_first_tx, "connect_sepolia", lambda: rpc)

    send_first_tx.main(["--broadcast"])

    rpc.eth.send_raw_transaction.assert_called_once()
    raw = rpc.eth.send_raw_transaction.call_args.args[0]
    assert Account.recover_transaction(raw) == sender.address
    tx = TypedTransaction.from_bytes(raw).as_dict()
    assert tx["type"] == 2
    assert tx["chainId"] == 11155111
    assert Web3.to_checksum_address(tx["to"]) == recipient.address
    assert tx["value"] == Web3.to_wei("0.001", "ether")
    assert tx["data"] == b"Hello Web3 from Python!"
    rpc.eth.wait_for_transaction_receipt.assert_called_once_with(tx_hash)
