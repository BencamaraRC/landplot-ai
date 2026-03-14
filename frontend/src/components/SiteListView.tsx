import type { SiteResult } from '../types/site';
import { SiteCard } from './SiteCard';

interface SiteListViewProps {
  sites: SiteResult[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  hasMore?: boolean;
  loadingMore?: boolean;
  onLoadMore?: () => void;
  total?: number;
}

export function SiteListView({ sites, selectedId, onSelect, hasMore, loadingMore, onLoadMore, total }: SiteListViewProps) {
  if (sites.length === 0) {
    return (
      <div className="flex items-center justify-center h-full text-gray-400 text-sm">
        No sites match your filters
      </div>
    );
  }

  return (
    <div className="space-y-2 p-2">
      {sites.map(site => (
        <SiteCard
          key={site.id}
          site={site}
          selected={selectedId === site.id}
          onSelect={onSelect}
        />
      ))}
      {hasMore && onLoadMore && (
        <button
          onClick={onLoadMore}
          disabled={loadingMore}
          className="w-full py-2 text-sm text-blue-600 hover:text-blue-800 hover:bg-blue-50 rounded transition-colors disabled:opacity-50"
        >
          {loadingMore ? 'Loading...' : `Load more (showing ${sites.length} of ${total ?? '?'})`}
        </button>
      )}
    </div>
  );
}
