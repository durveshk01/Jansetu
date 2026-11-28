"use client";
import Tr from "./Translation";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { LocateFixed } from "lucide-react";
import { post, type Complaint } from "@/lib/api";
import { Field, Shell } from "./PortalUI";
import { Guard, usePortal } from "./PortalContext";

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
    const data = Object.fromEntries(new FormData(form));
    try {
      setResult(
        await post<Complaint>("/api/complaints", {
          ...data,
          latitude: coords.lat ? Number(coords.lat) : null,
          longitude: coords.lon ? Number(coords.lon) : null,
          affected_people: Number(data.affected_people) || 1,
        }),
      );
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
        <form className="card form" onSubmit={submit}>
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
              id="latitude"
              label="Latitude"
              type="number"
              step="any"
              min={-90}
              max={90}
              value={coords.lat}
              onChange={(e) => setCoords({ ...coords, lat: e.target.value })}
            />
            <Field
              id="longitude"
              label="Longitude"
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
          {error && (
            <p className="notice error-notice" role="alert">
              {error}
            </p>
          )}
          <button className="btn" disabled={busy}>
            {busy ? "…" : t("Submit complaint", "शिकायत भेजें", "तक्रार पाठवा")}
          </button>
        </form>
      </Guard>
    </Shell>
  );
}
