"use client";
import Tr from "./Translation";

import { useEffect, useState, type FormEvent } from "react";
import { post, request, responseFor, type Complaint } from "@/lib/api";
import AuditPanel from "./AuditPanel";
import { categories } from "./ReportForm";
import { Guard, usePortal } from "./PortalContext";
import { Shell, Status, useResource } from "./PortalUI";

type FileItem = {
  id: string;
  filename: string;
  content_type: string;
  can_delete: boolean;
};
type Option = { id: string; name: string };
type Run = (
  action: () => Promise<unknown>,
  message: string,
  form?: HTMLFormElement,
) => Promise<void>;
function StaffTools({
  caseData: c,
  run,
  busy,
  revision,
}: {
  caseData: Complaint;
  run: Run;
  busy: boolean;
  revision: number;
}) {
  const { user } = usePortal();
  const [department, setDepartment] = useState(c.department_id || "");
  const [statusChoice, setStatusChoice] = useState("");
  const status = c.next_statuses?.includes(statusChoice)
    ? statusChoice
    : c.next_statuses?.[0] || "";
  const departments = useResource<Option[]>("/api/departments");
  const selfAssignment = user?.role === "department_officer";
  const officers = useResource<Option[]>(
    department && !selfAssignment
      ? `/api/admin/officers?department_id=${encodeURIComponent(department)}`
      : null,
  );
  const officerOptions = selfAssignment ? [user] : officers.data || [];
  const base = `/api/admin/complaints/${c.id}`;
  const comments = useResource<{ id: string; text: string }[]>(
    base + "/comments?revision=" + revision,
  );
  function submit(
    e: FormEvent<HTMLFormElement>,
    path: string,
    message: string,
  ) {
    e.preventDefault();
    const form = e.currentTarget;
    const data = Object.fromEntries(new FormData(form));
    void run(
      () =>
        post(path, {
          ...data,
          ...("officer_id" in data
            ? { officer_id: data.officer_id || null }
            : {}),
        }),
      message,
      form,
    );
  }
  return (
    <>
      {c.overdue && !c.escalated && (
        <button
          className="btn"
          disabled={busy}
          onClick={() =>
            void run(() => post(base + "/escalate", {}), "Escalated")
          }
        >
          <Tr>Escalate complaint</Tr>
        </button>
      )}
      <div className="grid2">
        <form
          className="card form"
          onSubmit={(e) => submit(e, base + "/assign", "Assignment saved.")}
        >
          <h2>
            <Tr>Assignment</Tr>
          </h2>
          <Status {...departments} />
          <label className="field">
            <Tr>Department</Tr>
            <select
              required
              value={department}
              name="department_id"
              onChange={(e) => setDepartment(e.target.value)}
            >
              <option value="">
                <Tr>Choose department</Tr>
              </option>
              {departments.data
                ?.filter(
                  (d) =>
                    !user?.role.startsWith("department_") ||
                    d.id === user.department_id,
                )
                .map((d) => (
                  <option key={d.id} value={d.id}>
                    <Tr>{d.name}</Tr>
                  </option>
                ))}
            </select>
          </label>
          <Status {...officers} />
          <label className="field">
            <Tr>Officer</Tr>
            <select
              key={
                department +
                "-" +
                (selfAssignment || officers.data ? "ready" : "loading")
              }
              name="officer_id"
              defaultValue={
                user?.role === "department_officer"
                  ? user.id
                  : c.officer_id || ""
              }
            >
              {user?.role !== "department_officer" && (
                <option value="">
                  <Tr>Department queue</Tr>
                </option>
              )}
              {officerOptions.map((o) => (
                <option value={o.id} key={o.id}>
                  {o.name}
                </option>
              ))}
            </select>
          </label>
          <button
            className="btn"
            disabled={
              busy ||
              !department ||
              !departments.data ||
              (!selfAssignment && !officers.data)
            }
          >
            <Tr>Assign complaint</Tr>
          </button>
        </form>
        {(c.next_statuses?.length || 0) > 0 && (
          <form
            className="card form"
            onSubmit={(e) =>
              submit(
                e,
                `/api/complaints/${c.id}/update-status`,
                "Status updated.",
              )
            }
          >
            <h2>
              <Tr>Update status</Tr>
            </h2>
            <label className="field">
              <Tr>Next status</Tr>
              <select
                key={c.status}
                name="status"
                value={status}
                onChange={(e) => setStatusChoice(e.target.value)}
              >
                {c.next_statuses?.map((s) => (
                  <option key={s} value={s}>
                    <Tr>{s}</Tr>
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              <Tr>Public note</Tr>
              <textarea
                name="note"
                required={[
                  "RESOLVED",
                  "REJECTED",
                  "AWAITING INFORMATION",
                ].includes(status)}
                maxLength={2000}
              />
            </label>
            <button className="btn" disabled={busy}>
              <Tr>Save status</Tr>
            </button>
          </form>
        )}
      </div>
      <div className="grid2">
        <form
          className="card form"
          onSubmit={(e) =>
            submit(e, base + "/comments", "Internal comment added.")
          }
        >
          <h2>
            <Tr>Internal comments</Tr>
          </h2>
          <Status {...comments} />
          {comments.data?.map((n) => (
            <p key={n.id}>{n.text}</p>
          ))}
          <label className="field">
            <Tr>Staff-only note</Tr>
            <textarea required maxLength={2000} name="text" />
          </label>
          <button className="btn" disabled={busy}>
            <Tr>Add comment</Tr>
          </button>
        </form>
        {!["RESOLVED", "CLOSED", "MERGED", "REJECTED"].includes(c.status) && (
          <form
            className="card form"
            onSubmit={(e) =>
              submit(e, base + "/classification", "Review saved.")
            }
          >
            <h2>
              <Tr>Review classification</Tr>
            </h2>
            {c.recommendation && (
              <div className="notice">
                <strong>
                  <Tr>Original recommendation</Tr>
                </strong>
                <p>
                  <Tr>{c.recommendation.category}</Tr>
                  {c.recommendation.subcategory && (
                    <> · <Tr>{c.recommendation.subcategory}</Tr></>
                  )}{" "}
                  · <Tr>{c.recommendation.source}</Tr> ·{" "}
                  {c.recommendation.model_version}
                </p>
                {typeof c.recommendation.confidence === "number" && (
                  <p>
                    <Tr>Model score</Tr> ·{" "}
                    {c.recommendation.confidence.toFixed(2)}
                  </p>
                )}
                {c.recommendation.summary && (
                  <p>
                    <Tr>Original text excerpt</Tr> · {c.recommendation.summary}
                  </p>
                )}
              </div>
            )}
            <label className="field">
              <Tr>Category</Tr>
              <select name="category" defaultValue={c.category}>
                {categories.map((cat) => (
                  <option value={cat} key={cat}>
                    <Tr>{cat}</Tr>
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              <Tr>Priority</Tr>
              <select name="priority" defaultValue={c.priority}>
                {["Low", "Medium", "High", "Critical"].map((p) => (
                  <option key={p} value={p}>
                    <Tr>{p}</Tr>
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              <Tr>Review reason</Tr>
              <textarea name="reason" required maxLength={1000} />
            </label>
            <button className="btn" disabled={busy}>
              <Tr>Save review</Tr>
            </button>
          </form>
        )}
        {user?.role !== "department_officer" && (
          <form
            className="card form"
            onSubmit={(e) => submit(e, base + "/merge", "Duplicate merged.")}
          >
            <h2>
              <Tr>Merge duplicate</Tr>
            </h2>
            <label className="field">
              <Tr>Tracking ID of active complaint</Tr>
              <input name="target_id" required />
            </label>
            <button className="btn" disabled={busy}>
              <Tr>Merge into complaint</Tr>
            </button>
          </form>
        )}
      </div>
    </>
  );
}

function Detail({ id }: { id: string }) {
  const { user, t } = usePortal();
  const base = `/api/complaints/${encodeURIComponent(id)}`;
  const [rev, setRev] = useState(0);
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [message, setMessage] = useState("");
  const [timelineOffset, setTimelineOffset] = useState(0);
  const record = useResource<Complaint>(
    base + "?timeline_offset=" + timelineOffset + "&revision=" + rev,
  );
  const files = useResource<FileItem[]>(base + "/attachments?revision=" + rev);
  const [preview, setPreview] = useState<{
    url: string;
    name: string;
    type: string;
  }>();
  useEffect(
    () => () => {
      if (preview) URL.revokeObjectURL(preview.url);
    },
    [preview],
  );
  const run: Run = async (action, success, form) => {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await action();
      form?.reset();
      setMessage(success);
      setRev((v) => v + 1);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  function submit(
    e: FormEvent<HTMLFormElement>,
    path: string,
    success: string,
  ) {
    e.preventDefault();
    const form = e.currentTarget;
    const data = Object.fromEntries(new FormData(form));
    void run(
      () =>
        post(base + path, {
          ...data,
          ...("rating" in data ? { rating: Number(data.rating) } : {}),
        }),
      success,
      form,
    );
  }
  async function showFile(file: FileItem) {
    try {
      const blob = await (
        await responseFor(base + "/attachments/" + file.id)
      ).blob();
      setPreview({
        url: URL.createObjectURL(blob),
        name: file.filename,
        type: file.content_type,
      });
    } catch (e) {
      setError((e as Error).message);
    }
  }
  const c = record.data;
  return (
    <div className="detail-stack">
      <Status {...record} />
      {error && (
        <p role="alert" className="notice error-notice">
          <Tr>{error}</Tr>
        </p>
      )}
      {message && (
        <p role="status" className="notice">
          <Tr>{message}</Tr>
        </p>
      )}
      {c && (
        <>
          <article className="card">
            <span className="badge">
              <Tr>{c.status}</Tr>
            </span>{" "}
            {c.overdue && (
              <span className="badge red">
                <Tr>Overdue</Tr>
              </span>
            )}
            {c.escalated && (
              <span className="badge orange">
                <Tr>Escalated</Tr>
              </span>
            )}
            <h2>{c.title}</h2>
            <p>{c.description}</p>
            <p className="muted">
              {c.tracking_id} · <Tr>{c.category}</Tr> ·{" "}
              <Tr>{c.department || "Department review pending"}</Tr>
            </p>
            <p>
              <Tr>Submitted on</Tr> · {new Date(c.created_at).toLocaleString()}
            </p>
            {(c.location_text || c.locality || c.district) && (
              <p>
                {[c.location_text, c.locality, c.district]
                  .filter(Boolean)
                  .join(", ")}
              </p>
            )}
            {c.sla_paused && (
              <p className="notice">
                <Tr>SLA paused while awaiting information</Tr>
              </p>
            )}
            {c.deadline && !c.sla_paused && (
              <p>
                <Tr>SLA deadline</Tr> · {new Date(c.deadline).toLocaleString()}
              </p>
            )}
            <p className="notice">
              <Tr>Priority assessment</Tr> · <Tr>{c.priority}</Tr>
            </p>
            <h2>{t("Status timeline", "स्थिति इतिहास", "स्थितीचा इतिहास")}</h2>
            <ol className="timeline">
              {c.timeline?.map((h, i) => (
                <li className="item" key={i}>
                  <b>
                    <Tr>{h.status}</Tr>
                  </b>
                  <p>{h.note}</p>
                  <small>{new Date(h.created_at).toLocaleString()}</small>
                </li>
              ))}
            </ol>
            {(timelineOffset > 0 || c.timeline_has_older) && (
              <div className="pagination">
                <button
                  className="btn secondary"
                  disabled={!c.timeline_has_older}
                  onClick={() => setTimelineOffset(timelineOffset + 50)}
                >
                  <Tr>Older updates</Tr>
                </button>
                <button
                  className="btn secondary"
                  disabled={!timelineOffset}
                  onClick={() => setTimelineOffset(timelineOffset - 50)}
                >
                  <Tr>Newer updates</Tr>
                </button>
              </div>
            )}
          </article>
          {user?.role !== "citizen" && (
            <StaffTools caseData={c} run={run} busy={busy} revision={rev} />
          )}
          {(user?.role !== "citizen" ||
            c.status === "AWAITING INFORMATION") && (
            <form
              className="card form"
              onSubmit={(e) => submit(e, "/updates", "Update saved.")}
            >
              <label className="field">
                <Tr>Citizen-visible update</Tr>
                <textarea name="reason" required maxLength={2000} />
              </label>
              <button className="btn" disabled={busy}>
                <Tr>Send update</Tr>
              </button>
            </form>
          )}
          <div className="grid2">
            <section className="card">
              <h2>
                <Tr>Attachments</Tr>
              </h2>
              <Status {...files} />
              {files.data?.length === 0 && (
                <p className="muted">
                  <Tr>No attachments yet.</Tr>
                </p>
              )}
              {files.data?.map((f) => (
                <div key={f.id}>
                  <button className="text-link" onClick={() => showFile(f)}>
                    {f.filename}
                  </button>
                  {f.can_delete && (
                    <button
                      className="text-link"
                      disabled={busy}
                      onClick={() => {
                        if (
                          window.confirm(
                            t(
                              "Withdraw this evidence?",
                              "यह साक्ष्य हटाएँ?",
                              "हा पुरावा मागे घ्यायचा?",
                            ),
                          )
                        )
                          void run(async () => {
                            await request(base + "/attachments/" + f.id, {
                              method: "DELETE",
                            });
                            setPreview(undefined);
                          }, "Evidence withdrawn.");
                      }}
                    >
                      <Tr>Withdraw evidence</Tr>
                    </button>
                  )}
                </div>
              ))}
              {preview && (
                <div className="file-preview">
                  {preview.type.startsWith("image/") && (
                    <img src={preview.url} alt={preview.name} />
                  )}
                  <a
                    className="text-link"
                    download={preview.name}
                    href={preview.url}
                  >
                    <Tr>Download</Tr> {preview.name}
                  </a>
                </div>
              )}
              <form
                className="form"
                onSubmit={(e) => {
                  e.preventDefault();
                  const form = e.currentTarget;
                  const body = new FormData(form);
                  void run(
                    () =>
                      request(base + "/attachments", { method: "POST", body }),
                    "Attachment uploaded.",
                    form,
                  );
                }}
              >
                <label className="field">
                  <Tr>Add evidence</Tr>
                  <input
                    type="file"
                    name="file"
                    required
                    accept="image/jpeg,image/png,image/webp,application/pdf,audio/webm,audio/wav"
                  />
                </label>
                <button className="btn secondary" disabled={busy}>
                  <Tr>Upload</Tr>
                </button>
              </form>
            </section>
            <AuditPanel key={rev} id={id} />
          </div>
          {user?.role === "citizen" &&
            ["RESOLVED", "CLOSED"].includes(c.status) && (
              <div className="grid2">
                <form
                  className="card form"
                  onSubmit={(e) => submit(e, "/feedback", "Feedback saved.")}
                >
                  <h2>
                    <Tr>Rate the resolution</Tr>
                  </h2>
                  <label className="field">
                    <Tr>Stars</Tr>
                    <select
                      name="rating"
                      defaultValue={c.feedback?.rating || 5}
                    >
                      {[1, 2, 3, 4, 5].map((n) => (
                        <option value={n} key={n}>
                          {"★".repeat(n)} · {n}/5
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="field">
                    <Tr>Comment</Tr>
                    <textarea
                      name="comment"
                      defaultValue={c.feedback?.comment}
                    />
                  </label>
                  <button className="btn" disabled={busy}>
                    <Tr>Save feedback</Tr>
                  </button>
                </form>
                <form
                  className="card form"
                  onSubmit={(e) => submit(e, "/reopen", "Complaint reopened.")}
                >
                  <h2>
                    <Tr>Reopen complaint</Tr>
                  </h2>
                  <label className="field">
                    <Tr>Reason</Tr>
                    <textarea name="reason" required />
                  </label>
                  <button className="btn secondary" disabled={busy}>
                    <Tr>Reopen complaint</Tr>
                  </button>
                </form>
              </div>
            )}
        </>
      )}
    </div>
  );
}

export default function ComplaintDetail({
  id,
  staff = false,
}: {
  id: string;
  staff?: boolean;
}) {
  return (
    <Shell title="Complaint details">
      <Guard staff={staff}>
        <Detail id={id} />
      </Guard>
    </Shell>
  );
}
