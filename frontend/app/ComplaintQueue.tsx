"use client";
import Tr from "./Translation";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { type PageResult } from "@/lib/api";
import { categories } from "./ReportForm";
import { Guard, usePortal } from "./PortalContext";
import { Shell, Status, useResource } from "./PortalUI";

const statuses = [
  "SUBMITTED",
  "RECEIVED",
  "AWAITING INFORMATION",
  "UNDER REVIEW",
  "VERIFIED",
  "ASSIGNED",
  "IN PROGRESS",
  "RESOLVED",
  "CLOSED",
  "REJECTED",
  "REOPENED",
  "MERGED",
];

export function Queue({ dashboard = false }: { dashboard?: boolean }) {
  const { t, user } = usePortal();
  const [filters, setFilters] = useState("");
  const [offset, setOffset] = useState(0);
  const result = useResource<PageResult>(
    `/api/complaints?limit=20&offset=${offset}&${filters}`,
  );
  const metrics = useResource<{
    total: number;
    pending: number;
    resolved: number;
    overdue: number;
  }>(dashboard ? "/api/citizens/dashboard" : null);
  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const params = new URLSearchParams();
    for (const [key, value] of fields)
      if (typeof value === "string" && value.trim())
        params.set(key, value.trim());
    setFilters(params.toString());
    setOffset(0);
  }
  return (
    <>
      {dashboard && (
        <>
          <Status {...metrics} />
          {metrics.data && (
            <div className="stats">
              {Object.entries(metrics.data)
                .filter(([key]) =>
                  ["total", "pending", "resolved", "overdue"].includes(key),
                )
                .map(([key, count]) => (
                  <div className="card stat" key={key}>
                    <span>
                      <Tr>{key}</Tr>
                    </span>
                    <strong>{count}</strong>
                  </div>
                ))}
            </div>
          )}
        </>
      )}
      {dashboard && (
        <div className="quick">
          <Link className="btn" href="/citizen/report-issue">
            <Tr>Report an issue</Tr>
          </Link>
          <Link className="btn secondary" href="/citizen/notifications">
            <Tr>Notifications</Tr>
          </Link>
          <Link className="btn secondary" href="/citizen/assistant">
            <Tr>Ask the assistant</Tr>
          </Link>
        </div>
      )}
      <form className="queue-filters" onSubmit={search}>
        <label className="field">
          {t("Search complaints", "शिकायत खोजें", "तक्रार शोधा")}
          <input
            type="search"
            name="search"
            placeholder="Title or tracking ID"
          />
        </label>
        <label className="field">
          <Tr>Status</Tr>
          <select name="status">
            <option value="">
              <Tr>All statuses</Tr>
            </option>
            {statuses.map((s) => (
              <option key={s} value={s}>
                <Tr>{s}</Tr>
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <Tr>Category</Tr>
          <select name="category">
            <option value="">
              <Tr>All categories</Tr>
            </option>
            {categories.map((s) => (
              <option key={s} value={s}>
                <Tr>{s}</Tr>
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <Tr>District</Tr>
          <input name="district" maxLength={100} />
        </label>
        <label className="field">
          <Tr>Locality</Tr>
          <input name="locality" maxLength={100} />
        </label>
        <button className="btn">
          <Tr>Apply filters</Tr>
        </button>
      </form>
      <Status {...result} />
      {result.data && (
        <>
          <div className="card tablewrap">
            {result.data.items.length === 0 ? (
              <p>
                <Tr>No complaints match this view.</Tr>
              </p>
            ) : (
              <table className="table">
                <caption className="sr-only">
                  <Tr>Complaint queue</Tr>
                </caption>
                <thead>
                  <tr>
                    {[
                      "Request",
                      "Category",
                      "Department",
                      "Priority",
                      "Status",
                    ].map((h) => (
                      <th key={h} scope="col">
                        <Tr>{h}</Tr>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {result.data.items.map((c) => (
                    <tr key={c.id}>
                      <td>
                        <Link
                          href={`/${user?.role === "citizen" ? "citizen" : "officer"}/complaints/${c.id}`}
                        >
                          {c.title}
                        </Link>
                        <br />
                        <small>{c.tracking_id}</small>
                      </td>
                      <td>
                        <Tr>{c.category}</Tr>
                      </td>
                      <td>
                        <Tr>{c.department || "Awaiting assignment"}</Tr>
                      </td>
                      <td>
                        <Tr>{c.priority}</Tr>
                      </td>
                      <td>
                        <span className="badge">
                          <Tr>{c.status}</Tr>
                        </span>{" "}
                        {c.overdue && (
                          <span className="badge red">
                            <Tr>Overdue</Tr>
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
          <div className="pagination">
            <button
              className="btn secondary"
              disabled={!offset}
              onClick={() => setOffset(offset - 20)}
            >
              <Tr>Previous</Tr>
            </button>
            <span>
              <Tr>Page</Tr> {offset / 20 + 1}
            </span>
            <button
              className="btn secondary"
              disabled={!result.data.has_more}
              onClick={() => setOffset(offset + 20)}
            >
              <Tr>Next</Tr>
            </button>
          </div>
        </>
      )}
    </>
  );
}

export default function ComplaintQueue({
  staff = false,
  dashboard = false,
}: {
  staff?: boolean;
  dashboard?: boolean;
}) {
  const { t } = usePortal();
  return (
    <Shell
      title={
        staff
          ? "Department queue"
          : dashboard
            ? t("Citizen dashboard", "नागरिक डैशबोर्ड", "नागरिक डॅशबोर्ड")
            : t("My complaints", "मेरी शिकायतें", "माझ्या तक्रारी")
      }
    >
      <Guard staff={staff}>
        <Queue dashboard={dashboard} />
      </Guard>
    </Shell>
  );
}
