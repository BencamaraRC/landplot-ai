import { FilterSection } from './FilterSection';
import type { FilterState } from '../hooks/useSiteFilter';

interface SearchSidebarProps {
  filters: FilterState;
  setFilters: (f: FilterState) => void;
  onSearch: () => void;
  total: number;
  loading: boolean;
}

const REGIONS = [
  'South East', 'South West', 'East of England', 'East Midlands',
  'West Midlands', 'North West', 'North East', 'Yorkshire and the Humber',
  'Wales', 'Scotland',
];

const ROAD_TYPES = [
  { value: 'A', label: 'A Roads' },
  { value: 'B', label: 'B Roads' },
  { value: 'motorway_junction', label: 'Motorway Junctions' },
];

function ScoreSlider({ label, value, max, onChange }: {
  label: string; value: number | null; max: number; onChange: (v: number | null) => void;
}) {
  return (
    <div>
      <div className="flex justify-between text-xs mb-1">
        <span className="text-gray-600">{label}</span>
        <span className="text-gray-500">{value ?? 0}/{max}</span>
      </div>
      <input
        type="range"
        min={0}
        max={max}
        value={value ?? 0}
        onChange={e => {
          const v = parseInt(e.target.value);
          onChange(v === 0 ? null : v);
        }}
        className="w-full h-1.5 bg-gray-200 rounded-lg appearance-none cursor-pointer accent-emerald-600"
      />
    </div>
  );
}

export function SearchSidebar({ filters, setFilters, onSearch, total, loading }: SearchSidebarProps) {
  const update = (patch: Partial<FilterState>) => setFilters({ ...filters, ...patch });

  const toggleRoadType = (val: string) => {
    const current = filters.road_types;
    update({
      road_types: current.includes(val)
        ? current.filter(v => v !== val)
        : [...current, val],
    });
  };

  return (
    <div className="w-80 bg-white border-r border-gray-200 overflow-y-auto flex flex-col">
      <div className="p-3 border-b border-gray-200">
        <h2 className="text-sm font-bold text-gray-900">Site Filters</h2>
        <p className="text-xs text-gray-500 mt-0.5">{total} sites found</p>
      </div>

      <div className="flex-1 p-3 space-y-3 overflow-y-auto">
        {/* Region */}
        <FilterSection title="Region" defaultOpen>
          <select
            value={filters.region ?? ''}
            onChange={e => update({ region: e.target.value || null })}
            className="w-full text-sm border border-gray-300 rounded-md px-2 py-1.5"
          >
            <option value="">All Regions</option>
            {REGIONS.map(r => <option key={r} value={r}>{r}</option>)}
          </select>
        </FilterSection>

        {/* Road Type */}
        <FilterSection title="Road Type" defaultOpen>
          <div className="space-y-1.5">
            {ROAD_TYPES.map(({ value, label }) => (
              <label key={value} className="flex items-center gap-2 text-sm text-gray-700 cursor-pointer">
                <input
                  type="checkbox"
                  checked={filters.road_types.includes(value)}
                  onChange={() => toggleRoadType(value)}
                  className="rounded border-gray-300 text-emerald-600 focus:ring-emerald-500"
                />
                {label}
              </label>
            ))}
          </div>
        </FilterSection>

        {/* Parcel Size */}
        <FilterSection title="Parcel Size (acres)">
          <div className="flex gap-2">
            <input
              type="number"
              placeholder="Min"
              step={0.1}
              min={0}
              value={filters.min_area_acres ?? ''}
              onChange={e => update({ min_area_acres: e.target.value ? parseFloat(e.target.value) : null })}
              className="w-1/2 text-sm border border-gray-300 rounded-md px-2 py-1.5"
            />
            <input
              type="number"
              placeholder="Max"
              step={0.1}
              min={0}
              value={filters.max_area_acres ?? ''}
              onChange={e => update({ max_area_acres: e.target.value ? parseFloat(e.target.value) : null })}
              className="w-1/2 text-sm border border-gray-300 rounded-md px-2 py-1.5"
            />
          </div>
        </FilterSection>

        {/* Price Range */}
        <FilterSection title="Price Range (£)" defaultOpen>
          <div className="flex gap-2">
            <input
              type="number"
              placeholder="Min £"
              step={10000}
              min={0}
              value={filters.min_price ?? ''}
              onChange={e => update({ min_price: e.target.value ? parseInt(e.target.value) : null })}
              className="w-1/2 text-sm border border-gray-300 rounded-md px-2 py-1.5"
            />
            <input
              type="number"
              placeholder="Max £"
              step={10000}
              min={0}
              value={filters.max_price ?? ''}
              onChange={e => update({ max_price: e.target.value ? parseInt(e.target.value) : null })}
              className="w-1/2 text-sm border border-gray-300 rounded-md px-2 py-1.5"
            />
          </div>
          <div className="flex flex-wrap gap-1.5 mt-2">
            {[
              { label: '< £50k', min: null, max: 50000 },
              { label: '£50k–£150k', min: 50000, max: 150000 },
              { label: '£150k–£300k', min: 150000, max: 300000 },
              { label: '£300k–£500k', min: 300000, max: 500000 },
              { label: '£500k+', min: 500000, max: null },
            ].map(({ label, min, max }) => (
              <button
                key={label}
                onClick={() => update({ min_price: min, max_price: max })}
                className={`text-xs px-2 py-1 rounded-full border transition-colors ${
                  filters.min_price === min && filters.max_price === max
                    ? 'bg-emerald-600 text-white border-emerald-600'
                    : 'bg-white text-gray-600 border-gray-300 hover:border-emerald-400'
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </FilterSection>

        {/* Score Thresholds */}
        <FilterSection title="Score Thresholds">
          <ScoreSlider label="Min Total Score" value={filters.min_score} max={100} onChange={v => update({ min_score: v })} />
          <ScoreSlider label="Traffic" value={filters.min_traffic_score} max={25} onChange={v => update({ min_traffic_score: v })} />
          <ScoreSlider label="Visibility" value={filters.min_visibility_score} max={15} onChange={v => update({ min_visibility_score: v })} />
          <ScoreSlider label="Parcel" value={filters.min_parcel_score} max={20} onChange={v => update({ min_parcel_score: v })} />
          <ScoreSlider label="Grid" value={filters.min_grid_score} max={15} onChange={v => update({ min_grid_score: v })} />
          <ScoreSlider label="Commercial" value={filters.min_commercial_score} max={10} onChange={v => update({ min_commercial_score: v })} />
          <ScoreSlider label="Planning" value={filters.min_planning_score} max={15} onChange={v => update({ min_planning_score: v })} />
        </FilterSection>

        {/* Exclusions */}
        <FilterSection title="Exclusions">
          <div className="space-y-1.5">
            {[
              { key: 'exclude_green_belt' as const, label: 'Exclude Green Belt' },
              { key: 'exclude_aonb' as const, label: 'Exclude AONB' },
              { key: 'exclude_sssi' as const, label: 'Exclude SSSI' },
              { key: 'exclude_flood_zone_3' as const, label: 'Exclude Flood Zone 3' },
              { key: 'exclude_conservation' as const, label: 'Exclude Conservation Areas' },
            ].map(({ key, label }) => (
              <label key={key} className="flex items-center gap-2 text-sm text-gray-700 cursor-pointer">
                <input
                  type="checkbox"
                  checked={filters[key]}
                  onChange={e => update({ [key]: e.target.checked })}
                  className="rounded border-gray-300 text-emerald-600 focus:ring-emerald-500"
                />
                {label}
              </label>
            ))}
          </div>
        </FilterSection>

        {/* Sort */}
        <FilterSection title="Sort By">
          <select
            value={filters.sort_by}
            onChange={e => update({ sort_by: e.target.value })}
            className="w-full text-sm border border-gray-300 rounded-md px-2 py-1.5"
          >
            <option value="score_desc">Score (High to Low)</option>
            <option value="score_asc">Score (Low to High)</option>
            <option value="price_asc">Price (Low to High)</option>
            <option value="price_desc">Price (High to Low)</option>
            <option value="area_desc">Area (Largest)</option>
            <option value="traffic_desc">Traffic (Highest)</option>
          </select>
        </FilterSection>
      </div>

      {/* Search button */}
      <div className="p-3 border-t border-gray-200">
        <button
          onClick={onSearch}
          disabled={loading}
          className="w-full bg-emerald-600 text-white text-sm font-medium py-2 px-4 rounded-lg hover:bg-emerald-700 disabled:opacity-50 transition-colors"
        >
          {loading ? 'Searching...' : 'Search Sites'}
        </button>
      </div>
    </div>
  );
}
