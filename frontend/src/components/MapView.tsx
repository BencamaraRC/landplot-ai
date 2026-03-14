import { useEffect, useRef, useCallback } from 'react';
import mapboxgl from 'mapbox-gl';
import type { GeoJSONFeatureCollection } from '../types/site';

interface MapViewProps {
  geojson: GeoJSONFeatureCollection;
  selectedId: string | null;
  onSelect: (id: string) => void;
  onBoundsChange?: (bounds: { sw_lat: number; sw_lng: number; ne_lat: number; ne_lng: number }) => void;
  mapboxToken: string;
}

const TIER_COLORS: Record<string, string> = {
  Excellent: '#059669',
  Good: '#2563eb',
  Fair: '#d97706',
  Low: '#9ca3af',
};

// Generate a location pin SVG as a data URL
function createPinImage(color: string): Promise<HTMLImageElement> {
  const svg = `
    <svg xmlns="http://www.w3.org/2000/svg" width="28" height="36" viewBox="0 0 28 36">
      <defs>
        <filter id="shadow" x="-20%" y="-10%" width="140%" height="130%">
          <feDropShadow dx="0" dy="1" stdDeviation="1.5" flood-color="#000" flood-opacity="0.3"/>
        </filter>
      </defs>
      <path d="M14 0C6.268 0 0 6.268 0 14c0 10.5 14 22 14 22s14-11.5 14-22C28 6.268 21.732 0 14 0z"
            fill="${color}" filter="url(#shadow)" stroke="#fff" stroke-width="1.5"/>
      <circle cx="14" cy="13" r="5.5" fill="#fff"/>
    </svg>`;
  return new Promise((resolve) => {
    const img = new Image(28, 36);
    img.onload = () => resolve(img);
    img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
  });
}

export function MapView({ geojson, selectedId, onSelect, onBoundsChange, mapboxToken }: MapViewProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<mapboxgl.Map | null>(null);
  const popupRef = useRef<mapboxgl.Popup | null>(null);

  const handleBoundsChange = useCallback(() => {
    if (!mapRef.current || !onBoundsChange) return;
    const bounds = mapRef.current.getBounds();
    if (!bounds) return;
    onBoundsChange({
      sw_lat: bounds.getSouth(),
      sw_lng: bounds.getWest(),
      ne_lat: bounds.getNorth(),
      ne_lng: bounds.getEast(),
    });
  }, [onBoundsChange]);

  useEffect(() => {
    if (!containerRef.current || !mapboxToken) return;

    mapboxgl.accessToken = mapboxToken;

    const map = new mapboxgl.Map({
      container: containerRef.current,
      style: 'mapbox://styles/mapbox/light-v11',
      center: [-1.8904, 52.4862],
      zoom: 6,
    });

    map.addControl(new mapboxgl.NavigationControl(), 'top-right');

    map.on('load', async () => {
      // Load pin images for each tier
      const tiers = ['Excellent', 'Good', 'Fair', 'Low'] as const;
      for (const tier of tiers) {
        const img = await createPinImage(TIER_COLORS[tier]);
        map.addImage(`pin-${tier}`, img, { sdf: false });
      }

      map.addSource('sites', {
        type: 'geojson',
        data: geojson as unknown as GeoJSON.FeatureCollection,
      });

      // Pin icon layer
      map.addLayer({
        id: 'sites-pins',
        type: 'symbol',
        source: 'sites',
        layout: {
          'icon-image': [
            'match', ['get', 'tier'],
            'Excellent', 'pin-Excellent',
            'Good', 'pin-Good',
            'Fair', 'pin-Fair',
            'pin-Low',
          ],
          'icon-size': [
            'interpolate', ['linear'], ['zoom'],
            4, 0.7,
            8, 1.0,
            12, 1.3,
          ],
          'icon-anchor': 'bottom',
          'icon-allow-overlap': true,
          'icon-ignore-placement': false,
          'icon-padding': 2,
          'text-field': ['concat', ['get', 'score'], ''],
          'text-size': 10,
          'text-offset': [0, 0.4],
          'text-anchor': 'top',
          'text-allow-overlap': true,
          'text-optional': true,
        },
        paint: {
          'text-color': [
            'match', ['get', 'tier'],
            'Excellent', TIER_COLORS.Excellent,
            'Good', TIER_COLORS.Good,
            'Fair', TIER_COLORS.Fair,
            TIER_COLORS.Low,
          ],
          'text-halo-color': '#ffffff',
          'text-halo-width': 1.5,
        },
      });

      // Click handler
      map.on('click', 'sites-pins', (e) => {
        if (e.features && e.features[0]) {
          const props = e.features[0].properties;
          if (props?.id) onSelect(props.id);
        }
      });

      // Hover popup
      map.on('mouseenter', 'sites-pins', (e) => {
        map.getCanvas().style.cursor = 'pointer';
        if (e.features && e.features[0]) {
          const coords = (e.features[0].geometry as GeoJSON.Point).coordinates.slice() as [number, number];
          const props = e.features[0].properties;

          const cost = props?.estimated_land_cost
            ? `£${Number(props.estimated_land_cost).toLocaleString()}`
            : '';
          const planProb = props?.planning_probability ?? 0;
          const envRisk = props?.env_risk_level ?? 'Low';
          const envColor = envRisk === 'Low' ? '#059669' : envRisk === 'Medium' ? '#d97706' : '#dc2626';

          popupRef.current = new mapboxgl.Popup({ closeButton: false, offset: [0, -36] })
            .setLngLat(coords)
            .setHTML(`
              <div style="font-family: system-ui; font-size: 12px; min-width: 180px;">
                <strong>${props?.name}</strong><br/>
                <span style="color: #6b7280;">${props?.road_name} · ${props?.area_acres} acres</span><br/>
                ${cost ? `<span style="color: #059669; font-weight: 700; font-size: 13px;">${cost}</span><br/>` : ''}
                <div style="display: flex; gap: 8px; margin-top: 4px;">
                  <span style="color: ${TIER_COLORS[props?.tier as string] || TIER_COLORS.Low}; font-weight: 600;">
                    ${props?.score}/100 ${props?.tier}
                  </span>
                  <span style="color: #6b7280;">Plan: ${planProb}%</span>
                  <span style="color: ${envColor}; font-weight: 500;">${envRisk}</span>
                </div>
              </div>
            `)
            .addTo(map);
        }
      });

      map.on('mouseleave', 'sites-pins', () => {
        map.getCanvas().style.cursor = '';
        popupRef.current?.remove();
      });

      map.on('moveend', handleBoundsChange);
    });

    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
    };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mapboxToken]);

  // Update GeoJSON data
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const source = map.getSource('sites') as mapboxgl.GeoJSONSource | undefined;
    if (source) {
      source.setData(geojson as unknown as GeoJSON.FeatureCollection);
    }
  }, [geojson]);

  // Fly to selected
  useEffect(() => {
    if (!mapRef.current || !selectedId) return;

    const feature = geojson.features.find(f => f.properties.id === selectedId);
    if (feature) {
      mapRef.current.flyTo({
        center: feature.geometry.coordinates as [number, number],
        zoom: 12,
        duration: 1000,
      });
    }
  }, [selectedId, geojson]);

  if (!mapboxToken) {
    return (
      <div className="flex-1 flex items-center justify-center bg-gray-100 text-gray-500">
        <div className="text-center">
          <p className="text-lg font-medium">Map requires Mapbox token</p>
          <p className="text-sm mt-1">Set MAPBOX_ACCESS_TOKEN in backend/.env</p>
        </div>
      </div>
    );
  }

  return <div ref={containerRef} className="flex-1 h-full" />;
}
