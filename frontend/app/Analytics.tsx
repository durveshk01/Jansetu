"use client";
import Tr from "./Translation";

import Link from "next/link";
import { Guard } from "./PortalContext";
import { Shell, Status, useResource } from "./PortalUI";
import { Queue } from "./ComplaintQueue";

type Report = {
  total: number;
  resolutions_with_timestamp: number;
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
  const result = useResource<Report>(
    staff ? "/api/admin/analytics" : "/api/transparency",
  );
  const r = result.data;
  return (
    <>
      <Status {...result} />
      {r && (
        <>
          <div className="stats">
            {[
              ["Requests", r.total],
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
            Resolution statistics use {r.resolutions_with_timestamp} requests
            with recorded resolution times.
          </p>
          <div className="grid2">
            <Bars
              title="Monthly category volume"
              rows={r.trends.map((x) => ({
                label: x.month + " · " + x.category,
                value: x.count,
              }))}
            />
            <Bars
              title="Hotspots · 0.1° grid"
              rows={r.hotspots.map((x) => ({ label: x.cell, value: x.count }))}
            />
          </div>
        </>
      )}
    </>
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
          </div>
          <Queue />
        </Guard>
      ) : (
        <Figures staff={false} />
      )}
    </Shell>
  );
}
