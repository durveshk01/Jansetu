"use client";

import Link from "next/link";
import Tr from "../Translation";
import { useEffect, useState, type FormEvent } from "react";
import { post } from "@/lib/api";
import { usePortal } from "../PortalContext";
import { Field, Shell, Status, useResource } from "../PortalUI";

type Action = { purpose: "verify" | "reset"; token: string };

export default function AccountAction() {
  const { t } = usePortal();
  const config = useResource<{ email_enabled?: boolean }>("/api/config");
  const [action, setAction] = useState<Action>();
  const [ready, setReady] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  useEffect(() => {
    const hash = new URLSearchParams(window.location.hash.slice(1));
    const token = hash.get("token"),
      purpose = hash.get("purpose");
    if (token && (purpose === "verify" || purpose === "reset")) {
      setAction({ token, purpose });
      history.replaceState(null, "", window.location.pathname);
    }
    setReady(true);
  }, []);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    setBusy(true);
    setError("");
    try {
      if (action) {
        await post("/api/auth/confirm-action", {
          ...action,
          password: data.get("password") || undefined,
        });
        setMessage(
          t(
            "Account updated. You can sign in.",
            "खाता अपडेट हुआ। अब साइन इन करें।",
            "खाते अद्ययावत झाले. आता साइन इन करा.",
          ),
        );
      } else {
        await post("/api/auth/request-reset", { email: data.get("email") });
        setMessage(
          t(
            "If the address is registered, check your email for a reset link.",
            "यदि पता पंजीकृत है, तो रीसेट लिंक के लिए ईमेल देखें।",
            "पत्ता नोंदणीकृत असल्यास रीसेट लिंकसाठी ईमेल तपासा.",
          ),
        );
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Shell
      account
      title={
        action?.purpose === "verify"
          ? t("Verify email", "ईमेल सत्यापित करें", "ईमेल पडताळा")
          : t("Reset password", "पासवर्ड रीसेट करें", "संकेतशब्द बदला")
      }
    >
      <Status {...config} />
      {ready &&
        config.data &&
        (message ? (
          <p role="status" className="notice">
            {message}
          </p>
        ) : config.data.email_enabled || action ? (
          <form className="card form" method="post" onSubmit={submit}>
            {!action && (
              <Field
                id="email"
                type="email"
                label={t("Email", "ईमेल", "ईमेल")}
                required
              />
            )}
            {action?.purpose === "reset" && (
              <Field
                id="password"
                type="password"
                autoComplete="new-password"
                minLength={10}
                required
                label={t("New password", "नया पासवर्ड", "नवीन संकेतशब्द")}
              />
            )}
            {error && (
              <p role="alert" className="notice error-notice">
                <Tr>{error}</Tr>
              </p>
            )}
            <button className="btn" disabled={busy}>
              {action
                ? t("Confirm", "पुष्टि करें", "पुष्टी करा")
                : t("Request reset link", "रीसेट लिंक माँगें", "रीसेट लिंक मागवा")}
            </button>
          </form>
        ) : (
          <p className="notice">
            {t(
              "Email recovery is unavailable on this installation.",
              "इस पोर्टल पर ईमेल से खाता पुनर्प्राप्ति उपलब्ध नहीं है।",
              "या पोर्टलवर ईमेलद्वारे खाते पुनर्प्राप्ती उपलब्ध नाही.",
            )}
          </p>
        ))}
      <Link className="text-link" href="/login">
        {t("Sign in", "साइन इन", "साइन इन")}
      </Link>
    </Shell>
  );
}
