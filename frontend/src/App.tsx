import { useEffect, useState, useCallback } from 'react';
import { useSiteSearch } from './hooks/useSiteSearch';
import { useSiteFilter } from './hooks/useSiteFilter';
import { SearchSidebar } from './components/SearchSidebar';
import { MapView } from './components/MapView';
import { SiteListView } from './components/SiteListView';
import { SiteDetailPanel } from './components/SiteDetailPanel';

// In production, this would come from an API endpoint or env
const MAPBOX_TOKEN = import.meta.env.VITE_MAPBOX_TOKEN as string || '';

type ViewMode = 'map' | 'list' | 'split';

function App() {
  const { results, geojson, total, loading, loadingMore, hasMore, error, search, loadMore } = useSiteSearch();
  const { filters, setFilters, filteredResults, toSearchRequest } = useSiteFilter(results);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [viewMode, setViewMode] = useState<ViewMode>(MAPBOX_TOKEN ? 'split' : 'list');

  // Initial search on mount
  useEffect(() => {
    search();
  }, [search]);

  const handleSearch = useCallback(() => {
    search(toSearchRequest());
  }, [search, toSearchRequest]);

  const handleSelect = useCallback((id: string) => {
    setSelectedId(prev => prev === id ? null : id);
  }, []);

  const selectedSite = filteredResults.find(s => s.id === selectedId)
    ?? results.find(s => s.id === selectedId)
    ?? null;

  return (
    <div className="h-screen flex flex-col bg-gray-50">
      {/* Header */}
      <header className="bg-white border-b border-gray-200 px-4 py-2 flex items-center justify-between shrink-0">
        <div className="flex items-center gap-3">
          <h1 className="text-lg font-bold text-gray-900">Landplot AI</h1>
          <span className="text-xs text-gray-500">AI-Powered UK Land Discovery Platform</span>
        </div>
        <div className="flex items-center gap-2">
          {/* View mode toggle */}
          <div className="flex rounded-md border border-gray-300 overflow-hidden">
            {(['map', 'split', 'list'] as const).map(mode => (
              <button
                key={mode}
                onClick={() => setViewMode(mode)}
                className={`px-3 py-1 text-xs font-medium transition-colors ${
                  viewMode === mode
                    ? 'bg-emerald-600 text-white'
                    : 'bg-white text-gray-600 hover:bg-gray-50'
                }`}
              >
                {mode.charAt(0).toUpperCase() + mode.slice(1)}
              </button>
            ))}
          </div>
          <span className="text-xs text-gray-400">{filteredResults.length} of {total} sites</span>
        </div>
      </header>

      {/* Error banner */}
      {error && (
        <div className="bg-red-50 border-b border-red-200 px-4 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* Main content */}
      <div className="flex-1 flex overflow-hidden relative">
        {/* Sidebar */}
        <SearchSidebar
          filters={filters}
          setFilters={setFilters}
          onSearch={handleSearch}
          total={filteredResults.length}
          loading={loading}
        />

        {/* Map view */}
        {(viewMode === 'map' || viewMode === 'split') && (
          <MapView
            geojson={geojson}
            selectedId={selectedId}
            onSelect={handleSelect}
            mapboxToken={MAPBOX_TOKEN}
          />
        )}

        {/* List view */}
        {(viewMode === 'list' || viewMode === 'split') && (
          <div className={`${viewMode === 'split' ? 'w-80' : 'flex-1'} border-l border-gray-200 bg-white overflow-y-auto`}>
            <SiteListView
              sites={filteredResults}
              selectedId={selectedId}
              onSelect={handleSelect}
              hasMore={hasMore}
              loadingMore={loadingMore}
              onLoadMore={loadMore}
              total={total}
            />
          </div>
        )}

        {/* Detail panel (slide over) */}
        {selectedSite && (
          <SiteDetailPanel
            site={selectedSite}
            onClose={() => setSelectedId(null)}
          />
        )}
      </div>
    </div>
  );
}

export default App;
