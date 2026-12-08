"use client";
import Tr, { useTranslate } from "./Translation";

import { useEffect, useState, type ReactNode } from "react";
import Link from "next/link";
import { ChevronRight } from "lucide-react";
import { request } from "@/lib/api";

export function Shell({
  title,
  description,
  children,
  account = false,
}: {
  title: string;
  description?: string;
  children: ReactNode;
  account?: boolean;
}) {
  const translate = useTranslate();
  return (
    <main
      id="main-content"
      className={`main shell ${account ? "account-page" : ""}`}
    >
      <nav className="breadcrumb" aria-label={translate("Breadcrumb")}>
        <Link href="/">
          <Tr>Home</Tr>
        </Link>
        <ChevronRight size={14} />
        <span aria-current="page">
          <Tr>{title}</Tr>
        </span>
      </nav>
      <div className="pagehead">
        <h1>
          <Tr>{title}</Tr>
        </h1>
        {description && (
          <p className="muted">
            <Tr>{description}</Tr>
          </p>
        )}
      </div>
      {children}
    </main>
  );
}

export function useResource<T>(path: string | null) {
  const [state, setState] = useState<{
    path: string;
    value?: T;
    error?: string;
  }>();
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    request<T>(path, { signal: controller.signal })
      .then((value) => {
        if (!controller.signal.aborted) setState({ path, value });
      })
      .catch((e: Error) => {
        if (!controller.signal.aborted) setState({ path, error: e.message });
      });
    return () => controller.abort();
  }, [path, revision]);
  const current = state?.path === path ? state : undefined;
  return {
    data: current?.value,
    error: current?.error,
    loading: Boolean(path && !current),
    refresh() {
      setState(undefined);
      setRevision((v) => v + 1);
    },
  };
}

export function Status({
  loading,
  error,
  refresh,
}: {
  loading: boolean;
  error?: string;
  refresh: () => void;
}) {
  if (error)
    return (
      <div className="notice error-notice" role="alert">
        <Tr>{error}</Tr>
        <button className="btn secondary" onClick={refresh}>
          <Tr>Try again</Tr>
        </button>
      </div>
    );
  return loading ? (
    <div className="card loading-state" role="status">
      <span className="spinner" />
      <Tr>Loading…</Tr>
    </div>
  ) : null;
}

export function Field({
  label,
  id,
  ...props
}: React.InputHTMLAttributes<HTMLInputElement> & {
  label: string;
  id: string;
}) {
  return (
    <div className="field">
      <label htmlFor={id}>
        <Tr>{label}</Tr>
      </label>
      <input id={id} name={id} {...props} />
    </div>
  );
}
