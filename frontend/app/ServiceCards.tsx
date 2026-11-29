import Tr from "./Translation";
import Link from "next/link";
import {
  ArrowUpRight,
  Bell,
  BookOpen,
  Building2,
  ClipboardList,
  FilePenLine,
  LayoutDashboard,
  MessagesSquare,
  ShieldCheck,
} from "lucide-react";

const services = [
  {
    name: "Report an issue",
    href: "/citizen/report-issue",
    description: "Flag a local problem and share where it needs attention.",
    icon: FilePenLine,
    tone: "clay",
  },
  {
    name: "Track a request",
    href: "/citizen/complaints",
    description: "Follow your complaint from submission to resolution.",
    icon: ClipboardList,
    tone: "forest",
  },
  {
    name: "Explore schemes",
    href: "/schemes",
    description: "Browse schemes and find out who can apply.",
    icon: BookOpen,
    tone: "gold",
  },
  {
    name: "Ask the assistant",
    href: "/citizen/assistant",
    description: "Get answers about reporting, tracking and local services.",
    icon: MessagesSquare,
    tone: "forest",
  },
  {
    name: "Citizen dashboard",
    href: "/citizen/dashboard",
    description: "See your recent complaints and pending requests.",
    icon: LayoutDashboard,
    tone: "clay",
  },
  {
    name: "Notifications",
    href: "/citizen/notifications",
    description: "Read updates on your requests in one place.",
    icon: Bell,
    tone: "gold",
  },
  {
    name: "Audit records",
    href: "/verify-record",
    description: "Check the verification status of complaint records.",
    icon: ShieldCheck,
    tone: "gold",
  },
  {
    name: "Administration",
    href: "/admin",
    description: "Review service queues and department performance.",
    icon: Building2,
    tone: "forest",
  },
] as const;

export default function ServiceCards({
  featured = false,
}: {
  featured?: boolean;
}) {
  return (
    <div className="service-grid">
      {(featured ? services.slice(0, 3) : services).map(
        ({ name, href, description, icon: Icon, tone }) => (
          <Link href={href} key={href} className={`service-card tone-${tone}`}>
            <div className="service-top">
              <span className="iconbox">
                <Icon size={23} strokeWidth={1.7} aria-hidden="true" />
              </span>
              <ArrowUpRight
                className="service-arrow"
                size={19}
                aria-hidden="true"
              />
            </div>
            <h3>
              <Tr>{name}</Tr>
            </h3>
            <p>
              <Tr>{description}</Tr>
            </p>
          </Link>
        ),
      )}
    </div>
  );
}
