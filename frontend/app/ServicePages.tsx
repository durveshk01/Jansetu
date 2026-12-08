"use client";
import Tr from "./Translation";

import dynamic from "next/dynamic";
import { useState } from "react";
import { post, request, type MapFeature } from "@/lib/api";
import { Guard, usePortal } from "./PortalContext";
import { Shell, Status, useResource } from "./PortalUI";

const GISMap = dynamic(() => import("./GISMap"), {
  ssr: false,
  loading: () => (
    <p role="status">
      <Tr>Loading map…</Tr>
    </p>
  ),
});
type Scheme = {
  id: string;
  category: string;
  name: string;
  description: string;
  eligibility: string;
  source: string;
  verified: boolean;
  last_verified: string;
};
export function Schemes() {
  const result = useResource<Scheme[]>("/api/schemes");
  return (
    <Shell title="Government schemes">
      <Status {...result} />
      <div className="grid2">
        {result.data?.map((s) => (
          <article className="card" key={s.id}>
            <span className="badge">{s.category}</span>
            <h2>{s.name}</h2>
            <p>{s.description}</p>
            <p>{s.eligibility}</p>
            <p className="notice">
              {s.source} ·{" "}
              <Tr>{s.verified ? "Verified source" : "Fictional demo record"}</Tr> ·{" "}
              {s.last_verified}
            </p>
          </article>
        ))}
      </div>
      {result.data?.length === 0 && (
        <p>
          <a className="text-link" href="https://www.myscheme.gov.in/">
            <Tr>Find schemes on myScheme</Tr>
          </a>
        </p>
      )}
    </Shell>
  );
}
export function Assistant() {
  const { language, t } = usePortal();
  const [answer, setAnswer] = useState<{ answer: string; source: string }>();
  const [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  return (
    <Shell title={t("JanSetu assistant", "जनसेतु सहायक", "जनसेतू सहाय्यक")}>
      <form
        className="card form"
        onSubmit={async (e) => {
          e.preventDefault();
          const data = Object.fromEntries(new FormData(e.currentTarget));
          setBusy(true);
          setError("");
          try {
            setAnswer(await post("/api/ai/assistant", data));
          } catch (e) {
            setError((e as Error).message);
          } finally {
            setBusy(false);
          }
        }}
      >
        <label className="field">
          <Tr>Language</Tr>
          <select key={language} defaultValue={language} name="language">
            <option value="en">English</option>
            <option value="hi">हिन्दी</option>
            <option value="mr">मराठी</option>
          </select>
        </label>
        <label className="field">
          <Tr>Your question</Tr>
          <textarea required maxLength={4000} name="query" />
        </label>
        <button className="btn" disabled={busy}>
          {busy ? "…" : <Tr>Ask JanSetu</Tr>}
        </button>
        {answer && (
          <div className="notice" role="status">
            {answer.answer}
            <p><Tr>Source</Tr> · {answer.source}</p>
          </div>
        )}
        {error && (
          <p role="alert">
            <Tr>{error}</Tr>
          </p>
        )}
      </form>
    </Shell>
  );
}
function Inbox() {
  const [offset, setOffset] = useState(0),
    [error, setError] = useState("");
  const result = useResource<
    {
      id: string;
      message: string;
      read: boolean;
      title: string;
      created_at: string;
      email_status: string;
    }[]
  >(`/api/notifications?limit=20&offset=${offset}`);
  return (
    <>
      <Status {...result} />
      {error && (
        <p role="alert">
          <Tr>{error}</Tr>
        </p>
      )}
      <div className="grid2">
        {result.data?.map((n) => (
          <article
            className={`card notification ${n.read ? "is-read" : ""}`}
            key={n.id}
          >
            <h2>
              <Tr>{n.title}</Tr>
            </h2>
            <p>{n.message}</p>
            <small>{new Date(n.created_at).toLocaleString()}</small>
            {n.email_status !== "disabled" && (
              <p>
                <Tr>Email status</Tr> · <Tr>{n.email_status}</Tr>
              </p>
            )}
            {!n.read && (
              <button
                className="btn secondary"
                onClick={async () => {
                  try {
                    await request("/api/notifications/" + n.id + "/read", {
                      method: "PATCH",
                    });
                    result.refresh();
                  } catch (e) {
                    setError((e as Error).message);
                  }
                }}
              >
                <Tr>Mark as read</Tr>
              </button>
            )}
          </article>
        ))}
      </div>
      {result.data?.length === 0 && (
        <p>
          <Tr>No notifications on this page.</Tr>
        </p>
      )}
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
          disabled={result.data?.length !== 20}
          onClick={() => setOffset(offset + 20)}
        >
          <Tr>Next</Tr>
        </button>
      </div>
    </>
  );
}
export function Notifications() {
  return (
    <Shell title="Notifications">
      <Guard>
        <Inbox />
      </Guard>
    </Shell>
  );
}
function MapView() {
  const result = useResource<{ features: MapFeature[] }>(
    "/api/gis/complaints?limit=200",
  );
  return (
    <>
      <Status {...result} />
      {result.data && (
        <div className="card">
          <p>
              <Tr>Complaints with a location in this view</Tr> · {result.data.features.length}
          </p>
          <GISMap features={result.data.features} />
        </div>
      )}
    </>
  );
}
export function MapPage() {
  return (
    <Shell title="City issue map">
      <Guard>
        <MapView />
      </Guard>
    </Shell>
  );
}
