"""Optional EVM anchor. No descriptions, names or notes leave the database."""

import os
from dataclasses import dataclass
from hashlib import sha256

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import AnchorSubmission, AuditRecord

ABI = [
    {
        "type": "function",
        "name": "record",
        "stateMutability": "nonpayable",
        "inputs": [
            {"name": n, "type": "bytes32"}
            for n in ("complaintRef", "eventType", "eventHash")
        ],
        "outputs": [{"type": "uint256", "name": "id"}],
    },
    {
        "type": "event",
        "name": "AuditRecorded",
        "anonymous": False,
        "inputs": [
            {"name": n, "type": t, "indexed": i}
            for n, t, i in (
                ("id", "uint256", True),
                ("complaintRef", "bytes32", True),
                ("eventType", "bytes32", False),
                ("eventHash", "bytes32", False),
                ("timestamp", "uint64", False),
                ("actor", "address", False),
            )
        ],
    },
]


@dataclass(frozen=True)
class AnchorConfig:
    rpc: str
    address: str
    confirmations: int


def config() -> AnchorConfig | None:
    rpc, address = (
        os.getenv("BLOCKCHAIN_RPC_URL"),
        os.getenv("BLOCKCHAIN_CONTRACT_ADDRESS"),
    )
    if not rpc or not address:
        return None
    return AnchorConfig(
        rpc, address, max(1, int(os.getenv("BLOCKCHAIN_CONFIRMATIONS", "2")))
    )


def connection(cfg: AnchorConfig):
    from web3 import Web3

    w3 = Web3(Web3.HTTPProvider(cfg.rpc, request_kwargs={"timeout": 8}))
    contract = w3.eth.contract(address=w3.to_checksum_address(cfg.address), abi=ABI)
    return w3, contract


def fields(row: AuditRecord) -> tuple[bytes, bytes, bytes]:
    return (
        sha256(row.complaint_id.encode()).digest(),
        sha256(row.event_type.encode()).digest(),
        bytes.fromhex(row.event_hash),
    )


def confirmed(row: AuditRecord, submission: AnchorSubmission | None = None) -> bool:
    cfg = config()
    if not cfg or not row.tx_hash:
        return False
    from web3.exceptions import TransactionNotFound

    w3, contract = connection(cfg)
    try:
        receipt = w3.eth.get_transaction_receipt(row.tx_hash)
    except TransactionNotFound:
        return False
    if (
        receipt["status"] != 1
        or receipt["to"] != contract.address
        or w3.eth.block_number - receipt["blockNumber"] + 1 < cfg.confirmations
    ):
        return False
    if submission and (
        str(w3.eth.chain_id) != submission.chain_id
        or receipt.get("from") != submission.signer
    ):
        return False
    expected = fields(row)
    return any(
        event["address"] == contract.address
        and (not submission or event["args"].get("actor") == submission.signer)
        and tuple(
            bytes(event["args"][key])
            for key in ("complaintRef", "eventType", "eventHash")
        )
        == expected
        for event in contract.events.AuditRecorded().process_receipt(receipt)
    )


def sign_anchor(row: AuditRecord, db: Session) -> AnchorSubmission:
    cfg = config()
    secret = os.getenv("BLOCKCHAIN_PRIVATE_KEY")
    if not cfg or not secret:
        raise HTTPException(503, "Chain signing is disabled")
    w3, contract = connection(cfg)
    signer = w3.eth.account.from_key(secret)
    chain_id = str(w3.eth.chain_id)
    reserved = db.scalar(
        select(func.max(AnchorSubmission.nonce)).where(
            AnchorSubmission.chain_id == chain_id,
            AnchorSubmission.signer == signer.address,
        )
    )
    nonce = max(
        w3.eth.get_transaction_count(signer.address, "pending"),
        reserved + 1 if reserved is not None else 0,
    )
    tx = contract.functions.record(*fields(row)).build_transaction(
        {"from": signer.address, "chainId": w3.eth.chain_id, "nonce": nonce}
    )
    signed = signer.sign_transaction(tx)
    row.tx_hash = w3.to_hex(signed.hash)
    return AnchorSubmission(
        audit_id=row.id,
        chain_id=chain_id,
        signer=signer.address,
        nonce=nonce,
        raw_tx=bytes(signed.raw_transaction).hex(),
    )


def broadcast(submission: AnchorSubmission, tx_hash: str) -> None:
    cfg = config()
    if cfg is None:
        raise HTTPException(503, "Chain signing is disabled")
    w3, _ = connection(cfg)
    from web3.exceptions import TransactionNotFound

    if str(w3.eth.chain_id) != submission.chain_id:
        raise HTTPException(409, "RPC chain differs from the signed transaction")
    try:
        w3.eth.get_transaction(tx_hash)
    except TransactionNotFound:
        w3.eth.send_raw_transaction(bytes.fromhex(submission.raw_tx))
