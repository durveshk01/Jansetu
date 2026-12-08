"use client";

import { useEffect } from "react";
import {
  MapContainer,
  TileLayer,
  Marker,
  Popup,
  Rectangle,
  CircleMarker,
  useMap,
  useMapEvents,
} from "react-leaflet";

import "leaflet/dist/leaflet.css";

import type { MapFeature } from "@/lib/api";

import L from "leaflet";

const colors: Record<string, string> = {
  Critical: "#c62828",
  High: "#ef6c00",
  Medium: "#d4a900",
  Low: "#1976d2",
};

function icon(color: string) {
  return L.divIcon({
    className: "",
    html: `<span style="display:block;width:15px;height:15px;background:${color};border:2px solid white;border-radius:50%;box-shadow:0 1px 5px #333"></span>`,
    iconSize: [15, 15],
    iconAnchor: [7, 7],
  });
}

type Point = [number, number];

function Tiles() {
  return (
    <TileLayer
      attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
      url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
    />
  );
}

function Fit({ points }: { points: Point[] }) {
  const map = useMap();
  const boundsKey = JSON.stringify(points);
  useEffect(() => {
    const positions: Point[] = JSON.parse(boundsKey);
    if (positions.length)
      map.fitBounds(L.latLngBounds(positions), {
        maxZoom: 13,
        padding: [22, 22],
      });
  }, [map, boundsKey]);
  return null;
}

function Pick({ onPick }: { onPick: (lat: number, lon: number) => void }) {
  useMapEvents({
    click(event) {
      onPick(
        Number(event.latlng.lat.toFixed(5)),
        Number(event.latlng.wrap().lng.toFixed(5)),
      );
    },
  });
  return null;
}

export function LocationPicker({
  latitude,
  longitude,
  onPick,
}: {
  latitude: string;
  longitude: string;
  onPick: (lat: number, lon: number) => void;
}) {
  const point: Point | null =
    latitude && longitude ? [Number(latitude), Number(longitude)] : null;
  return (
    <MapContainer
      className="leaflet-map"
      center={point ?? [22.5, 79]}
      zoom={point ? 12 : 4}
      scrollWheelZoom={false}
    >
      <Tiles />
      <Pick onPick={onPick} />
      {point && <CircleMarker center={point} radius={8} />}
    </MapContainer>
  );
}

export function PublicGridMap({
  cells,
}: {
  cells: { cell: string; count: number }[];
}) {
  const boxes = cells.map((c) => {
    const [lat, lon] = c.cell.split(",").map(Number);
    const bounds: [Point, Point] = [
      [lat, lon],
      [lat + 0.1, lon + 0.1],
    ];
    return { ...c, bounds };
  });
  return (
    <MapContainer
      className="leaflet-map"
      center={[22.5, 79]}
      zoom={4}
      scrollWheelZoom={false}
    >
      <Tiles />
      <Fit points={boxes.flatMap((b) => b.bounds)} />
      {boxes.map((b) => (
        <Rectangle
          key={b.cell}
          bounds={b.bounds}
          pathOptions={{ color: "#126953" }}
        >
          <Popup>
            {b.cell} · {b.count}
          </Popup>
        </Rectangle>
      ))}
    </MapContainer>
  );
}

export default function GISMap({ features }: { features: MapFeature[] }) {
  return (
    <MapContainer
      center={[19.076, 72.877]}
      zoom={12}
      scrollWheelZoom
      className="leaflet-map"
    >
      <Tiles />
      <Fit
        points={features.map((f) => [
          f.geometry.coordinates[1],
          f.geometry.coordinates[0],
        ])}
      />
      {features.map((f) => (
        <Marker
          key={f.properties.id}
          position={[f.geometry.coordinates[1], f.geometry.coordinates[0]]}
          icon={icon(colors[f.properties.priority] || colors.Low)}
        >
          <Popup>
            <b>{f.properties.tracking_id}</b>
            <br />
            {f.properties.title}
            <br />
            {f.properties.category}
            <br />
            {f.properties.priority} · {f.properties.status}
          </Popup>
        </Marker>
      ))}
    </MapContainer>
  );
}
