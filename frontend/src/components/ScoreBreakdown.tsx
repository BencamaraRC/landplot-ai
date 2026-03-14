import { useState } from 'react';
import type { ViabilityScore, GroupScore } from '../types/site';

interface ScoreBreakdownProps {
  viability: ViabilityScore;
  defaultOpen?: boolean;
}

function barColor(score: number, max: number): string {
  const pct = max > 0 ? score / max : 0;
  if (pct >= 0.6) return 'bg-emerald-500';
  if (pct >= 0.4) return 'bg-blue-500';
  if (pct >= 0.2) return 'bg-amber-400';
  return 'bg-gray-300';
}

const GROUP_LABELS: { key: string; label: string }[] = [
  { key: 'traffic', label: 'Traffic' },
  { key: 'visibility', label: 'Visibility & Access' },
  { key: 'parcel_suitability', label: 'Parcel Suitability' },
  { key: 'grid_infrastructure', label: 'Grid Infrastructure' },
  { key: 'commercial_precedent', label: 'Commercial Precedent' },
  { key: 'planning_feasibility', label: 'Planning Feasibility' },
];

function GroupBar({ group, label, expanded, onToggle }: {
  group: GroupScore;
  label: string;
  expanded: boolean;
  onToggle: () => void;
}) {
  const pct = group.max_score > 0 ? (group.score / group.max_score) * 100 : 0;

  return (
    <div>
      <button
        type="button"
        onClick={onToggle}
        className="w-full flex justify-between text-xs mb-0.5 hover:text-gray-900"
      >
        <span className="text-gray-600">{label}</span>
        <span className="font-medium text-gray-700">{group.score}/{group.max_score}</span>
      </button>
      <div className="h-1.5 bg-gray-100 rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full transition-all ${barColor(group.score, group.max_score)}`}
          style={{ width: `${pct}%` }}
        />
      </div>
      {expanded && group.signals.length > 0 && (
        <div className="flex flex-wrap gap-1 mt-1">
          {group.signals.map((signal, i) => (
            <span
              key={i}
              className="px-1.5 py-0.5 text-[10px] bg-gray-50 text-gray-600 rounded border border-gray-100"
            >
              {signal}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

export function ScoreBreakdown({ viability, defaultOpen = false }: ScoreBreakdownProps) {
  const [open, setOpen] = useState(defaultOpen);
  const [expandedGroup, setExpandedGroup] = useState<string | null>(null);

  return (
    <div className="border-t border-gray-100 pt-2">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        className="flex items-center gap-1 text-xs text-gray-500 hover:text-gray-700 transition-colors"
      >
        <svg
          className={`w-3 h-3 transition-transform ${open ? 'rotate-90' : ''}`}
          fill="none" stroke="currentColor" viewBox="0 0 24 24"
        >
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
        </svg>
        Score breakdown ({viability.composite_score}/100)
      </button>

      {open && (
        <div className="mt-2 space-y-2">
          {GROUP_LABELS.map(({ key, label }) => {
            const group = viability[key as keyof ViabilityScore] as GroupScore;
            if (!group || typeof group.score !== 'number') return null;
            return (
              <GroupBar
                key={key}
                group={group}
                label={label}
                expanded={expandedGroup === key}
                onToggle={() => setExpandedGroup(expandedGroup === key ? null : key)}
              />
            );
          })}

          {viability.risk_modifiers.length > 0 && (
            <div className="pt-1 border-t border-gray-100">
              <p className="text-[10px] text-gray-400 mb-1">Risk deductions: -{viability.total_risk_deductions}</p>
              <div className="flex flex-wrap gap-1">
                {viability.risk_modifiers.map((mod, i) => (
                  <span key={i} className="px-1.5 py-0.5 text-[10px] bg-red-50 text-red-600 rounded-full border border-red-200">
                    {mod.label} ({mod.deduction})
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
