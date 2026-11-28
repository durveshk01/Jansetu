import sys
from types import SimpleNamespace

from app.models import AuditRecord
from app.services import anchoring


def test_receipt_requires_matching_event_and_confirmations(monkeypatch):
    row = AuditRecord(
        id="r",
        complaint_id="c",
        event_type="ASSIGNED",
        event_hash="ab" * 32,
        tx_hash="0x1234",
    )
    ref, kind, digest = anchoring.fields(row)
    event = {
        "address": "contract",
        "args": {"complaintRef": ref, "eventType": kind, "eventHash": digest},
    }
    receipt = {"status": 1, "to": "contract", "blockNumber": 100}
    eth = SimpleNamespace(block_number=100, get_transaction_receipt=lambda _: receipt)
    events = SimpleNamespace(
        AuditRecorded=lambda: SimpleNamespace(process_receipt=lambda _: [event])
    )
    monkeypatch.setitem(
        sys.modules, "web3.exceptions", SimpleNamespace(TransactionNotFound=LookupError)
    )
    monkeypatch.setattr(
        anchoring, "config", lambda: anchoring.AnchorConfig("local", "contract", 2)
    )
    monkeypatch.setattr(
        anchoring,
        "connection",
        lambda _: (
            SimpleNamespace(eth=eth),
            SimpleNamespace(address="contract", events=events),
        ),
    )
    assert not anchoring.confirmed(row)
    eth.block_number = 101
    assert anchoring.confirmed(row)
    event["address"] = "other"
    assert not anchoring.confirmed(row)
    event["address"] = "contract"
    event["args"]["eventHash"] = bytes(32)
    assert not anchoring.confirmed(row)
