import Tr from "./Translation";
import Link from "next/link";
import {
  ArrowRight,
  BookOpenCheck,
  CheckCheck,
  Compass,
  FilePenLine,
  Layers,
  Lightbulb,
  MapPinned,
  Route,
  Waves,
} from "lucide-react";
import ServiceCards from "./ServiceCards";

const mapShortcuts = [
  {
    position: "lighting",
    label: "Street lighting",
    category: "Electricity and streetlights",
    icon: Lightbulb,
  },
  {
    position: "road",
    label: "Road repair",
    category: "Roads and potholes",
    icon: Route,
  },
  {
    position: "water",
    label: "Water supply",
    category: "Water supply",
    icon: Waves,
  },
] as const;

const steps = [
  {
    title: "Describe the issue",
    text: "Add a short description and a location so the service team knows where to look.",
    icon: FilePenLine,
  },
  {
    title: "Get a tracking ID",
    text: "Your report receives a reference while the team reviews its category and priority.",
    icon: BookOpenCheck,
  },
  {
    title: "Follow the updates",
    text: "Open your complaint timeline to see department changes and progress.",
    icon: CheckCheck,
  },
];

export default function Home() {
  return (
    <main id="main-content" className="shell home">
      <section className="hero" aria-labelledby="hero-title">
        <div className="hero-copy">
          <div className="hero-kicker">
            <span aria-hidden="true" /> <Tr>Citizen portal</Tr>
          </div>
          <h1 id="hero-title">
            <Tr>Your city.</Tr>
            <br />
            <em>
              <Tr>Your voice.</Tr>
            </em>
          </h1>
          <p>
            <Tr>
              Report local issues, track progress and discover public services
              for your community.
            </Tr>
          </p>
          <div className="hero-actions">
            <Link className="btn primary-hero" href="/citizen/report-issue">
              <MapPinned size={17} aria-hidden="true" />
              <Tr>Report an issue</Tr>
            </Link>
            <Link className="btn outline-hero" href="/citizen/complaints">
              <Tr>Track a request</Tr>{" "}
              <ArrowRight size={15} aria-hidden="true" />
            </Link>
          </div>
        </div>
        <div
          className="hero-map"
          role="group"
          aria-label="Report an issue by category"
        >
          <span className="map-key">
            <Layers size={13} aria-hidden="true" /> <Tr>Neighbourhood map</Tr>
          </span>
          <span className="north" aria-hidden="true">
            N<i />
          </span>
          {mapShortcuts.map(({ position, label, category, icon: Icon }) => (
            <Link
              key={position}
              className={`map-marker marker-${position}`}
              href={`/citizen/report-issue?category=${encodeURIComponent(category)}`}
              aria-label={`Report an issue with ${label.toLowerCase()}`}
            >
              <span className="marker-symbol">
                <Icon size={16} strokeWidth={2} aria-hidden="true" />
              </span>
              <span className="marker-label">
                <Tr>{label}</Tr>
              </span>
            </Link>
          ))}
          <span className="map-caption">
            <Tr>Illustrative map</Tr>
          </span>
        </div>
      </section>

      <section className="home-section" aria-labelledby="service-title">
        <div className="section-heading">
          <div>
            <div className="eyebrow">
              <span aria-hidden="true" /> <Tr>Citizen services</Tr>
            </div>
            <h2 id="service-title">
              <Tr>How can we help?</Tr>
            </h2>
          </div>
          <Link className="text-link" href="/services">
            <Tr>View all services</Tr>{" "}
            <ArrowRight size={16} aria-hidden="true" />
          </Link>
        </div>
        <ServiceCards featured />
      </section>

      <section className="how-section" aria-labelledby="how-title">
        <div className="section-heading">
          <div>
            <div className="eyebrow">
              <span aria-hidden="true" /> <Tr>How it works</Tr>
            </div>
            <h2 id="how-title">
              <Tr>From report to resolution.</Tr>
            </h2>
          </div>
        </div>
        <ol className="steps">
          {steps.map(({ title, text, icon: Icon }) => (
            <li key={title}>
              <Icon size={20} aria-hidden="true" />
              <div>
                <h3>
                  <Tr>{title}</Tr>
                </h3>
                <p>
                  <Tr>{text}</Tr>
                </p>
              </div>
            </li>
          ))}
        </ol>
      </section>
      <aside className="help-strip">
        <Compass size={25} aria-hidden="true" />
        <p>
          <Tr>Need help finding a service?</Tr>
        </p>
        <Link href="/citizen/assistant" className="text-link">
          <Tr>Ask the assistant</Tr> <ArrowRight size={16} aria-hidden="true" />
        </Link>
      </aside>
    </main>
  );
}
