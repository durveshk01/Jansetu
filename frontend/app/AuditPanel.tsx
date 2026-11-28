"use client";
import Tr from "./Translation";

import { useState } from "react";
import { post, request } from "@/lib/api";
import { Status, useResource } from "./PortalUI";
import { usePortal } from "./PortalContext";

type Audit = {
  valid: boolean;
  checked: number;
  first_broken: string | null;
  legacy: number;
};
type Record = { id: string; event_type: string; tx_hash: string | null };
type Receipt = { verification: string; tx_hash: string | null };

export default function AuditPanel({ id }: { id: string }) {
  const { user } = usePortal();
  const [offset, setOffset] = useState(0);
  const [pending, setPending] = useState(false);
  const [receipt, setReceipt] = useState("");
  const config = useResource<{ anchoring?: boolean }>("/api/config");
  const audit = useResource<Audit>(`/api/audit/${id}/verify`);
  const rows = useResource<Record[]>(
    `/api/blockchain/records/${id}?limit=5&offset=${offset}`,
  );
  async function check(row: Record, anchor = false) {
    setPending(true);
    setReceipt("");
    try {
      const result = anchor
        ? await post<Receipt>("/api/blockchain/anchor/" + row.id, {})
        : await request<Receipt>("/api/blockchain/verify/" + row.id);
      setReceipt(
        [result.verification, result.tx_hash].filter(Boolean).join(" · "),
      );
      rows.refresh();
    } catch (e) {
      setReceipt((e as Error).message);
    } finally {
      setPending(false);
    }
  }
  return (
    <section className="card audit-panel">
      <h2>
        <Tr>Audit trail</Tr>
      </h2>
      <Status {...audit} />
      {audit.data && (
        <p>
          {audit.data.first_broken
            ? "First broken link · " + audit.data.first_broken
            : audit.data.valid
              ? `Local hash chain intact · ${audit.data.checked} events`
              : "No complete verifiable chain."}
        </p>
      )}
      {!!audit.data?.legacy && <p>Legacy entries · {audit.data.legacy}</p>}
      <Status {...rows} />
      {rows.data?.map((row) => (
        <div className="audit-row" key={row.id}>
          <small>{row.event_type}</small>
          {row.tx_hash && (
            <button
              className="text-link"
              disabled={pending}
              onClick={() => check(row)}
            >
              <Tr>Check chain receipt</Tr>
            </button>
          )}
          {!row.tx_hash &&
            config.data?.anchoring &&
            (user?.role === "government_administrator" ||
              user?.role === "super_administrator") && (
              <button
                className="btn secondary"
                disabled={pending}
                onClick={() => check(row, true)}
              >
                <Tr>Submit on-chain</Tr>
              </button>
            )}
        </div>
      ))}
      {(offset > 0 || rows.data?.length === 5) && (
        <div className="pagination">
          <button disabled={!offset} onClick={() => setOffset(offset - 5)}>
            <Tr>Previous</Tr>
          </button>
          <button
            disabled={rows.data?.length !== 5}
            onClick={() => setOffset(offset + 5)}
          >
            <Tr>Next</Tr>
          </button>
        </div>
      )}
      {receipt && (
        <p className="notice" role="status">
          {receipt}
        </p>
      )}
    </section>
  );
}
