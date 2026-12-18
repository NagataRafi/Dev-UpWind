import React, { useEffect, useId, useState } from 'react';
import { ChevronDown, ChevronUp } from 'lucide-react';

export function readStorageBool(key: string, defaultValue: boolean): boolean {
  try {
    if (typeof window === 'undefined' || !window.localStorage) {
      return defaultValue;
    }
    const raw = window.localStorage.getItem(key);
    if (raw === 'true') return true;
    if (raw === 'false') return false;
    return defaultValue;
  } catch {
    return defaultValue;
  }
}

export function writeStorageBool(key: string, value: boolean): void {
  try {
    if (typeof window === 'undefined' || !window.localStorage) {
      return;
    }
    window.localStorage.setItem(key, value ? 'true' : 'false');
  } catch {
    // Abaikan bila localStorage diblokir atau tidak tersedia (SSR / mode privat)
  }
}

export interface CollapsibleProps {
  storageKey: string;
  defaultOpen?: boolean;
  controlledOpen?: boolean;
  onOpenChange?: (open: boolean) => void;
  summary: React.ReactNode;
  buttonLabel?: string;
  className?: string;
  headerClassName?: string;
  contentClassName?: string;
  buttonClassName?: string;
  children: React.ReactNode;
}

export const Collapsible: React.FC<CollapsibleProps> = ({
  storageKey,
  defaultOpen = false,
  controlledOpen,
  onOpenChange,
  summary,
  buttonLabel = 'Rincian',
  className = '',
  headerClassName = '',
  contentClassName = '',
  buttonClassName = '',
  children
}) => {
  const panelId = useId();
  const [internalOpen, setInternalOpen] = useState<boolean>(() =>
    readStorageBool(storageKey, defaultOpen)
  );

  useEffect(() => {
    setInternalOpen(readStorageBool(storageKey, defaultOpen));
  }, [storageKey, defaultOpen]);

  const isOpen = controlledOpen !== undefined ? controlledOpen : internalOpen;

  const handleToggle = () => {
    const next = !isOpen;
    setInternalOpen(next);
    writeStorageBool(storageKey, next);
    onOpenChange?.(next);
  };

  return (
    <div className={className}>
      <div className={`flex flex-wrap items-center justify-between gap-2 ${headerClassName}`}>
        <div className="min-w-0 flex-1 flex flex-wrap items-center gap-1.5">{summary}</div>
        <button
          type="button"
          aria-expanded={isOpen}
          aria-controls={panelId}
          onClick={handleToggle}
          className={`flex-shrink-0 inline-flex items-center gap-1 px-2 py-0.5 rounded border border-slate-600/80 bg-slate-900/90 hover:bg-slate-700 text-slate-200 text-[11px] font-medium transition focus:outline-none focus:ring-2 focus:ring-sky-400 ${buttonClassName}`}
        >
          <span>{buttonLabel}</span>
          {isOpen ? (
            <ChevronUp className="w-3.5 h-3.5" aria-hidden="true" />
          ) : (
            <ChevronDown className="w-3.5 h-3.5" aria-hidden="true" />
          )}
        </button>
      </div>
      {isOpen && (
        <div id={panelId} className={contentClassName}>
          {children}
        </div>
      )}
    </div>
  );
};
