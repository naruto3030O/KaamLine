import 'leaflet/dist/leaflet.css'
import { useEffect } from 'react'
import { CircleMarker, MapContainer, TileLayer, useMap } from 'react-leaflet'
import { useI18n } from '@/lib/i18n'

function Recenter({ lat, lng }: { lat: number; lng: number }) {
  const map = useMap()
  useEffect(() => { map.setView([lat, lng], 11) }, [lat, lng, map])
  return null
}

/** OpenStreetMap map with one marker. Attribution is required by the OSM tile licence. */
export function PinMap({ lat, lng, label }: { lat: number; lng: number; label: string }) {
  const { t } = useI18n()
  return (
    <div role="img" aria-label={t('mapOf', { place: label })} className="isolate h-64 overflow-hidden rounded-card border border-accent/20">
      <MapContainer center={[lat, lng]} zoom={11} scrollWheelZoom={false} className="h-full w-full">
        <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" />
        <CircleMarker center={[lat, lng]} radius={10} pathOptions={{ color: '#ae3333', fillColor: '#ae3333', fillOpacity: 0.7 }} />
        <Recenter lat={lat} lng={lng} />
      </MapContainer>
    </div>
  )
}
