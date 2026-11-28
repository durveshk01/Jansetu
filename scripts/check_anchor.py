"""Exercise the API against a disposable loopback Hardhat chain. Run from repo root."""

import argparse
import json
import os
import secrets
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient
from web3 import Web3


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8545)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    rpc = f"http://127.0.0.1:{args.port}"
    w3 = Web3(Web3.HTTPProvider(rpc))
    assert w3.eth.chain_id == 31337 and "Hardhat" in w3.client_version
    artifact = json.loads(
        (
            root / "blockchain/artifacts/contracts/JanSetuAudit.sol/JanSetuAudit.json"
        ).read_text()
    )
    owner = w3.eth.accounts[0]
    signer = w3.eth.account.create()
    receipt = w3.eth.wait_for_transaction_receipt(
        w3.eth.contract(abi=artifact["abi"], bytecode=artifact["bytecode"])
        .constructor()
        .transact({"from": owner})
    )
    contract = w3.eth.contract(address=receipt.contractAddress, abi=artifact["abi"])
    for tx in (
        contract.functions.setAuthorized(signer.address, True).transact(
            {"from": owner}
        ),
        w3.eth.send_transaction({"from": owner, "to": signer.address, "value": 10**18}),
    ):
        assert w3.eth.wait_for_transaction_receipt(tx).status == 1

    with TemporaryDirectory() as tmp:
        os.environ.update(
            ENV="test",
            DEMO_MODE="false",
            SEED_DEMO_DATA="false",
            DATABASE_URL="sqlite:///" + (Path(tmp) / "anchor.db").as_posix(),
            UPLOAD_DIR=tmp,
            BLOCKCHAIN_RPC_URL=rpc,
            BLOCKCHAIN_CONFIRMATIONS="2",
            BLOCKCHAIN_CONTRACT_ADDRESS=contract.address,
            BLOCKCHAIN_PRIVATE_KEY=signer.key.hex(),
        )
        sys.path.insert(0, str(root / "backend"))
        from app.cli import create_admin
        from app.database import SessionLocal
        from app.main import app

        with TestClient(app) as api:
            pwd = secrets.token_urlsafe(24)
            with SessionLocal() as db:
                create_admin(db, "admin@example.org", pwd)

            def post(path, **kwargs):
                return api.post(path, **kwargs).raise_for_status().json()

            admin = post(
                "/api/auth/login", json={"email": "admin@example.org", "password": pwd}
            )
            citizen = post(
                "/api/auth/register",
                json={
                    "name": "Receipt test",
                    "email": "citizen@example.org",
                    "password": pwd,
                },
            )
            user = {"Authorization": "Bearer " + citizen["access_token"]}
            operator = {"Authorization": "Bearer " + admin["access_token"]}
            case = post(
                "/api/complaints",
                headers=user,
                json={
                    "title": "Receipt test",
                    "description": "Fictional road repair for the local chain test.",
                },
            )
            records = (
                api.get("/api/blockchain/records/" + case["id"], headers=user)
                .raise_for_status()
                .json()
            )
            rid = records[0]["id"]
            submitted = post("/api/blockchain/anchor/" + rid, headers=operator)
            assert submitted["verification"] == "NOT VERIFIED"
            assert w3.provider.make_request("evm_mine", []).get("error") is None
            verified = (
                api.get("/api/blockchain/verify/" + rid, headers=user)
                .raise_for_status()
                .json()
            )
            assert (
                verified["verification"] == "VERIFIED ON-CHAIN"
                and verified["chain"]["valid"]
            )
            assert (
                post("/api/blockchain/anchor/" + rid, headers=operator)["tx_hash"]
                == verified["tx_hash"]
            )
            assert contract.functions.count().call() == 1
            print("Local Hardhat chain", w3.eth.chain_id, "contract", contract.address)
            print(
                "Confirmed transaction", verified["tx_hash"], verified["verification"]
            )


if __name__ == "__main__":
    main()
