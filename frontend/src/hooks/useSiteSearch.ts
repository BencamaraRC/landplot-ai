import { useState, useCallback, useRef } from 'react';
import type { SiteSearchRequest, SiteSearchResponse, SiteResult, GeoJSONFeatureCollection } from '../types/site';

const DEFAULT_REQUEST: Partial<SiteSearchRequest> = {
  region: null,
  road_types: [],
  min_area_acres: null,
  max_area_acres: null,
  min_score: null,
  sort_by: 'score_desc',
  exclude_green_belt: false,
  exclude_aonb: false,
  exclude_sssi: false,
  exclude_flood_zone_3: false,
  exclude_conservation: false,
};

const PAGE_SIZE = 200;
const EMPTY_GEOJSON: GeoJSONFeatureCollection = { type: 'FeatureCollection', features: [] };

export function useSiteSearch() {
  const [results, setResults] = useState<SiteResult[]>([]);
  const [geojson, setGeojson] = useState<GeoJSONFeatureCollection>(EMPTY_GEOJSON);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const lastParamsRef = useRef<Partial<SiteSearchRequest>>({});

  const search = useCallback(async (params: Partial<SiteSearchRequest> = {}) => {
    setLoading(true);
    setError(null);
    lastParamsRef.current = params;

    const body = { ...DEFAULT_REQUEST, ...params, limit: PAGE_SIZE, offset: 0 };
    const cleaned = Object.fromEntries(
      Object.entries(body).filter(([, v]) => v !== null && v !== undefined)
    );

    try {
      const resp = await fetch('/api/sites/search', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(cleaned),
      });

      if (!resp.ok) throw new Error(`Search failed: ${resp.status}`);

      const data: SiteSearchResponse = await resp.json();
      setResults(data.results);
      setGeojson(data.geojson);
      setTotal(data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Search failed');
    } finally {
      setLoading(false);
    }
  }, []);

  const loadMore = useCallback(async () => {
    setLoadingMore(true);

    const body = {
      ...DEFAULT_REQUEST,
      ...lastParamsRef.current,
      limit: PAGE_SIZE,
      offset: results.length,
    };
    const cleaned = Object.fromEntries(
      Object.entries(body).filter(([, v]) => v !== null && v !== undefined)
    );

    try {
      const resp = await fetch('/api/sites/search', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(cleaned),
      });

      if (!resp.ok) throw new Error(`Load more failed: ${resp.status}`);

      const data: SiteSearchResponse = await resp.json();
      setResults(prev => [...prev, ...data.results]);
      // Don't update geojson — already have all features
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Load more failed');
    } finally {
      setLoadingMore(false);
    }
  }, [results.length]);

  const hasMore = results.length < total;

  return { results, geojson, total, loading, loadingMore, hasMore, error, search, loadMore };
}
