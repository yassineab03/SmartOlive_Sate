'use client';

import L from 'leaflet';
import { useEffect } from 'react';
import { GeoJSON, MapContainer, TileLayer, useMap } from 'react-leaflet';
import type { Parcel } from '../lib/contracts';

function FitParcels({ parcels, selectedId }: { parcels: Parcel[]; selectedId?: string }) {
  const map = useMap();
  useEffect(() => {
    const bounds = L.latLngBounds([]);
    const selected = parcels.find(parcel => parcel.id === selectedId);
    (selected ? [selected] : parcels).forEach((parcel) => bounds.extend(L.geoJSON(parcel.geometry).getBounds()));
    if (bounds.isValid()) map.fitBounds(bounds, { padding: [28, 28], maxZoom: 16 });
  }, [map, parcels, selectedId]);
  return null;
}

export default function ParcelMap({ parcels, onPick, selectedId }: { parcels: Parcel[]; onPick?: (id: string) => void; selectedId?: string }) {
  return <MapContainer center={[31.55, -8.1]} zoom={11} scrollWheelZoom={false} className="leaflet-map">
    <TileLayer maxZoom={19} url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
      attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' />
    <FitParcels parcels={parcels} selectedId={selectedId} />
    {parcels.map((parcel) => (
      <GeoJSON key={parcel.id} data={parcel.geometry}
        style={{ color: parcel.id === selectedId ? '#926c23' : '#287153', weight: parcel.id === selectedId ? 3 : 2, fillColor: parcel.id === selectedId ? '#dfba5b' : '#79a987', fillOpacity: 0.45 }}
        onEachFeature={(_, layer) => {
          const label = document.createElement('span');
          label.textContent = parcel.name;
          layer.bindTooltip(label);
          if (onPick) layer.on('click', () => onPick(parcel.id));
        }} />
    ))}
  </MapContainer>;
}
