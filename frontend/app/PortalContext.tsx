"use client";
import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ApiError, request, type Session, type User } from "@/lib/api";

type Language = "en" | "hi" | "mr";
type Words = [string, string, string];
type Portal = {
  user: User | null;
  pending: boolean;
  language: Language;
  setLanguage: (language: Language) => void;
  signIn: (session: Session) => void;
  logout: () => Promise<void>;
  updateAccount: (user: User) => void;
  t: (...words: Words) => string;
};
const Context = createContext<Portal | null>(null);

export function usePortal() {
  const context = useContext(Context);
  if (!context) throw new Error("Missing portal provider");
  return context;
}

export function PortalProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [pending, setPending] = useState(true);
  const [language, saveLanguage] = useState<Language>("en");
  const [demo, setDemo] = useState<{
    demo: boolean;
    email?: string;
    password?: string;
  }>({ demo: false });
  const [failure, setFailure] = useState("");
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    const saved = localStorage.getItem("jansetu_language");
    if (saved === "hi" || saved === "mr") {
      saveLanguage(saved);
      document.documentElement.lang = saved;
    }
    function clear() {
      localStorage.removeItem("jansetu_token");
      setUser(null);
    }
    const storageChanged = (event: StorageEvent) => {
      if (event.key === "jansetu_token") window.location.reload();
    };
    window.addEventListener("storage", storageChanged);
    window.addEventListener("jansetu:expired", clear);
    const originalToken = localStorage.getItem("jansetu_token");
    if (originalToken) {
      setPending(true);
      request<User>("/api/auth/me", { signal: controller.signal })
        .then((value) => {
          if (
            !controller.signal.aborted &&
            localStorage.getItem("jansetu_token") === originalToken
          ) {
            setUser(value);
            applyLanguage(value.language);
          }
        })
        .catch((error: unknown) => {
          if (
            !controller.signal.aborted &&
            !(error instanceof ApiError && error.status === 401)
          )
            setFailure("Could not load your account.");
        })
        .finally(() => {
          if (!controller.signal.aborted) setPending(false);
        });
    } else setPending(false);
    request<typeof demo>("/api/config", { signal: controller.signal })
      .then(setDemo)
      .catch(() => {});
    return () => {
      controller.abort();
      window.removeEventListener("storage", storageChanged);
      window.removeEventListener("jansetu:expired", clear);
    };
  }, [retry]);

  function applyLanguage(value: Language) {
    if (!["en", "hi", "mr"].includes(value)) return;
    saveLanguage(value);
    localStorage.setItem("jansetu_language", value);
    document.documentElement.lang = value;
  }
  function updateAccount(value: User) {
    setUser(value);
    applyLanguage(value.language);
  }
  function setLanguage(value: Language) {
    applyLanguage(value);
    if (user) {
      request("/api/citizens/profile", {
        method: "PATCH",
        body: JSON.stringify({ language: value }),
      }).catch(() =>
        setFailure(
          "Language saved on this device. Account preference could not be updated.",
        ),
      );
    }
  }
  function signIn(session: Session) {
    localStorage.setItem("jansetu_token", session.access_token);
    setFailure("");
    updateAccount(session.user);
  }
  async function logout() {
    const token = localStorage.getItem("jansetu_token");
    try {
      await request("/api/auth/logout", { method: "POST" });
      setFailure("");
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 401))
        setFailure(
          "Signed out on this device. The server could not confirm session revocation.",
        );
    } finally {
      if (localStorage.getItem("jansetu_token") === token) {
        localStorage.removeItem("jansetu_token");
        setUser(null);
      }
    }
  }
  const t = (...words: Words) =>
    words[language === "en" ? 0 : language === "hi" ? 1 : 2];
  return (
    <Context.Provider
      value={{
        user,
        pending,
        language,
        setLanguage,
        signIn,
        logout,
        updateAccount,
        t,
      }}
    >
      {demo.demo && (
        <aside className="demo-banner">
          Fictional demo · Citizen sign-in <b>{demo.email}</b> · Password{" "}
          <b>{demo.password}</b>
        </aside>
      )}
      {failure && (
        <div className="notice error-notice" role="alert">
          {failure}
          <button
            onClick={() => {
              setFailure("");
              setRetry(retry + 1);
            }}
          >
            Try again
          </button>
        </div>
      )}
      {children}
    </Context.Provider>
  );
}

export function Guard({
  children,
  staff = false,
  citizen = false,
}: {
  children: ReactNode;
  staff?: boolean;
  citizen?: boolean;
}) {
  const { user, pending, t } = usePortal();
  const path = usePathname();
  if (pending)
    return (
      <p role="status">
        {t("Loading account…", "खाता लोड हो रहा है…", "खाते लोड होत आहे…")}
      </p>
    );
  if (!user)
    return (
      <div className="card">
        <p>
          {t(
            "Sign in to continue.",
            "जारी रखने के लिए साइन इन करें।",
            "पुढे जाण्यासाठी साइन इन करा.",
          )}
        </p>
        <Link
          className="btn"
          href={`/login?next=${encodeURIComponent(path + (typeof window !== "undefined" ? window.location.search : ""))}`}
        >
          {t("Sign in", "साइन इन", "साइन इन")}
        </Link>
      </div>
    );
  if (
    (staff && user.role === "citizen") ||
    (citizen && user.role !== "citizen")
  )
    return (
      <div className="notice" role="alert">
        {t(
          "This service is unavailable for your account role.",
          "यह सेवा इस खाते के लिए उपलब्ध नहीं है।",
          "या खात्यासाठी ही सेवा उपलब्ध नाही.",
        )}
      </div>
    );
  return <>{children}</>;
}
