import { useState, useMemo } from 'react';
import type { SiteResult, SiteSearchRequest } from '../types/site';

export interface FilterState {
  region: string | null;
  road_types: string[];
  min_area_acres: number | null;
  max_area_acres: number | null;
  min_score: number | null;
  min_price: number | null;
  max_price: number | null;
  sort_by: string;
  min_traffic_score: number | null;
  min_visibility_score: number | null;
  min_parcel_score: number | null;
  min_grid_score: number | null;
  min_commercial_score: number | null;
  min_planning_score: number | null;
  exclude_green_belt: boolean;
  exclude_aonb: boolean;
  exclude_sssi: boolean;
  exclude_flood_zone_3: boolean;
  exclude_conservation: boolean;
}

export const DEFAULT_FILTER_STATE: FilterState = {
  region: null,
  road_types: [],
  min_area_acres: null,
  max_area_acres: null,
  min_score: null,
  min_price: null,
  max_price: null,
  sort_by: 'score_desc',
  min_traffic_score: null,
  min_visibility_score: null,
  min_parcel_score: null,
  min_grid_score: null,
  min_commercial_score: null,
  min_planning_score: null,
  exclude_green_belt: false,
  exclude_aonb: false,
  exclude_sssi: false,
  exclude_flood_zone_3: false,
  exclude_conservation: false,
};

function filterSites(sites: SiteResult[], f: FilterState): SiteResult[] {
  let filtered = [...sites];

  if (f.min_price !== null) {
    filtered = filtered.filter(s => s.estimated_land_cost !== null && s.estimated_land_cost >= f.min_price!);
  }
  if (f.max_price !== null) {
    filtered = filtered.filter(s => s.estimated_land_cost !== null && s.estimated_land_cost <= f.max_price!);
  }
  if (f.min_score !== null) {
    filtered = filtered.filter(s => s.viability.composite_score >= f.min_score!);
  }
  if (f.min_traffic_score !== null) {
    filtered = filtered.filter(s => s.viability.traffic.score >= f.min_traffic_score!);
  }
  if (f.min_visibility_score !== null) {
    filtered = filtered.filter(s => s.viability.visibility.score >= f.min_visibility_score!);
  }
  if (f.min_parcel_score !== null) {
    filtered = filtered.filter(s => s.viability.parcel_suitability.score >= f.min_parcel_score!);
  }
  if (f.min_grid_score !== null) {
    filtered = filtered.filter(s => s.viability.grid_infrastructure.score >= f.min_grid_score!);
  }
  if (f.min_commercial_score !== null) {
    filtered = filtered.filter(s => s.viability.commercial_precedent.score >= f.min_commercial_score!);
  }
  if (f.min_planning_score !== null) {
    filtered = filtered.filter(s => s.viability.planning_feasibility.score >= f.min_planning_score!);
  }

  if (f.exclude_green_belt) filtered = filtered.filter(s => !s.green_belt);
  if (f.exclude_aonb) filtered = filtered.filter(s => !s.aonb);
  if (f.exclude_sssi) filtered = filtered.filter(s => !s.sssi);
  if (f.exclude_flood_zone_3) filtered = filtered.filter(s => s.flood_zone !== '3');
  if (f.exclude_conservation) filtered = filtered.filter(s => !s.conservation_area);

  return filtered;
}

export function useSiteFilter(rawResults: SiteResult[]) {
  const [filters, setFilters] = useState<FilterState>(DEFAULT_FILTER_STATE);

  const filteredResults = useMemo(
    () => filterSites(rawResults, filters),
    [rawResults, filters]
  );

  const toSearchRequest = (): Partial<SiteSearchRequest> => ({
    region: filters.region,
    road_types: filters.road_types,
    min_area_acres: filters.min_area_acres,
    max_area_acres: filters.max_area_acres,
    min_score: filters.min_score,
    min_price: filters.min_price,
    max_price: filters.max_price,
    sort_by: filters.sort_by,
    exclude_green_belt: filters.exclude_green_belt,
    exclude_aonb: filters.exclude_aonb,
    exclude_sssi: filters.exclude_sssi,
    exclude_flood_zone_3: filters.exclude_flood_zone_3,
    exclude_conservation: filters.exclude_conservation,
  });

  return { filters, setFilters, filteredResults, toSearchRequest };
}
