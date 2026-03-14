import type { RevenueEstimate as RevenueEstimateType } from '../types/site';

interface RevenueEstimateProps {
  revenue: RevenueEstimateType;
}

function formatGBP(value: number | null): string {
  if (value === null) return '-';
  return `£${value.toLocaleString()}`;
}

const MODULES = [
  { key: 'convenience_store' as const, label: 'Convenience Store', icon: '🏪' },
  { key: 'ev_charging' as const, label: 'EV Charging (4 pts)', icon: '⚡' },
  { key: 'parcel_lockers' as const, label: 'Parcel Lockers', icon: '📦' },
  { key: 'food_kiosk' as const, label: 'Food Kiosk', icon: '🍔' },
];

export function RevenueEstimate({ revenue }: RevenueEstimateProps) {
  if (!revenue.total_annual) return null;

  return (
    <div className="space-y-1.5">
      <p className="text-xs font-medium text-gray-700">Est. Annual Revenue</p>
      <div className="grid grid-cols-2 gap-1">
        {MODULES.map(({ key, label, icon }) => {
          const val = revenue[key];
          if (val === null) return null;
          return (
            <div key={key} className="flex items-center gap-1 text-[11px] text-gray-600">
              <span>{icon}</span>
              <span className="truncate">{label}</span>
              <span className="ml-auto font-medium">{formatGBP(val)}</span>
            </div>
          );
        })}
      </div>
      <div className="flex justify-between pt-1 border-t border-gray-100 text-xs font-semibold text-emerald-700">
        <span>Total</span>
        <span>{formatGBP(revenue.total_annual)}/yr</span>
      </div>
    </div>
  );
}
