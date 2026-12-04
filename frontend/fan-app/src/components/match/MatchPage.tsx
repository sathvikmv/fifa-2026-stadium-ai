/**
 * StadiumIQ Fan App — Match Page
 * Live score, events timeline, lineups, and tournament schedule.
 */
import { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useQuery } from '@tanstack/react-query';
import { Trophy, Users, Clock, Calendar, ChevronDown, ChevronUp } from 'lucide-react';
import { fanApi } from '../../api/client';
import { VENUE_ID } from '../../hooks/useVenue';

type SubTab = 'live' | 'events' | 'schedule';

const EVENT_ICONS: Record<string, string> = {
  goal:         '⚽',
  yellow_card:  '🟨',
  red_card:     '🟥',
  substitution: '🔄',
  var:          '📺',
  penalty:      '⚽',
};

function LiveScoreCard({ match }: { match: any }) {
  const statusLabel =
    match.status === 'live'      ? `🔴 ${match.minute ?? '?'}'` :
    match.status === 'halftime'  ? '⏸ Half Time' :
    match.status === 'finished'  ? '✅ Full Time' :
    match.status === 'scheduled' ? '🕐 Upcoming' : match.status;

  return (
    <div
      className="rounded-2xl p-5 relative overflow-hidden"
      style={{
        background: 'linear-gradient(135deg,#1e1b4b,#312e81 50%,#1e1b4b)',
        border: '1px solid rgba(139,92,246,0.3)',
      }}
    >
      <div className="text-center text-xs text-violet-300 font-semibold mb-4">{statusLabel}</div>
      <div className="flex items-center justify-between gap-4">
        <div className="flex-1 text-center">
          <div className="text-3xl font-bold text-white">{match.home_team?.substring(0,3).toUpperCase()}</div>
          <div className="text-xs text-slate-400 mt-1">{match.home_team}</div>
        </div>
        <div className="text-5xl font-black text-white tracking-tight">
          {match.home_score} – {match.away_score}
        </div>
        <div className="flex-1 text-center">
          <div className="text-3xl font-bold text-white">{match.away_team?.substring(0,3).toUpperCase()}</div>
          <div className="text-xs text-slate-400 mt-1">{match.away_team}</div>
        </div>
      </div>
      {match.attendance && (
        <div className="flex items-center justify-center gap-1.5 mt-4 text-xs text-slate-400">
          <Users size={12} aria-hidden="true" />
          <span>{match.attendance.toLocaleString()} fans</span>
        </div>
      )}
    </div>
  );
}

function EventsTimeline({ events }: { events: any[] }) {
  if (!events || events.length === 0) {
    return (
      <div className="flex items-center justify-center py-10 text-slate-500 text-sm">
        No events recorded yet
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-2">
      {[...events].reverse().map((evt, i) => (
        <motion.div
          key={evt.event_id ?? i}
          initial={{ opacity: 0, x: -10 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: i * 0.05 }}
          className="glass rounded-xl px-4 py-3 flex items-center gap-3"
        >
          <span className="text-xl shrink-0">{EVENT_ICONS[evt.event_type] ?? '•'}</span>
          <div className="flex-1 min-w-0">
            <div className="text-sm font-medium text-white">
              {evt.player_name ?? evt.event_type}
            </div>
            <div className="text-xs text-slate-400">{evt.team} · {evt.description}</div>
          </div>
          <div className="flex items-center gap-1 text-xs text-slate-500 shrink-0">
            <Clock size={11} aria-hidden="true" />
            <span>{evt.minute}'</span>
          </div>
        </motion.div>
      ))}
    </div>
  );
}

function ScheduleList({ schedule }: { schedule: any[] }) {
  return (
    <div className="flex flex-col gap-2">
      {schedule.map((m, i) => (
        <div key={m.match_id ?? i} className="glass rounded-xl px-4 py-3">
          <div className="flex items-center justify-between text-xs text-slate-400 mb-2">
            <span>{m.stage}</span>
            <div className="flex items-center gap-1">
              <Calendar size={10} aria-hidden="true" />
              <span>{new Date(m.kickoff_utc).toLocaleDateString([], { month:'short', day:'numeric', hour:'2-digit', minute:'2-digit' })}</span>
            </div>
          </div>
          <div className="text-sm font-semibold text-white text-center">
            {m.home_team} vs {m.away_team}
          </div>
        </div>
      ))}
    </div>
  );
}

export function MatchPage() {
  const [subTab, setSubTab] = useState<SubTab>('live');

  const { data: match, isLoading } = useQuery({
    queryKey: ['match', VENUE_ID],
    queryFn: () => fanApi.getCurrentMatch(VENUE_ID),
    refetchInterval: 15_000,
  });

  const { data: scheduleData } = useQuery({
    queryKey: ['schedule'],
    queryFn: () => fanApi.getSchedule(),
    staleTime: 60_000,
  });

  const SUB_TABS: { id: SubTab; label: string }[] = [
    { id: 'live',     label: 'Live' },
    { id: 'events',   label: 'Events' },
    { id: 'schedule', label: 'Schedule' },
  ];

  return (
    <div className="flex flex-col gap-4 px-4 pt-12 pb-4">
      {/* Header */}
      <div className="flex items-center gap-2">
        <Trophy size={20} className="text-yellow-400" aria-hidden="true" />
        <h1 className="text-lg font-bold text-white">Match Centre</h1>
      </div>

      {/* Sub-tabs */}
      <div className="flex gap-1 glass rounded-xl p-1">
        {SUB_TABS.map(t => (
          <button
            key={t.id}
            onClick={() => setSubTab(t.id)}
            className={`flex-1 py-2 rounded-lg text-sm font-medium transition-all ${
              subTab === t.id
                ? 'bg-violet-600 text-white'
                : 'text-slate-400 hover:text-white'
            }`}
            aria-pressed={subTab === t.id}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* Content */}
      <AnimatePresence mode="wait">
        <motion.div
          key={subTab}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.15 }}
        >
          {isLoading && (
            <div className="flex items-center justify-center py-16 text-slate-500 text-sm">
              Loading match data…
            </div>
          )}

          {!isLoading && match && subTab === 'live'   && <LiveScoreCard match={match} />}
          {!isLoading && match && subTab === 'events'  && <EventsTimeline events={match.events ?? []} />}
          {subTab === 'schedule' && (
            <ScheduleList schedule={scheduleData?.matches ?? []} />
          )}
        </motion.div>
      </AnimatePresence>
    </div>
  );
}
