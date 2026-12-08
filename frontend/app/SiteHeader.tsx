"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ArrowUpRight, Menu, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { usePortal } from "./PortalContext";
import Brand from "./Brand";

export default function SiteHeader() {
  const { user, logout, t, language, setLanguage } = usePortal();
  const links = [
    ...(user
      ? [[t("Profile", "प्रोफ़ाइल", "प्रोफाइल"), "/profile"]]
      : [[t("Home", "होम", "मुख्यपृष्ठ"), "/"]]),
    [t("Services", "सेवाएँ", "सेवा"), "/services"],
    [t("Schemes", "योजनाएँ", "योजना"), "/schemes"],
    user
      ? user.role === "citizen"
        ? [t("Dashboard", "डैशबोर्ड", "डॅशबोर्ड"), "/citizen/dashboard"]
        : [t("Administration", "प्रशासन", "प्रशासन"), "/admin"]
      : [t("Transparency", "पारदर्शिता", "पारदर्शकता"), "/transparency"],
  ];
  const path = usePathname();
  const [open, setOpen] = useState(false);
  const header = useRef<HTMLElement>(null);
  const toggle = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setOpen(false);
        toggle.current?.focus();
      }
    }
    function onOutside(event: Event) {
      if (
        event.target instanceof Node &&
        !header.current?.contains(event.target)
      )
        setOpen(false);
    }
    document.addEventListener("keydown", onKey);
    document.addEventListener("pointerdown", onOutside);
    document.addEventListener("focusin", onOutside);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("pointerdown", onOutside);
      document.removeEventListener("focusin", onOutside);
    };
  }, [open]);

  return (
    <header className="topbar" ref={header}>
      <div className="shell nav">
        <Link href="/" aria-label="JanSetu home" onClick={() => setOpen(false)}>
          <Brand />
        </Link>
        <button
          className="mobile-menu-toggle"
          type="button"
          ref={toggle}
          aria-label={open ? "Close navigation menu" : "Open navigation menu"}
          aria-expanded={open}
          aria-controls="site-navigation"
          onClick={() => setOpen((value) => !value)}
        >
          {open ? (
            <X size={22} aria-hidden="true" />
          ) : (
            <Menu size={22} aria-hidden="true" />
          )}
        </button>
        <nav
          id="site-navigation"
          className={`links ${open ? "is-open" : ""}`}
          aria-label="Main navigation"
        >
          {links.map(([label, href]) => (
            <Link
              className="nav-link"
              key={href}
              href={href}
              aria-current={path === href ? "page" : undefined}
              onClick={() => setOpen(false)}
            >
              {label}
            </Link>
          ))}
          <select
            className="language-select"
            aria-label="Interface language"
            value={language}
            onChange={(e) => setLanguage(e.target.value as "en" | "hi" | "mr")}
          >
            <option value="en">EN</option>
            <option value="hi">हिन्दी</option>
            <option value="mr">मराठी</option>
          </select>
          {user ? (
            <button
              className="btn nav-account"
              onClick={() => {
                void logout();
                setOpen(false);
              }}
            >
              {t("Sign out", "साइन आउट", "साइन आउट")}
            </button>
          ) : (
            <Link
              className="btn nav-account"
              href="/login"
              aria-current={path === "/login" ? "page" : undefined}
              onClick={() => setOpen(false)}
            >
              {t("Sign in", "साइन इन", "साइन इन")}{" "}
              <ArrowUpRight size={15} aria-hidden="true" />
            </Link>
          )}
        </nav>
      </div>
    </header>
  );
}
