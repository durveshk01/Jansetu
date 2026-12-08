"use client";
import Tr, { useTranslate } from "./Translation";

import Link from "next/link";
import dynamic from "next/dynamic";
import { useState } from "react";
const PublicGridMap = dynamic(
  () => import("./GISMap").then((m) => m.PublicGridMap),
  { ssr: false },
);
import { Guard } from "./PortalContext";
import { Shell, Status, useResource } from "./PortalUI";
import { Queue } from "./ComplaintQueue";

type Report = {
  total: number;
  resolutions_with_timestamp: number | null;
  resolved: number;
  pending: number;
  overdue: number;
  resolution_rate: number | null;
  data_mode: string;
  departments: { name: string; total: number; resolved: number | null }[];
  categories: Record<string, number>;
  p50_hours: number | null;
  p90_hours: number | null;
  sla_compliance: number | null;
  trends: { month: string; category: string; count: number }[];
  hotspots: { cell: string; count: number }[];
};
function Bars({
  title,
  rows,
}: {
  title: string;
  rows: { label: string; value: number }[];
}) {
  const max = Math.max(1, ...rows.map((r) => r.value));
  return (
    <section className="card">
      <h2>
        <Tr>{title}</Tr>
      </h2>
      {rows.length === 0 ? (
        <p>
          <Tr>No qualifying records.</Tr>
        </p>
      ) : (
        rows.map((r) => (
          <div className="chart-row" key={r.label}>
            <span>{r.label}</span>
            <meter min={0} max={max} value={r.value} aria-label={r.label} />
            <b>{r.value}</b>
          </div>
        ))
      )}
    </section>
  );
}
function Figures({ staff }: { staff: boolean }) {
  const translate = useTranslate();
  const result = useResource<Report>(
    staff ? "/api/admin/analytics" : "/api/transparency",
  );
  const r = result.data;
  const [showMap, setShowMap] = useState(false);
  return (
    <>
      <Status {...result} />
      {r && (
        <>
          {r.data_mode === "demonstration" && (
            <p className="notice">
              <Tr>Demonstration data</Tr>
            </p>
          )}
          <div className="stats">
            {[
              ["Requests", r.total],
              ["resolved", r.resolved],
              ["pending", r.pending],
              ["overdue", r.overdue],
              [
                "Resolution rate",
                r.resolution_rate === null ? "—" : r.resolution_rate + "%",
              ],
              [
                "Median resolution",
                r.p50_hours === null ? "—" : r.p50_hours + " h",
              ],
              [
                "90th percentile",
                r.p90_hours === null ? "—" : r.p90_hours + " h",
              ],
              [
                "Within SLA",
                r.sla_compliance === null ? "—" : r.sla_compliance + "%",
              ],
            ].map(([k, v]) => (
              <div key={k} className="card stat">
                <span>
                  <Tr>{String(k)}</Tr>
                </span>
                <strong>{v}</strong>
              </div>
            ))}
          </div>
          <p className="muted">
            {r.resolutions_with_timestamp !== null && (
              <>
                <Tr>Timed resolutions</Tr> · {r.resolutions_with_timestamp}
                .{" "}
              </>
            )}
            {!staff && <Tr>Breakdowns require five distinct citizens.</Tr>}
          </p>
          <div className="grid2">
            <Bars
              title="Monthly category volume"
              rows={r.trends.map((x) => ({
                label: x.month + " · " + translate(x.category),
                value: x.count,
              }))}
            />
            <Bars
              title="Hotspots · 0.1° grid"
              rows={r.hotspots.map((x) => ({ label: x.cell, value: x.count }))}
            />
            <Bars
              title="Category distribution"
              rows={Object.entries(r.categories).map(([label, value]) => ({
                label: translate(label),
                value,
              }))}
            />
            <section className="card">
              <h2>
                <Tr>Department performance</Tr>
              </h2>
              {r.departments.length ? (
                <table className="table">
                  <thead>
                    <tr>
                      <th>
                        <Tr>Department</Tr>
                      </th>
                      <th>
                        <Tr>Requests</Tr>
                      </th>
                      <th>
                        <Tr>resolved</Tr>
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {r.departments.map((d) => (
                      <tr key={d.name}>
                        <td><Tr>{d.name}</Tr></td>
                        <td>{d.total}</td>
                        <td>{d.resolved ?? "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <p>
                  <Tr>No qualifying records.</Tr>
                </p>
              )}
            </section>
          </div>
          {r.hotspots.length > 0 && (
            <section className="card">
              <button
                className="btn secondary"
                aria-expanded={showMap}
                onClick={() => setShowMap(!showMap)}
              >
                <Tr>Area map</Tr>
              </button>
              {showMap && <PublicGridMap cells={r.hotspots} />}
            </section>
          )}
        </>
      )}
    </>
  );
}
function OfficerPerformance() {
  const [offset, setOffset] = useState(0);
  type Workload = {
    id: string;
    name: string;
    assigned: number;
    pending: number;
    resolved: number;
    overdue: number;
  };
  const result = useResource<{ items: Workload[]; has_more: boolean }>(
    "/api/admin/officer-performance?limit=20&offset=" + offset,
  );
  return (
    <section className="card">
      <h2>
        <Tr>Officer workload</Tr>
      </h2>
      <Status {...result} />
      {result.data && (
        <>
          {!result.data.items.length && (
            <p>
              <Tr>No qualifying records.</Tr>
            </p>
          )}
          {result.data.items.map((row) => (
            <article className="item" key={row.id}>
              <strong>{row.name}</strong>
              <p>
                <Tr>Assigned</Tr> {row.assigned} · <Tr>pending</Tr>{" "}
                {row.pending} · <Tr>resolved</Tr> {row.resolved} ·{" "}
                <Tr>overdue</Tr> {row.overdue}
              </p>
            </article>
          ))}
          {(offset > 0 || result.data.has_more) && (
            <div className="pagination">
              <button
                className="btn secondary"
                disabled={!offset}
                onClick={() => setOffset(offset - 20)}
              >
                <Tr>Previous</Tr>
              </button>
              <button
                className="btn secondary"
                disabled={!result.data.has_more}
                onClick={() => setOffset(offset + 20)}
              >
                <Tr>Next</Tr>
              </button>
            </div>
          )}
        </>
      )}
    </section>
  );
}
function Escalations() {
  const [offset, setOffset] = useState(0);
  const result = useResource<
    { id: string; tracking_id: string; created_at: string }[]
  >("/api/admin/escalations?limit=20&offset=" + offset);
  return (
    <section className="card">
      <h2>
        <Tr>Escalation history</Tr>
      </h2>
      <Status {...result} />
      {result.data && (
        <>
          {result.data.length === 0 && (
            <p>
              <Tr>No qualifying records.</Tr>
            </p>
          )}
          <ul>
            {result.data.map((r) => (
              <li key={r.id + r.created_at}>
                <Link href={"/officer/complaints/" + r.id}>
                  {r.tracking_id}
                </Link>{" "}
                · {new Date(r.created_at).toLocaleString()}
              </li>
            ))}
          </ul>
          {(offset > 0 || result.data.length === 20) && (
            <div className="pagination">
              <button
                className="btn secondary"
                disabled={!offset}
                onClick={() => setOffset(offset - 20)}
              >
                <Tr>Previous</Tr>
              </button>
              <button
                className="btn secondary"
                disabled={result.data.length < 20}
                onClick={() => setOffset(offset + 20)}
              >
                <Tr>Next</Tr>
              </button>
            </div>
          )}
        </>
      )}
    </section>
  );
}

export default function Analytics({ staff = false }: { staff?: boolean }) {
  return (
    <Shell title={staff ? "Administration dashboard" : "Public transparency"}>
      {staff ? (
        <Guard staff>
          <Figures staff />
          <div className="quick">
            <Link className="btn secondary" href="/admin/map">
              <Tr>Open issue map</Tr>
            </Link>
            <Link className="btn secondary" href="/citizen/notifications">
              <Tr>Notifications</Tr>
            </Link>
          </div>
          <OfficerPerformance />
          <Escalations />
          <Queue />
        </Guard>
      ) : (
        <Figures staff={false} />
      )}
    </Shell>
  );
}
