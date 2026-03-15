import type { SiteResult } from '../types/site';
import { ViabilityBadge } from './ViabilityBadge';
import { ScoreBreakdown } from './ScoreBreakdown';
import { RevenueEstimate } from './RevenueEstimate';

const MAPBOX_TOKEN = import.meta.env.VITE_MAPBOX_TOKEN as string || '';

function getSatelliteUrl(lat: number, lng: number, width = 400, height = 200, zoom = 15) {
  if (!MAPBOX_TOKEN) return null;
  return `https://api.mapbox.com/styles/v1/mapbox/satellite-v9/static/${lng},${lat},${zoom},0/${width}x${height}@2x?access_token=${MAPBOX_TOKEN}`;
}

interface SiteCardProps {
  site: SiteResult;
  selected: boolean;
  onSelect: (id: string) => void;
}

function Badge({ children, color = 'gray' }: { children: React.ReactNode; color?: string }) {
  const colors: Record<string, string> = {
    green: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    blue: 'bg-blue-50 text-blue-700 border-blue-200',
    amber: 'bg-amber-50 text-amber-700 border-amber-200',
    red: 'bg-red-50 text-red-700 border-red-200',
    gray: 'bg-gray-50 text-gray-600 border-gray-200',
  };
  return (
    <span className={`px-1.5 py-0.5 text-[10px] rounded border ${colors[color] || colors.gray}`}>
      {children}
    </span>
  );
}

export function SiteCard({ site, selected, onSelect }: SiteCardProps) {
  const v = site.viability;
  const satUrl = getSatelliteUrl(site.latitude, site.longitude);

  return (
    <div
      className={`bg-white rounded-lg border cursor-pointer transition-all hover:shadow-md overflow-hidden ${
        selected ? 'border-emerald-500 ring-2 ring-emerald-100' : 'border-gray-200'
      }`}
      onClick={() => onSelect(site.id)}
    >
      {/* Satellite thumbnail */}
      {satUrl && (
        <div className="relative h-28 w-full bg-gray-100">
          <img
            src={satUrl}
            alt={`Satellite view of ${site.name}`}
            className="w-full h-full object-cover"
            loading="lazy"
          />
          <div className="absolute top-1.5 right-1.5">
            <ViabilityBadge score={v.composite_score} tier={v.tier} size="sm" />
          </div>
          {site.estimated_land_cost && (
            <div className="absolute bottom-1.5 left-1.5 bg-black/60 text-white text-xs font-bold px-2 py-0.5 rounded">
              £{site.estimated_land_cost.toLocaleString()}
            </div>
          )}
        </div>
      )}

      <div className="p-3">
      {/* Header */}
      <div className="flex items-start justify-between gap-2 mb-2">
        <div className="min-w-0">
          <h3 className="text-sm font-semibold text-gray-900 truncate">{site.name}</h3>
          <p className="text-xs text-gray-500">{site.road_name} · {site.region}</p>
          {!satUrl && site.estimated_land_cost && (
            <p className="text-sm font-bold text-emerald-700 mt-0.5">
              £{site.estimated_land_cost.toLocaleString()}
            </p>
          )}
        </div>
        {!satUrl && <ViabilityBadge score={v.composite_score} tier={v.tier} size="sm" />}
      </div>

      {/* Meta row */}
      <div className="flex flex-wrap gap-1 mb-2">
        <Badge color="blue">{site.area_acres} acres</Badge>
        <Badge>{site.road_classification} road</Badge>
        {site.daily_vehicle_count && (
          <Badge color="green">{(site.daily_vehicle_count / 1000).toFixed(0)}k vehicles/day</Badge>
        )}
        {site.has_layby && <Badge color="green">Layby</Badge>}
        {site.existing_access && <Badge>Access</Badge>}
      </div>

      {/* Constraint warnings */}
      <div className="flex flex-wrap gap-1 mb-2">
        {site.green_belt && <Badge color="red">Green Belt</Badge>}
        {site.aonb && <Badge color="amber">AONB</Badge>}
        {site.sssi && <Badge color="red">SSSI</Badge>}
        {site.flood_zone === '3' && <Badge color="red">Flood Zone 3</Badge>}
        {site.conservation_area && <Badge color="amber">Conservation</Badge>}
      </div>

      {/* Property Card 5 scores */}
      <div className="grid grid-cols-5 gap-0.5 mb-2">
        {([
          { key: 'planning_score', label: 'Plan' },
          { key: 'access_score', label: 'Access' },
          { key: 'commercial_score', label: 'Comm' },
          { key: 'delivery_score', label: 'Deliv' },
          { key: 'confidence_score', label: 'Conf' },
        ] as const).map(({ key, label }) => {
          const val = site.card_scores[key];
          const color = val >= 70 ? 'bg-emerald-400' : val >= 50 ? 'bg-blue-400' : val >= 30 ? 'bg-amber-300' : 'bg-gray-200';
          return (
            <div key={key} title={`${label}: ${val}/100`}>
              <div className="text-[9px] text-gray-400 text-center mb-0.5">{label}</div>
              <div className="h-1 bg-gray-100 rounded-full overflow-hidden">
                <div className={`h-full rounded-full ${color}`} style={{ width: `${val}%` }} />
              </div>
            </div>
          );
        })}
      </div>

      {/* Environmental risk */}
      {site.environmental.constraint_count > 0 && (
        <div className="mb-2">
          <span className={`px-1.5 py-0.5 text-[10px] font-medium rounded-full border ${
            site.environmental.risk_level === 'Low' ? 'bg-emerald-50 text-emerald-700 border-emerald-200' :
            site.environmental.risk_level === 'Medium' ? 'bg-amber-50 text-amber-700 border-amber-200' :
            'bg-red-50 text-red-700 border-red-200'
          }`}>
            {site.environmental.risk_level} Env Risk
          </span>
        </div>
      )}

      {/* Source links */}
      {site.source_urls && (
        <div className="flex flex-wrap gap-1.5 mb-2">
          {Object.entries(site.source_urls).slice(0, 3).map(([label, url]) => (
            <a
              key={label}
              href={url}
              target="_blank"
              rel="noopener noreferrer"
              onClick={e => e.stopPropagation()}
              className="text-[10px] px-1.5 py-0.5 rounded border border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100 transition-colors"
            >
              {label} ↗
            </a>
          ))}
        </div>
      )}

      {/* Description */}
      <p className="text-xs text-gray-600 mb-2 line-clamp-2">{site.description}</p>

      {/* Score breakdown (collapsed by default) */}
      <ScoreBreakdown viability={v} />

      {/* Revenue (if selected) */}
      {selected && (
        <div className="mt-3 pt-3 border-t border-gray-100">
          <RevenueEstimate revenue={site.revenue_estimate} />
        </div>
      )}
      </div>
    </div>
  );
}
