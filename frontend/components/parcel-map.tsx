'use client';

import L from 'leaflet';
import { useEffect } from 'react';
import { GeoJSON, MapContainer, TileLayer, useMap } from 'react-leaflet';
import type { Parcel } from '../lib/contracts';

function FitParcels({ parcels }: { parcels: Parcel[] }) {
  const map = useMap();
  useEffect(() => {
    const bounds = L.latLngBounds([]);
    parcels.forEach((parcel) => bounds.extend(L.geoJSON(parcel.geometry).getBounds()));
    if (bounds.isValid()) map.fitBounds(bounds, { padding: [28, 28], maxZoom: 16 });
  }, [map, parcels]);
  return null;
}

export default function ParcelMap({ parcels, onPick }: { parcels: Parcel[]; onPick?: (id: string) => void }) {
  return <MapContainer center={[31.55, -8.1]} zoom={11} scrollWheelZoom={false} className="leaflet-map">
    <TileLayer maxZoom={19} url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
      attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' />
    <FitParcels parcels={parcels} />
    {parcels.map((parcel) => (
      <GeoJSON key={parcel.id} data={parcel.geometry}
        style={{ color: '#1b6847', weight: 2, fillColor: '#50a875', fillOpacity: 0.55 }}
        onEachFeature={(_, layer) => {
          const label = document.createElement('span');
          label.textContent = parcel.name;
          layer.bindTooltip(label);
          if (onPick) layer.on('click', () => onPick(parcel.id));
        }} />
    ))}
  </MapContainer>;
}
