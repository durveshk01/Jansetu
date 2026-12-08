"use client";
import Tr from "./Translation";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { post, type Session } from "@/lib/api";
import { usePortal } from "./PortalContext";
import { Field, Shell } from "./PortalUI";

export default function Account({ register = false }: { register?: boolean }) {
  const { signIn, t, language, pending } = usePortal();
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const title = register
    ? t("Create an account", "खाता बनाएँ", "खाते तयार करा")
    : t("Sign in", "साइन इन", "साइन इन");
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const session = await post<Session>(
        register ? "/api/auth/register" : "/api/auth/login",
        Object.fromEntries(new FormData(event.currentTarget)),
      );
      signIn(session);
      const next = new URLSearchParams(window.location.search).get("next");
      const target =
        next &&
        /^\/(citizen|officer|admin)(\/|\?|$)/.test(next) &&
        !next.includes("\\")
          ? next
          : session.user.role === "citizen"
            ? "/citizen/dashboard"
            : "/admin";
      router.replace(target);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Shell account title={title}>
      <form className="card form" method="post" onSubmit={submit}>
        {error && (
          <p className="notice error-notice" role="alert">
            {error}
          </p>
        )}
        <Field
          id="email"
          label={t("Email", "ईमेल", "ईमेल")}
          type="email"
          autoComplete="email"
          required
        />
        {register && (
          <>
            <Field
              id="name"
              label={t("Full name", "पूरा नाम", "पूर्ण नाव")}
              autoComplete="name"
              required
              minLength={2}
            />
            <Field
              id="phone"
              type="tel"
              autoComplete="tel"
              label="Phone (optional)"
            />
            <div className="grid2">
              <Field id="city" label="City" />
              <Field id="state" label="State" />
            </div>
            <label className="field">
              <Tr>Preferred language</Tr>
              <select name="language" defaultValue={language}>
                <option value="en">English</option>
                <option value="hi">हिन्दी</option>
                <option value="mr">मराठी</option>
              </select>
            </label>
          </>
        )}
        <Field
          id="password"
          label={t("Password", "पासवर्ड", "संकेतशब्द")}
          type="password"
          autoComplete={register ? "new-password" : "current-password"}
          minLength={register ? 10 : 1}
          required
        />
        <button className="btn" disabled={busy || pending}>
          {busy ? "…" : title}
        </button>
        <p className="account-switch">
          {!register && (
            <>
              <Link href="/account-action">
                {t("Forgot password?", "पासवर्ड भूल गए?", "संकेतशब्द विसरलात?")}
              </Link>
              <br />
            </>
          )}
          <Link href={register ? "/login" : "/register"}>
            <Tr>
              {register
                ? "Already have an account? Sign in"
                : "Create a citizen account"}
            </Tr>
          </Link>
        </p>
      </form>
    </Shell>
  );
}
