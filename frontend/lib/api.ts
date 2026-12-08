const base = (
  process.env.NEXT_PUBLIC_API_URL ||
  (process.env.NODE_ENV === "development" ? "http://localhost:8000" : "")
).replace(/\/$/, "");

export class ApiError extends Error {
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
  readonly status: number;
}

export type Role =
  | "citizen"
  | "department_officer"
  | "department_manager"
  | "government_administrator"
  | "super_administrator";
export type User = {
  id: string;
  name: string;
  email: string;
  role: Role;
  phone: string;
  city: string;
  state: string;
  language: "en" | "hi" | "mr";
  email_updates: boolean;
  email_verified: boolean;
  email_enabled: boolean;
  department_id?: string | null;
};
export type Session = { access_token: string; user: User };
export type Complaint = {
  id: string;
  tracking_id: string;
  title: string;
  description: string;
  status: string;
  category: string;
  priority: string;
  priority_reason: string;
  department: string | null;
  department_id: string | null;
  officer_id: string | null;
  deadline: string | null;
  overdue: boolean;
  escalated: boolean;
  location_text: string;
  district: string;
  locality: string;
  created_at: string;
  sla_paused: boolean;
  next_statuses?: string[];
  recommendation?: {
    source: string;
    model_version: string;
    category: string;
    priority: string;
    subcategory: string | null;
    summary: string;
    classification_reason: string;
    confidence?: number | null;
  } | null;
  timeline_has_older?: boolean;
  timeline?: { status: string; note: string; created_at: string }[];
  feedback?: { rating: number; comment: string } | null;
};
export type PageResult = {
  items: Complaint[];
  has_more: boolean;
  limit: number;
  offset: number;
};
export type MapFeature = {
  geometry: { coordinates: [number, number] };
  properties: Pick<
    Complaint,
    "id" | "tracking_id" | "title" | "category" | "status" | "priority"
  >;
};

export async function responseFor(path: string, options: RequestInit = {}) {
  if (!base)
    throw new ApiError("The service connection has not been configured.", 0);
  const headers = new Headers(options.headers);
  const token =
    typeof window !== "undefined" &&
    window.localStorage.getItem("jansetu_token");
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (typeof options.body === "string" && !headers.has("Content-Type"))
    headers.set("Content-Type", "application/json");
  let response: Response;
  try {
    response = await fetch(base + path, {
      ...options,
      headers,
      cache: "no-store",
    });
  } catch (error) {
    if (options.signal?.aborted) throw error;
    throw new ApiError(
      "Could not reach JanSetu. Check your connection and try again.",
      0,
    );
  }
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    let detail = `Request failed (${response.status}).`;
    if (body && typeof body === "object" && "detail" in body) {
      if (typeof body.detail === "string") detail = body.detail;
      else if (Array.isArray(body.detail))
        detail = body.detail
          .map((item) =>
            typeof item?.msg === "string" ? item.msg : "Invalid field",
          )
          .join(". ");
    }
    if (
      response.status === 401 &&
      token &&
      typeof window !== "undefined" &&
      window.localStorage.getItem("jansetu_token") === token
    )
      window.dispatchEvent(new Event("jansetu:expired"));
    throw new ApiError(detail, response.status);
  }
  return response;
}

export async function request<T>(
  path: string,
  options?: RequestInit,
): Promise<T> {
  const response = await responseFor(path, options);
  return response.status === 204
    ? (undefined as T)
    : (response.json() as Promise<T>);
}

export function post<T>(path: string, data: unknown) {
  return request<T>(path, { method: "POST", body: JSON.stringify(data) });
}
