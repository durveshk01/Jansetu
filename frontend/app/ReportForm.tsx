"use client";
import Tr from "./Translation";

import dynamic from "next/dynamic";
import { useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { LocateFixed } from "lucide-react";
import { post, request, type Complaint } from "@/lib/api";
import { Field, Shell } from "./PortalUI";
import { Guard, usePortal } from "./PortalContext";

const LocationPicker = dynamic(
  () => import("./GISMap").then((m) => m.LocationPicker),
  { ssr: false },
);

export const categories = [
  "Other civic problems",
  "Roads and potholes",
  "Garbage and sanitation",
  "Water supply",
  "Drainage",
  "Electricity and streetlights",
  "Public infrastructure",
  "Traffic",
  "Pollution",
];

export default function ReportForm({ category }: { category?: string }) {
  const { t } = usePortal();
  const [result, setResult] = useState<Complaint>();
  const submission = useRef({ payload: "", key: "" });
  const [showMap, setShowMap] = useState(false);
  const [review, setReview] = useState<{
    category: string;
    source: string;
    subcategory: string | null;
    priority: string;
    department: string;
    model_version: string;
  }>();
  const [similar, setSimilar] = useState<
    { tracking_id: string; title: string }[]
  >([]);
  const [checking, setChecking] = useState(false);
  async function checkReport(form: HTMLFormElement | null) {
    if (!form || !form.reportValidity()) return;
    const fields = new FormData(form);
    const data = {
      description: fields.get("description"),
      category: fields.get("category"),
      affected_people: Number(fields.get("affected_people")) || 1,
      latitude: coords.lat ? Number(coords.lat) : null,
      longitude: coords.lon ? Number(coords.lon) : null,
    };
    setChecking(true);
    setError("");
    try {
      const [triage, matches] = await Promise.all([
        post<NonNullable<typeof review>>("/api/ai/classify-complaint", data),
        post<{ possible_duplicates: typeof similar }>(
          "/api/ai/detect-duplicates",
          data,
        ),
      ]);
      setReview(triage);
      setSimilar(matches.possible_duplicates);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setChecking(false);
    }
  }
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [locating, setLocating] = useState(false);
  const [coords, setCoords] = useState({ lat: "", lon: "" });
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    setBusy(true);
    setError("");
    setResult(undefined);
    const fields = new FormData(form);
    const file = fields.get("evidence");
    fields.delete("evidence");
    const payload = JSON.stringify({
      ...Object.fromEntries(fields),
      latitude: coords.lat ? Number(coords.lat) : null,
      longitude: coords.lon ? Number(coords.lon) : null,
      affected_people: Number(fields.get("affected_people")) || 1,
    });
    try {
      if (submission.current.payload !== payload)
        submission.current = { payload, key: crypto.randomUUID() };
      const complaint = await post<Complaint>("/api/complaints", {
        ...JSON.parse(payload),
        submission_key: submission.current.key,
      });
      setResult(complaint);
      setReview(undefined);
      setSimilar([]);
      submission.current = { payload: "", key: "" };
      if (file instanceof File && file.size > 0) {
        const body = new FormData();
        body.append("file", file);
        try {
          await request("/api/complaints/" + complaint.id + "/attachments", {
            method: "POST",
            body,
          });
        } catch (error) {
          setError(
            t(
              "Complaint saved. Open its tracking ID to retry the evidence upload.",
              "शिकायत दर्ज हुई। फ़ाइल फिर भेजने के लिए ट्रैकिंग आईडी खोलें।",
              "तक्रार नोंदली. पुरावा पुन्हा पाठवण्यासाठी ट्रॅकिंग आयडी उघडा.",
            ) +
              " " +
              (error as Error).message,
          );
        }
      }
      form.reset();
      setCoords({ lat: "", lon: "" });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  function locate() {
    if (!navigator.geolocation) {
      setError("Location unavailable. Enter it manually.");
      return;
    }
    setLocating(true);
    setError("");
    navigator.geolocation.getCurrentPosition(
      (p) => {
        setCoords({
          lat: String(p.coords.latitude),
          lon: String(p.coords.longitude),
        });
        setLocating(false);
      },
      () => {
        setError("Location unavailable. Enter it manually.");
        setLocating(false);
      },
      { timeout: 10000 },
    );
  }
  return (
    <Shell
      title={t(
        "Report a civic issue",
        "नागरिक समस्या दर्ज करें",
        "नागरी समस्या नोंदवा",
      )}
    >
      <Guard citizen>
        {result && (
          <p className="notice success-notice" role="status">
            <Tr>Complaint submitted.</Tr>{" "}
            <Link href={`/citizen/complaints/${result.id}`}>
              {result.tracking_id}
            </Link>
          </p>
        )}
        <form
          className="card form"
          onSubmit={submit}
          onChange={() => {
            setReview(undefined);
            setSimilar([]);
          }}
        >
          <Field
            id="title"
            label={t("Complaint title", "शिकायत का शीर्षक", "तक्रारीचे शीर्षक")}
            required
            minLength={5}
            maxLength={180}
          />
          <label className="field">
            {t("Description", "विवरण", "वर्णन")}
            <textarea
              name="description"
              minLength={10}
              maxLength={10000}
              required
            />
          </label>
          <div className="grid2">
            <label className="field">
              {t("Category", "श्रेणी", "श्रेणी")}
              <select
                name="category"
                defaultValue={
                  category && categories.includes(category)
                    ? category
                    : categories[0]
                }
              >
                {categories.map((c) => (
                  <option key={c} value={c}>
                    <Tr>{c}</Tr>
                  </option>
                ))}
              </select>
            </label>
            <Field
              id="affected_people"
              type="number"
              label={t("People affected", "प्रभावित लोग", "प्रभावित लोक")}
              min={1}
              max={100000}
              defaultValue={1}
            />
          </div>
          <h2 className="form-section-title">
            {t("Issue location", "समस्या का स्थान", "समस्येचे ठिकाण")}
          </h2>
          <Field
            id="location_text"
            label={t("Location description", "स्थान का विवरण", "ठिकाणाचे वर्णन")}
            maxLength={255}
          />
          <div className="grid2">
            <Field
              id="district"
              label={t("District", "ज़िला", "जिल्हा")}
              maxLength={100}
            />
            <Field
              id="locality"
              label={t("Locality", "इलाका", "परिसर")}
              maxLength={100}
            />
          </div>
          <div className="grid2">
            <Field
              id="latitude"
              label={t("Latitude", "अक्षांश", "अक्षांश")}
              type="number"
              step="any"
              min={-90}
              max={90}
              value={coords.lat}
              onChange={(e) => setCoords({ ...coords, lat: e.target.value })}
            />
            <Field
              id="longitude"
              label={t("Longitude", "देशांतर", "रेखांश")}
              type="number"
              step="any"
              min={-180}
              max={180}
              value={coords.lon}
              onChange={(e) => setCoords({ ...coords, lon: e.target.value })}
            />
          </div>
          <button
            className="btn secondary"
            type="button"
            disabled={locating}
            onClick={locate}
          >
            <LocateFixed size={16} />
            {locating
              ? "Locating…"
              : t(
                  "Use my current location",
                  "मेरा वर्तमान स्थान",
                  "माझे सध्याचे ठिकाण",
                )}
          </button>
          <button
            type="button"
            className="btn secondary"
            aria-expanded={showMap}
            onClick={() => setShowMap(!showMap)}
          >
            {t("Choose on map", "मानचित्र पर चुनें", "नकाशावर निवडा")}
          </button>
          {showMap && (
            <LocationPicker
              latitude={coords.lat}
              longitude={coords.lon}
              onPick={(lat, lon) =>
                setCoords({ lat: String(lat), lon: String(lon) })
              }
            />
          )}
          <label className="field">
            {t("Evidence (optional)", "साक्ष्य (वैकल्पिक)", "पुरावा (ऐच्छिक)")}
            <input
              name="evidence"
              type="file"
              accept="image/jpeg,image/png,image/webp,application/pdf,audio/wav,audio/webm"
            />
          </label>
          {error && (
            <p className="notice error-notice" role="alert">
              <Tr>{error}</Tr>
            </p>
          )}
          <button
            className="btn secondary"
            type="button"
            disabled={busy || checking}
            onClick={(e) => void checkReport(e.currentTarget.form)}
          >
            {t(
              "Check routing and similar reports",
              "विभाग और मिलती-जुलती शिकायतें देखें",
              "विभाग व समान तक्रारी तपासा",
            )}
          </button>
          {review && (
            <section className="notice" aria-live="polite">
              <strong>
                {t("Routing assistance", "विभाग का सुझाव", "विभागाची शिफारस")}
              </strong>
              <p>
                <Tr>{review.category}</Tr> · <Tr>{review.priority}</Tr> ·{" "}
                <Tr>{review.department}</Tr>
              </p>
              <small>
                {review.model_version} · <Tr>{review.source}</Tr>
              </small>
              {similar.length > 0 && (
                <ul>
                  {similar.map((x) => (
                    <li key={x.tracking_id}>
                      <Link href={"/citizen/complaints/" + x.tracking_id}>
                        {x.tracking_id} · {x.title}
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          )}
          <button className="btn" disabled={busy || checking}>
            {busy ? "…" : t("Submit complaint", "शिकायत भेजें", "तक्रार पाठवा")}
          </button>
        </form>
      </Guard>
    </Shell>
  );
}
