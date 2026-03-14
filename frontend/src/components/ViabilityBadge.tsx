interface ViabilityBadgeProps {
  score: number;
  tier: string;
  size?: 'sm' | 'md' | 'lg';
}

function tierColor(tier: string): string {
  switch (tier) {
    case 'Excellent': return 'bg-emerald-600 ring-emerald-200';
    case 'Good': return 'bg-blue-600 ring-blue-200';
    case 'Fair': return 'bg-amber-500 ring-amber-200';
    default: return 'bg-gray-400 ring-gray-200';
  }
}

function tierTextColor(tier: string): string {
  switch (tier) {
    case 'Excellent': return 'text-emerald-700';
    case 'Good': return 'text-blue-700';
    case 'Fair': return 'text-amber-700';
    default: return 'text-gray-500';
  }
}

const sizes = {
  sm: 'w-8 h-8 text-xs',
  md: 'w-10 h-10 text-sm',
  lg: 'w-12 h-12 text-base',
};

export function ViabilityBadge({ score, tier, size = 'md' }: ViabilityBadgeProps) {
  return (
    <div className="flex items-center gap-1.5">
      <div
        className={`${sizes[size]} rounded-full ring-2 ${tierColor(tier)} flex items-center justify-center text-white font-bold`}
      >
        {score}
      </div>
      <span className={`text-xs font-medium ${tierTextColor(tier)}`}>{tier}</span>
    </div>
  );
}
