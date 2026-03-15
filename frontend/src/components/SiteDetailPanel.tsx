import { useState } from 'react';
import type { SiteResult } from '../types/site';
import { ViabilityBadge } from './ViabilityBadge';
import { ScoreBreakdown } from './ScoreBreakdown';
import { RevenueEstimate } from './RevenueEstimate';

const MAPBOX_TOKEN = import.meta.env.VITE_MAPBOX_TOKEN as string || '';

function getSatelliteUrl(lat: number, lng: number, width = 600, height = 300, zoom = 15) {
  if (!MAPBOX_TOKEN) return null;
  return `https://api.mapbox.com/styles/v1/mapbox/satellite-v9/static/${lng},${lat},${zoom},0/${width}x${height}@2x?access_token=${MAPBOX_TOKEN}`;
}

interface SiteDetailPanelProps {
  site: SiteResult;
  onClose: () => void;
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="space-y-1.5">
      <h4 className="text-xs font-semibold text-gray-500 uppercase tracking-wide">{title}</h4>
      {children}
    </div>
  );
}

function Detail({ label, value }: { label: string; value: string | number | null | undefined }) {
  if (value === null || value === undefined) return null;
  return (
    <div className="flex justify-between text-xs">
      <span className="text-gray-500">{label}</span>
      <span className="text-gray-900 font-medium">{value}</span>
    </div>
  );
}

function ScoreBar({ label, score, max }: { label: string; score: number; max: number }) {
  const pct = max > 0 ? (score / max) * 100 : 0;
  const color = pct >= 70 ? 'bg-emerald-500' : pct >= 50 ? 'bg-blue-500' : pct >= 30 ? 'bg-amber-400' : 'bg-gray-300';
  return (
    <div>
      <div className="flex justify-between text-[11px] mb-0.5">
        <span className="text-gray-600">{label}</span>
        <span className="font-medium text-gray-700">{score}/{max}</span>
      </div>
      <div className="h-1.5 bg-gray-100 rounded-full overflow-hidden">
        <div className={`h-full rounded-full ${color}`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

function RiskBadge({ level }: { level: string }) {
  const colors: Record<string, string> = {
    Low: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    Medium: 'bg-amber-50 text-amber-700 border-amber-200',
    High: 'bg-red-50 text-red-700 border-red-200',
    'Very High': 'bg-red-100 text-red-800 border-red-300',
  };
  return (
    <span className={`px-2 py-0.5 text-[10px] font-semibold rounded-full border ${colors[level] || colors.Low}`}>
      {level} Risk
    </span>
  );
}

export function SiteDetailPanel({ site, onClose }: SiteDetailPanelProps) {
  const v = site.viability;
  const cs = site.card_scores;
  const pp = site.planning_probability;
  const aa = site.access_analysis;
  const env = site.environmental;
  const [showAllApps, setShowAllApps] = useState(false);
  const satUrl = getSatelliteUrl(site.latitude, site.longitude);

  const visibleApps = showAllApps ? site.planning_applications : site.planning_applications.slice(0, 3);

  return (
    <div className="absolute top-0 right-0 w-96 h-full bg-white shadow-xl border-l border-gray-200 overflow-y-auto z-20">
      {/* Header */}
      <div className="sticky top-0 bg-white border-b border-gray-200 p-4 z-10">
        <div className="flex items-start justify-between">
          <div className="flex-1 min-w-0 pr-2">
            <h2 className="text-base font-bold text-gray-900 truncate">{site.name}</h2>
            <p className="text-sm text-gray-500">{site.road_name} · {site.region}</p>
          </div>
          <button onClick={onClose} className="p-1 hover:bg-gray-100 rounded">
            <svg className="w-5 h-5 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>
        <div className="mt-2 flex items-center justify-between">
          <ViabilityBadge score={v.composite_score} tier={v.tier} size="lg" />
          {site.estimated_land_cost && (
            <span className="text-lg font-bold text-emerald-700">
              £{site.estimated_land_cost.toLocaleString()}
            </span>
          )}
        </div>
      </div>

      {/* Satellite image */}
      {satUrl && (
        <div className="relative">
          <img
            src={satUrl}
            alt={`Satellite view of ${site.name}`}
            className="w-full h-48 object-cover"
            loading="lazy"
          />
          <a
            href={`https://www.google.com/maps/@${site.latitude},${site.longitude},17z/data=!3m1!1e1`}
            target="_blank"
            rel="noopener noreferrer"
            className="absolute bottom-2 right-2 bg-black/60 text-white text-[10px] px-2 py-1 rounded hover:bg-black/80 transition-colors"
          >
            Open in Google Maps
          </a>
        </div>
      )}

      {/* Purchase / Info Links */}
      {site.source_urls && Object.keys(site.source_urls).length > 0 && (
        <div className="px-4 pt-3 pb-1">
          <div className="grid grid-cols-2 gap-1.5">
            {Object.entries(site.source_urls).map(([label, url]) => (
              <a
                key={label}
                href={url}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center justify-center gap-1 px-2 py-1.5 bg-emerald-50 rounded border border-emerald-200 text-emerald-700 hover:bg-emerald-100 transition-colors text-[11px] font-medium"
              >
                {label}
                <svg className="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
                </svg>
              </a>
            ))}
          </div>
        </div>
      )}

      <div className="p-4 space-y-4">
        {/* ── Property Card Summary Scores (Section 8) ─── */}
        <Section title="Property Card Scores">
          <div className="space-y-1.5">
            <ScoreBar label="Planning" score={cs.planning_score} max={100} />
            <ScoreBar label="Access" score={cs.access_score} max={100} />
            <ScoreBar label="Commercial" score={cs.commercial_score} max={100} />
            <ScoreBar label="Delivery" score={cs.delivery_score} max={100} />
            <ScoreBar label="Confidence" score={cs.confidence_score} max={100} />
          </div>
        </Section>

        {/* Description */}
        <p className="text-sm text-gray-700">{site.description}</p>

        {/* Viability Score Breakdown */}
        <ScoreBreakdown viability={v} defaultOpen />

        {/* ── Parcel Overview (Section 3) ─── */}
        <Section title="Parcel Overview">
          <Detail label="Est. land cost" value={site.estimated_land_cost ? `£${site.estimated_land_cost.toLocaleString()}` : null} />
          <Detail label="Cost per acre" value={site.estimated_land_cost ? `£${Math.round(site.estimated_land_cost / site.area_acres).toLocaleString()}/acre` : null} />
          <Detail label="Area" value={`${site.area_acres} acres (${site.area_sqm?.toLocaleString()} sqm)`} />
          <Detail label="Road frontage" value={site.road_frontage_m ? `${site.road_frontage_m}m` : null} />
          <Detail label="Title count" value={site.title_count} />
          <Detail label="Current use" value={site.current_land_use.replace('_', ' ')} />
          <Detail label="Nearest settlement" value={site.nearest_settlement} />
          <Detail label="Shape" value={site.shape_regularity?.replace('_', ' ')} />
          <Detail label="Topography" value={site.topography?.replace('_', ' ')} />
        </Section>

        {/* ── Traffic & Road Data (Section 2/6) ─── */}
        <Section title="Traffic & Road Data">
          <Detail label="Road type" value={aa.road_type} />
          <Detail label="Daily vehicles" value={site.daily_vehicle_count?.toLocaleString()} />
          <Detail label="HGV mix" value={site.hgv_percentage ? `${site.hgv_percentage}%` : null} />
          <Detail label="Speed limit" value={site.speed_limit_mph ? `${site.speed_limit_mph}mph` : null} />
        </Section>

        {/* ── Access & Highways Analysis (Section 6) ─── */}
        <Section title="Access & Highways Analysis">
          <div className="flex items-center justify-between mb-1">
            <span className="text-xs text-gray-500">Access Score</span>
            <span className={`text-sm font-bold ${aa.access_score >= 60 ? 'text-emerald-600' : aa.access_score >= 40 ? 'text-blue-600' : 'text-amber-600'}`}>
              {aa.access_score}/100
            </span>
          </div>
          <Detail label="Visibility" value={aa.visibility_estimate} />
          <Detail label="Junction distance" value={site.junction_distance_m ? `${site.junction_distance_m}m` : null} />
          <Detail label="Layby" value={site.has_layby ? 'Yes' : 'No'} />
          <Detail label="Existing access" value={site.existing_access ? 'Yes' : 'No'} />
        </Section>

        {/* ── Planning Probability Score (Section 5) ─── */}
        <Section title="Planning Probability">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs text-gray-500">Approval Likelihood</span>
            <span className={`text-sm font-bold ${pp.overall >= 70 ? 'text-emerald-600' : pp.overall >= 50 ? 'text-blue-600' : pp.overall >= 30 ? 'text-amber-600' : 'text-red-600'}`}>
              {pp.overall}/100
            </span>
          </div>
          <div className="space-y-1">
            <ScoreBar label="Commercial precedent" score={pp.commercial_precedent} max={25} />
            <ScoreBar label="Zoning compatibility" score={pp.zoning_compatibility} max={20} />
            <ScoreBar label="Highway access" score={pp.highway_access} max={20} />
            <ScoreBar label="Environmental" score={pp.environmental_constraints} max={15} />
            <ScoreBar label="Traffic suitability" score={pp.traffic_suitability} max={10} />
            <ScoreBar label="LA approval history" score={pp.la_approval_history} max={10} />
          </div>
          {pp.signals.length > 0 && (
            <div className="flex flex-wrap gap-1 mt-2">
              {pp.signals.map((s, i) => (
                <span key={i} className="px-1.5 py-0.5 text-[10px] bg-gray-50 text-gray-600 rounded border border-gray-100">
                  {s}
                </span>
              ))}
            </div>
          )}
        </Section>

        {/* ── Planning History (Section 4) ─── */}
        {site.planning_applications.length > 0 && (
          <Section title={`Planning History (${site.planning_applications.length})`}>
            <div className="space-y-2">
              {visibleApps.map((app) => (
                <div key={app.application_id} className="bg-gray-50 rounded-lg p-2 border border-gray-100">
                  <div className="flex items-start justify-between">
                    <span className="text-[11px] font-medium text-gray-800">{app.application_id}</span>
                    <span className={`px-1.5 py-0.5 text-[10px] font-medium rounded ${
                      app.decision === 'Approved' ? 'bg-emerald-50 text-emerald-700' :
                      app.decision === 'Refused' ? 'bg-red-50 text-red-700' :
                      'bg-gray-100 text-gray-600'
                    }`}>
                      {app.decision}
                    </span>
                  </div>
                  <p className="text-[10px] text-gray-500 mt-0.5">{app.application_type}</p>
                  <p className="text-[10px] text-gray-600">{app.previous_use} → {app.proposed_use}</p>
                  <div className="flex gap-2 mt-1 text-[10px] text-gray-400">
                    <span>{app.decision_date}</span>
                    <span>{app.distance_from_site}km away</span>
                    {app.appeal_result && (
                      <span className={app.appeal_result === 'Allowed' ? 'text-emerald-600' : 'text-red-500'}>
                        Appeal: {app.appeal_result}
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>
            {site.planning_applications.length > 3 && (
              <button
                onClick={() => setShowAllApps(!showAllApps)}
                className="text-xs text-emerald-600 hover:text-emerald-700 font-medium mt-1"
              >
                {showAllApps ? 'Show less' : `Show all ${site.planning_applications.length} applications`}
              </button>
            )}
          </Section>
        )}

        {/* ── Environmental Constraints (Section 7) ─── */}
        <Section title="Environmental Constraints">
          <div className="flex items-center justify-between mb-1.5">
            <span className="text-xs text-gray-500">{env.constraint_count} constraint(s)</span>
            <RiskBadge level={env.risk_level} />
          </div>
          {env.flood_zone && env.flood_zone !== '1' && <Detail label="Flood zone" value={`Zone ${env.flood_zone}`} />}
          {env.green_belt && <Detail label="Green Belt" value="Yes — high restriction" />}
          {env.aonb && <Detail label="AONB" value="Yes — protected landscape" />}
          {env.sssi && <Detail label="SSSI" value="Yes — protected habitat" />}
          {env.protected_habitat && <Detail label="Protected habitat" value="Mitigation required" />}
          {env.ancient_woodland_proximity && <Detail label="Ancient woodland" value="Nearby — potential refusal" />}
          {env.conservation_area && <Detail label="Conservation area" value="Additional scrutiny" />}
          {env.constraint_count === 0 && (
            <p className="text-xs text-emerald-600">No environmental constraints detected</p>
          )}
        </Section>

        {/* ── Grid Infrastructure ─── */}
        <Section title="Grid Infrastructure">
          <Detail label="Substation distance" value={site.substation_distance_km ? `${site.substation_distance_km}km` : null} />
          <Detail label="Power lines nearby" value={site.power_lines_nearby ? 'Yes' : 'No'} />
          <Detail label="EV grid capacity" value={site.ev_grid_capacity?.replace('_', ' ')} />
        </Section>

        {/* ── Commercial Context ─── */}
        <Section title="Commercial Viability">
          <Detail label="Nearest retail" value={site.nearest_retail_km ? `${site.nearest_retail_km}km` : null} />
          <Detail label="Nearest fuel" value={site.nearest_fuel_station_km ? `${site.nearest_fuel_station_km}km` : null} />
          <Detail label="Nearest town" value={site.nearest_town_name} />
          <Detail label="Town population" value={site.nearest_town_population?.toLocaleString()} />
        </Section>

        {/* ── Revenue Estimate ─── */}
        <Section title="Revenue Potential">
          <RevenueEstimate revenue={site.revenue_estimate} />
        </Section>


        {/* Coordinates */}
        <div className="text-[10px] text-gray-400 pt-2 border-t border-gray-100">
          {site.latitude.toFixed(4)}, {site.longitude.toFixed(4)} · ID: {site.id} · {site.title_count} title(s)
        </div>
      </div>
    </div>
  );
}
