"use client";

import { useState, type FormEvent } from "react";
import { request, type User } from "@/lib/api";
import { Guard, usePortal } from "../PortalContext";
import { Field, Shell } from "../PortalUI";
import Tr from "../Translation";

function ProfileForm({ user }: { user: User }) {
  const { updateAccount, t } = usePortal();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  async function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const fields = new FormData(e.currentTarget);
    setBusy(true);
    setMessage("");
    setError("");
    try {
      const profile = await request<User>("/api/citizens/profile", {
        method: "PATCH",
        body: JSON.stringify({
          ...Object.fromEntries(fields),
          email_updates: fields.has("email_updates"),
        }),
      });
      updateAccount(profile);
      setMessage(t("Profile saved.", "प्रोफ़ाइल सहेजी गई।", "प्रोफाइल जतन केले."));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <form className="card form" onSubmit={save}>
      <p>{user.email}</p>
      <Field
        id="name"
        label={t("Full name", "पूरा नाम", "पूर्ण नाव")}
        defaultValue={user.name}
        required
        minLength={2}
        maxLength={120}
      />
      <Field
        id="phone"
        label={t("Phone", "फ़ोन", "फोन")}
        type="tel"
        defaultValue={user.phone}
        maxLength={30}
      />
      <div className="grid2">
        <Field
          id="city"
          label={t("City", "शहर", "शहर")}
          defaultValue={user.city}
          maxLength={100}
        />
        <Field
          id="state"
          label={t("State", "राज्य", "राज्य")}
          defaultValue={user.state}
          maxLength={100}
        />
      </div>
      {user.email_enabled && !user.email_verified && (
        <button
          type="button"
          className="btn secondary"
          disabled={busy}
          onClick={async () => {
            setBusy(true);
            setError("");
            try {
              await request("/api/auth/request-verification", {
                method: "POST",
              });
              setMessage(
                t(
                  "Check your email to verify this address.",
                  "ईमेल से अपना पता सत्यापित करें।",
                  "पत्ता पडताळण्यासाठी ईमेल तपासा.",
                ),
              );
            } catch (err) {
              setError((err as Error).message);
            } finally {
              setBusy(false);
            }
          }}
        >
          {t("Verify email address", "ईमेल पता सत्यापित करें", "ईमेल पत्ता पडताळा")}
        </button>
      )}
      {user.email_enabled && (
        <label>
          <input
            type="checkbox"
            name="email_updates"
            defaultChecked={user.email_updates}
          />{" "}
          {t(
            "Email me when there is a complaint update",
            "शिकायत पर अपडेट ईमेल करें",
            "तक्रारीचे अपडेट ईमेलने पाठवा",
          )}
        </label>
      )}
      {error && (
        <p role="alert" className="notice error-notice">
          {error}
        </p>
      )}
      {message && (
        <p role="status" className="notice">
          {message}
        </p>
      )}
      <button className="btn" disabled={busy}>
        <Tr>Save profile</Tr>
      </button>
    </form>
  );
}

export default function Profile() {
  const { user, t } = usePortal();
  return (
    <Shell title={t("My profile", "मेरी प्रोफ़ाइल", "माझे प्रोफाइल")}>
      <Guard>{user && <ProfileForm key={user.id} user={user} />}</Guard>
    </Shell>
  );
}
